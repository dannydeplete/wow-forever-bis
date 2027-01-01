begin;
select set_config('request.jwt.claim.sub',(select user_id::text from public.admin_roles where role in ('owner','admin') limit 1),true) is not null;
set local role authenticated;
do $$
declare snapshot jsonb;
begin
 if has_function_privilege('anon','public.raid_catalog_snapshot()','execute') then raise exception 'anon';end if;
 snapshot:=public.raid_catalog_snapshot();
 if not (snapshot->'all' @> '[278204]'::jsonb) or not (snapshot#>'{zones,hyjal-summit}' @> '[278204]'::jsonb)
   or snapshot - 'all' - 'zones'<>'{}'::jsonb then raise exception 'projection';end if;
 perform set_config('request.jwt.claim.sub',gen_random_uuid()::text,true);
 begin perform public.raid_catalog_snapshot();raise exception 'non-admin';exception when insufficient_privilege then null;end;
end $$;
rollback;
