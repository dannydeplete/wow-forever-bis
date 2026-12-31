begin;
select set_config('request.jwt.claim.sub',(select id::text from auth.users limit 1),true) is not null;
set local role authenticated;
do $$
declare c text;
begin
 insert into public.raid_events(title,starts_at,capacity) values ('Rollback',now(),20) returning code into c;
 perform set_config('test.raid_code',c,true);
 if public.raid_by_code(c) is not null then raise exception 'draft leak'; end if;
 begin
  update public.raid_events set owner_id=gen_random_uuid() where code=c;
  raise exception 'ownership write';
 exception when insufficient_privilege then null; end;
 update public.raid_events set published=true where code=c and revision=1;
 if not found then raise exception 'publish'; end if;
 update public.raid_events set published=false where code=c and revision=1;
 if found then raise exception 'stale revision'; end if;
 perform set_config('request.jwt.claim.sub',gen_random_uuid()::text,true);
 if exists(select from public.raid_events where code=c) then raise exception 'foreign read'; end if;
 update public.raid_events set published=false where code=c;
 if found then raise exception 'foreign update'; end if;
end $$;
set local role anon;
do $$
declare r jsonb:=public.raid_by_code(current_setting('test.raid_code'));
begin
 if r is null or r ? 'owner_id' or r ? 'revision' then raise exception 'public projection'; end if;
 if has_table_privilege('anon','public.raid_events','select') or has_any_column_privilege('anon','public.raid_events','insert') then raise exception 'guest grants'; end if;
end $$;
rollback;
