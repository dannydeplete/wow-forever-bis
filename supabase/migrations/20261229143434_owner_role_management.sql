-- FORGE: owner-only administration, compare-before-write and atomic audit.
create table forge_private.owner_role_audit (
  audit_id bigint generated always as identity primary key,
  changed_at timestamptz not null default clock_timestamp(),
  actor_id uuid not null,
  target_id uuid not null,
  previous_role text not null check (previous_role in ('user','admin')),
  new_role text not null check (new_role in ('user','admin')),
  check (previous_role <> new_role),
  check (actor_id <> target_id)
);
alter table forge_private.owner_role_audit enable row level security;
revoke all on table forge_private.owner_role_audit from public, anon, authenticated, service_role;
revoke all on sequence forge_private.owner_role_audit_audit_id_seq from public, anon, authenticated, service_role;

-- Runs with caller privileges; invoked internally by the private definers only.
create function forge_private.require_live_owner()
returns uuid language plpgsql volatile security invoker set search_path = ''
as $$
declare
  caller uuid := auth.uid();
  session_claim text := auth.jwt()->>'session_id';
begin
  if caller is null or coalesce(auth.jwt()->>'is_anonymous','false') <> 'false'
     or session_claim is null or session_claim !~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' then
    raise exception 'Owner access required' using errcode = '42501';
  end if;
  if not exists (
    select 1 from public.admin_roles r
    join auth.users u on u.id=r.user_id
    join auth.sessions s on s.user_id=u.id
    where r.user_id=caller and r.role='owner' and not u.is_anonymous
      and (u.banned_until is null or u.banned_until <= clock_timestamp())
      and s.id=session_claim::uuid and (s.not_after is null or s.not_after>clock_timestamp())
  ) then raise exception 'Owner access required' using errcode='42501'; end if;
  return caller;
end;
$$;
revoke all on function forge_private.require_live_owner() from public, anon, authenticated, service_role;

create function forge_private.owner_set_account_role(p_target uuid,p_expected_role text,p_new_role text)
returns text language plpgsql volatile security definer set search_path = '' set lock_timeout = '3s'
as $$
declare
  caller uuid;
  actual text;
  target_user auth.users%rowtype;
begin
  caller := forge_private.require_live_owner();
  if p_target is null or p_target=caller then raise exception 'Protected account' using errcode='42501'; end if;
  if p_expected_role is null or p_new_role is null or p_expected_role not in ('user','admin')
     or p_new_role not in ('user','admin') or p_expected_role=p_new_role then
    raise exception 'Invalid role transition' using errcode='22023';
  end if;
  -- Serialize role writes including privileged direct writes; recheck after waiting.
  lock table public.admin_roles in share row exclusive mode;
  caller := forge_private.require_live_owner();
  select * into target_user from auth.users u where u.id=p_target for share;
  if not found or target_user.is_anonymous then raise exception 'Account unavailable' using errcode='22023'; end if;
  select r.role into actual from public.admin_roles r where r.user_id=p_target;
  actual := coalesce(actual,'user');
  if actual='owner' then raise exception 'Protected account' using errcode='42501'; end if;
  if actual is distinct from p_expected_role then raise exception 'Role changed; reload list' using errcode='40001'; end if;
  if p_new_role='admin' then
    if target_user.email_confirmed_at is null or (target_user.banned_until is not null and target_user.banned_until>clock_timestamp()) then
      raise exception 'Confirmed active account required' using errcode='22023';
    end if;
    insert into public.admin_roles(user_id,role) values(p_target,'admin');
  else
    delete from public.admin_roles where user_id=p_target and role='admin';
    if not found then raise exception 'Role changed; reload list' using errcode='40001'; end if;
  end if;
  insert into forge_private.owner_role_audit(actor_id,target_id,previous_role,new_role)
  values(caller,p_target,actual,p_new_role);
  return p_new_role;
end;
$$;
revoke all on function forge_private.owner_set_account_role(uuid,text,text) from public, anon, authenticated, service_role;
grant execute on function forge_private.owner_set_account_role(uuid,text,text) to authenticated;
create function public.owner_set_account_role(p_target uuid,p_expected_role text,p_new_role text)
returns text language sql volatile security invoker set search_path = ''
as $$ select forge_private.owner_set_account_role(p_target,p_expected_role,p_new_role); $$;
revoke all on function public.owner_set_account_role(uuid,text,text) from public, anon, authenticated, service_role;
grant execute on function public.owner_set_account_role(uuid,text,text) to authenticated;

create function forge_private.owner_role_history(p_before bigint default null,p_limit integer default 26)
returns table(event_id text,changed_at timestamptz,actor_id uuid,target_id uuid,previous_role text,new_role text)
language plpgsql volatile security definer set search_path = ''
as $$
begin
  perform forge_private.require_live_owner();
  if p_limit is null or p_limit<1 or p_limit>50 or (p_before is not null and p_before<1) then
    raise exception 'Invalid page' using errcode='22023';
  end if;
  return query select a.audit_id::text,a.changed_at,a.actor_id,a.target_id,a.previous_role,a.new_role
    from forge_private.owner_role_audit a where p_before is null or a.audit_id<p_before
    order by a.audit_id desc limit p_limit;
end;
$$;
revoke all on function forge_private.owner_role_history(bigint,integer) from public, anon, authenticated, service_role;
grant execute on function forge_private.owner_role_history(bigint,integer) to authenticated;
create function public.owner_role_history(p_before bigint default null,p_limit integer default 26)
returns table(event_id text,changed_at timestamptz,actor_id uuid,target_id uuid,previous_role text,new_role text)
language sql volatile security invoker set search_path = ''
as $$ select * from forge_private.owner_role_history(p_before,p_limit); $$;
revoke all on function public.owner_role_history(bigint,integer) from public, anon, authenticated, service_role;
grant execute on function public.owner_role_history(bigint,integer) to authenticated;
