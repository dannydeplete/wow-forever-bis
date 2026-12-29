-- FORGE: private item correction proposals. Approval is not publication.
create table forge_private.item_correction_proposals (
  proposal_id bigint generated always as identity primary key,
  item_id text not null check (item_id ~ '^[1-9][0-9]{0,9}$'),
  item_name text not null check (char_length(item_name) between 1 and 200),
  field text not null check (field in ('slot','itemLevel','requiredLevel','armor','speed','minDamage','maxDamage') or field ~ '^stats\.[A-Za-z][A-Za-z0-9_]{0,63}$'),
  observed_value jsonb not null check (jsonb_typeof(observed_value) in ('null','number','string') and octet_length(observed_value::text)<=256),
  proposed_value jsonb not null check (
    case when field='slot' then jsonb_typeof(proposed_value)='string' and (proposed_value #>> '{}') in ('Head','Neck','Shoulder','Back','Chest','Wrist','Hands','Waist','Legs','Feet','Finger','Trinket','Shirt','Tabard','Main Hand','One-Hand','Off-Hand','Two-Hand','Ranged','Relic','Held In Off-hand','Weapon')
    when jsonb_typeof(proposed_value)='number' then (proposed_value #>> '{}')::numeric between 0 and 1000000000
    else false end),
  source text not null check (char_length(source) between 1 and 500),
  reason text not null check (char_length(reason) between 1 and 1000),
  submitted_by uuid not null,
  created_at timestamptz not null default clock_timestamp(),
  status text not null default 'pending' check (status in ('pending','approved','rejected')),
  reviewed_by uuid,
  reviewed_at timestamptz,
  check (observed_value<>proposed_value),
  check ((status='pending' and reviewed_by is null and reviewed_at is null) or (status in ('approved','rejected') and reviewed_by is not null and reviewed_at is not null))
);
-- Until publication tracking exists, protect pending AND approved proposals against replacement.
create unique index item_correction_open_field on forge_private.item_correction_proposals(item_id,field) where status in ('pending','approved');
alter table forge_private.item_correction_proposals enable row level security;
revoke all on table forge_private.item_correction_proposals from public, anon, authenticated, service_role;
revoke all on sequence forge_private.item_correction_proposals_proposal_id_seq from public, anon, authenticated, service_role;

create function forge_private.require_item_staff(p_owner_only boolean)
returns uuid language plpgsql volatile security invoker set search_path = ''
as $$
declare
  caller uuid:=auth.uid();
  session_claim text:=auth.jwt()->>'session_id';
  checked uuid;
begin
  if caller is null or coalesce(auth.jwt()->>'is_anonymous','false')<>'false'
    or session_claim is null or session_claim !~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' then
    raise exception 'Staff access required' using errcode='42501';
  end if;
  select r.user_id into checked from public.admin_roles r
    join auth.users u on u.id=r.user_id join auth.sessions s on s.user_id=u.id
    where r.user_id=caller and (r.role='owner' or (not p_owner_only and r.role='admin'))
      and not u.is_anonymous and (u.banned_until is null or u.banned_until<=clock_timestamp())
      and s.id=session_claim::uuid and (s.not_after is null or s.not_after>clock_timestamp()) for share of r;
  if checked is null then raise exception 'Staff access required' using errcode='42501'; end if;
  return checked;
end;
$$;
revoke all on function forge_private.require_item_staff(boolean) from public, anon, authenticated, service_role;

create function forge_private.submit_item_correction(p_item_id text,p_item_name text,p_field text,p_observed jsonb,p_proposed jsonb,p_source text,p_reason text)
returns text language plpgsql volatile security definer set search_path = '' set lock_timeout = '3s'
as $$
declare caller uuid; result_id bigint;
begin
  caller:=forge_private.require_item_staff(false);
  insert into forge_private.item_correction_proposals(item_id,item_name,field,observed_value,proposed_value,source,reason,submitted_by)
    values(p_item_id,btrim(p_item_name),p_field,coalesce(p_observed,'null'::jsonb),p_proposed,btrim(p_source),btrim(p_reason),caller)
    returning proposal_id into result_id;
  return result_id::text;
end;
$$;
revoke all on function forge_private.submit_item_correction(text,text,text,jsonb,jsonb,text,text) from public, anon, authenticated, service_role;
grant execute on function forge_private.submit_item_correction(text,text,text,jsonb,jsonb,text,text) to authenticated;
create function public.submit_item_correction(p_item_id text,p_item_name text,p_field text,p_observed jsonb,p_proposed jsonb,p_source text,p_reason text)
returns text language sql volatile security invoker set search_path = ''
as $$ select forge_private.submit_item_correction(p_item_id,p_item_name,p_field,p_observed,p_proposed,p_source,p_reason); $$;
revoke all on function public.submit_item_correction(text,text,text,jsonb,jsonb,text,text) from public, anon, authenticated, service_role;
grant execute on function public.submit_item_correction(text,text,text,jsonb,jsonb,text,text) to authenticated;

create function forge_private.review_item_correction(p_proposal_id bigint,p_decision text)
returns text language plpgsql volatile security definer set search_path = '' set lock_timeout = '3s'
as $$
declare caller uuid;
begin
  caller:=forge_private.require_item_staff(true);
  if p_proposal_id is null or p_decision is null or p_decision not in ('approved','rejected') then
    raise exception 'Invalid review' using errcode='22023';
  end if;
  update forge_private.item_correction_proposals p set status=p_decision,reviewed_by=caller,reviewed_at=clock_timestamp()
    where p.proposal_id=p_proposal_id and p.status='pending';
  if not found then raise exception 'Proposal already reviewed or unavailable' using errcode='40001'; end if;
  return p_decision;
end;
$$;
revoke all on function forge_private.review_item_correction(bigint,text) from public, anon, authenticated, service_role;
grant execute on function forge_private.review_item_correction(bigint,text) to authenticated;
create function public.review_item_correction(p_proposal_id bigint,p_decision text)
returns text language sql volatile security invoker set search_path = ''
as $$ select forge_private.review_item_correction(p_proposal_id,p_decision); $$;
revoke all on function public.review_item_correction(bigint,text) from public, anon, authenticated, service_role;
grant execute on function public.review_item_correction(bigint,text) to authenticated;

create function forge_private.list_item_corrections(p_status text default 'pending',p_before bigint default null,p_limit integer default 26)
returns table(proposal_id text,item_id text,item_name text,field text,observed_value jsonb,proposed_value jsonb,source text,reason text,submitted_by uuid,created_at timestamptz,status text,reviewed_by uuid,reviewed_at timestamptz)
language plpgsql volatile security definer set search_path = '' set lock_timeout = '3s'
as $$
begin
  perform forge_private.require_item_staff(false);
  if p_status is null or p_status not in ('pending','approved','rejected','all') or p_limit is null or p_limit<1 or p_limit>50 or (p_before is not null and p_before<1) then
    raise exception 'Invalid proposal page' using errcode='22023';
  end if;
  return query select p.proposal_id::text,p.item_id,p.item_name,p.field,p.observed_value,p.proposed_value,p.source,p.reason,p.submitted_by,p.created_at,p.status,p.reviewed_by,p.reviewed_at
    from forge_private.item_correction_proposals p where (p_status='all' or p.status=p_status) and (p_before is null or p.proposal_id<p_before)
    order by p.proposal_id desc limit p_limit;
end;
$$;
revoke all on function forge_private.list_item_corrections(text,bigint,integer) from public, anon, authenticated, service_role;
grant execute on function forge_private.list_item_corrections(text,bigint,integer) to authenticated;
create function public.list_item_corrections(p_status text default 'pending',p_before bigint default null,p_limit integer default 26)
returns table(proposal_id text,item_id text,item_name text,field text,observed_value jsonb,proposed_value jsonb,source text,reason text,submitted_by uuid,created_at timestamptz,status text,reviewed_by uuid,reviewed_at timestamptz)
language sql volatile security invoker set search_path = ''
as $$ select * from forge_private.list_item_corrections(p_status,p_before,p_limit); $$;
revoke all on function public.list_item_corrections(text,bigint,integer) from public, anon, authenticated, service_role;
grant execute on function public.list_item_corrections(text,bigint,integer) to authenticated;
