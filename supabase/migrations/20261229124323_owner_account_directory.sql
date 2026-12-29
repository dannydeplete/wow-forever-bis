-- FORGE: owner-only, read-only account directory. No direct grants on auth tables.
create schema forge_private;
revoke all on schema forge_private from public, anon, authenticated;
grant usage on schema forge_private to authenticated;

create function forge_private.owner_account_directory(p_after uuid default null, p_limit integer default 26)
returns table(account_id uuid, email_hint text, account_role text, registered_at timestamptz, email_confirmed boolean)
language plpgsql stable security definer set search_path = ''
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
    join auth.users u on u.id = r.user_id
    join auth.sessions s on s.user_id = u.id
    where r.user_id = caller and r.role = 'owner' and not u.is_anonymous
      and (u.banned_until is null or u.banned_until <= now())
      and s.id = session_claim::uuid and (s.not_after is null or s.not_after > now())
  ) then
    raise exception 'Owner access required' using errcode = '42501';
  end if;
  if p_limit is null or p_limit < 1 or p_limit > 50 then
    raise exception 'Invalid page size' using errcode = '22023';
  end if;
  return query
    select u.id,
           case when position('@' in coalesce(u.email,'')) > 1
             then left(u.email,1) || '***@' || split_part(u.email,'@',2)
             else null end,
           coalesce(r.role,'user'), u.created_at, u.email_confirmed_at is not null
    from auth.users u left join public.admin_roles r on r.user_id = u.id
    where not u.is_anonymous and (p_after is null or u.id > p_after)
    order by u.id limit p_limit;
end;
$$;
revoke all on function forge_private.owner_account_directory(uuid,integer) from public, anon, authenticated, service_role;
grant execute on function forge_private.owner_account_directory(uuid,integer) to authenticated;

-- The only public endpoint is an invoker wrapper; the private definer always
-- independently checks the live role and session before reading auth.users.
create function public.owner_account_directory(p_after uuid default null, p_limit integer default 26)
returns table(account_id uuid, email_hint text, account_role text, registered_at timestamptz, email_confirmed boolean)
language sql stable security invoker set search_path = ''
as $$
  select * from forge_private.owner_account_directory(p_after,p_limit);
$$;
revoke all on function public.owner_account_directory(uuid,integer) from public, anon, authenticated, service_role;
grant execute on function public.owner_account_directory(uuid,integer) to authenticated;
