-- FORGE: retire a database approval without claiming a Pages withdrawal.
-- Original review fields remain immutable through the RPC interface.
alter table forge_private.item_correction_proposals
  add column retired_by uuid,
  add column retired_at timestamptz,
  add column retirement_reason text,
  add constraint item_correction_retirement_complete check (
    (retired_by is null and retired_at is null and retirement_reason is null)
    or (status='approved' and retired_by is not null and retired_at is not null
      and retirement_reason is not null and char_length(btrim(retirement_reason)) between 1 and 1000)
  );
-- Install the replacement unique index before removing the old one.
create unique index item_correction_active_field on forge_private.item_correction_proposals(item_id,field)
  where status in ('pending','approved') and retired_at is null;
drop index forge_private.item_correction_open_field;

create or replace function forge_private.list_item_corrections(p_status text default 'pending',p_before bigint default null,p_limit integer default 26)
returns table(proposal_id text,item_id text,item_name text,field text,observed_value jsonb,proposed_value jsonb,source text,reason text,submitted_by uuid,created_at timestamptz,status text,reviewed_by uuid,reviewed_at timestamptz)
language plpgsql volatile security definer set search_path = '' set lock_timeout = '3s'
as $$
begin
  perform forge_private.require_item_staff(false);
  if p_status is null or p_status not in ('pending','approved','rejected','all') or p_limit is null or p_limit<1 or p_limit>50 or (p_before is not null and p_before<1) then
    raise exception 'Invalid proposal page' using errcode='22023';
  end if;
  return query select p.proposal_id::text,p.item_id,p.item_name,p.field,p.observed_value,p.proposed_value,p.source,p.reason,p.submitted_by,p.created_at,p.status,p.reviewed_by,p.reviewed_at
    from forge_private.item_correction_proposals p where p.retired_at is null and (p_status='all' or p.status=p_status) and (p_before is null or p.proposal_id<p_before)
    order by p.proposal_id desc limit p_limit;
end;
$$;

-- New versioned listing keeps old clients from displaying retired approvals as actionable.
create function forge_private.list_item_corrections_v2(p_status text default 'pending',p_before bigint default null,p_limit integer default 26)
returns table(proposal_id text,item_id text,item_name text,field text,observed_value jsonb,proposed_value jsonb,source text,reason text,submitted_by uuid,created_at timestamptz,status text,reviewed_by uuid,reviewed_at timestamptz,retired_by uuid,retired_at timestamptz,retirement_reason text)
language plpgsql volatile security definer set search_path = '' set lock_timeout = '3s'
as $$
begin
  perform forge_private.require_item_staff(false);
  if p_status is null or p_status not in ('pending','approved','rejected','retired','all') or p_limit is null or p_limit<1 or p_limit>50 or (p_before is not null and p_before<1) then
    raise exception 'Invalid proposal page' using errcode='22023';
  end if;
  return query select p.proposal_id::text,p.item_id,p.item_name,p.field,p.observed_value,p.proposed_value,p.source,p.reason,p.submitted_by,p.created_at,
      case when p.retired_at is not null then 'retired' else p.status end,p.reviewed_by,p.reviewed_at,p.retired_by,p.retired_at,p.retirement_reason
    from forge_private.item_correction_proposals p
    where (p_status='all' or (p_status='retired' and p.retired_at is not null) or (p.retired_at is null and p.status=p_status))
      and (p_before is null or p.proposal_id<p_before)
    order by p.proposal_id desc limit p_limit;
end;
$$;
revoke all on function forge_private.list_item_corrections_v2(text,bigint,integer) from public, anon, authenticated, service_role;
grant execute on function forge_private.list_item_corrections_v2(text,bigint,integer) to authenticated;
create function public.list_item_corrections_v2(p_status text default 'pending',p_before bigint default null,p_limit integer default 26)
returns table(proposal_id text,item_id text,item_name text,field text,observed_value jsonb,proposed_value jsonb,source text,reason text,submitted_by uuid,created_at timestamptz,status text,reviewed_by uuid,reviewed_at timestamptz,retired_by uuid,retired_at timestamptz,retirement_reason text)
language sql volatile security invoker set search_path = ''
as $$ select * from forge_private.list_item_corrections_v2(p_status,p_before,p_limit); $$;
revoke all on function public.list_item_corrections_v2(text,bigint,integer) from public, anon, authenticated, service_role;
grant execute on function public.list_item_corrections_v2(text,bigint,integer) to authenticated;

create function forge_private.retire_item_correction(p_proposal_id bigint,p_reason text)
returns text language plpgsql volatile security definer set search_path = '' set lock_timeout = '3s'
as $$
declare caller uuid;
begin
  caller:=forge_private.require_item_staff(true);
  if p_proposal_id is null or p_proposal_id<1 or p_reason is null or char_length(btrim(p_reason)) not between 1 and 1000 then
    raise exception 'Invalid retirement request' using errcode='22023';
  end if;
  update forge_private.item_correction_proposals p
    set retired_by=caller,retired_at=clock_timestamp(),retirement_reason=btrim(p_reason)
    where p.proposal_id=p_proposal_id and p.status='approved' and p.retired_at is null;
  if not found then raise exception 'Approval unavailable or already retired' using errcode='40001'; end if;
  return 'retired';
end;
$$;
revoke all on function forge_private.retire_item_correction(bigint,text) from public, anon, authenticated, service_role;
grant execute on function forge_private.retire_item_correction(bigint,text) to authenticated;
create function public.retire_item_correction(p_proposal_id bigint,p_reason text)
returns text language sql volatile security invoker set search_path = ''
as $$ select forge_private.retire_item_correction(p_proposal_id,p_reason); $$;
revoke all on function public.retire_item_correction(bigint,text) from public, anon, authenticated, service_role;
grant execute on function public.retire_item_correction(bigint,text) to authenticated;
