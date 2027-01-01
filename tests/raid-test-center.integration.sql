begin;
select set_config('request.jwt.claim.sub',(select user_id::text from public.admin_roles where role in ('owner','admin') limit 1),true) is not null;
set local role authenticated;
do $$
declare s text; r jsonb;
begin
 if has_function_privilege('anon','public.raid_test_fixture(text)','execute') then raise exception 'anon';end if;
 foreach s in array array['full','short','large','bench','stress','reserve','missing'] loop
  r:=public.raid_test_fixture(s);
  if jsonb_array_length(r->'rows')<>(case s when 'short' then 16 when 'large' then 40 when 'bench' then 27 when 'stress' then 120 else 20 end)
    or r::text like '%user_id%' or r ? 'code' then raise exception 'fixture'; end if;
 end loop;
 perform set_config('request.jwt.claim.sub',gen_random_uuid()::text,true);
 begin perform public.raid_test_fixture('full');raise exception 'non-admin';exception when insufficient_privilege then null;end;
end $$;
rollback;
