-- FORGE: role-management integration test; all fixture rows roll back.
do $test$
declare
  a uuid:=gen_random_uuid(); b uuid:=gen_random_uuid(); c uuid:=gen_random_uuid(); d uuid:=gen_random_uuid(); e uuid:=gen_random_uuid();
  sa uuid:=gen_random_uuid(); sb uuid:=gen_random_uuid(); sc uuid:=gen_random_uuid(); sx uuid:=gen_random_uuid();
  n integer;
begin
  if has_function_privilege('anon','public.owner_set_account_role(uuid,text,text)','execute')
    or has_function_privilege('anon','public.owner_role_history(bigint,integer)','execute')
    or has_table_privilege('authenticated','public.admin_roles','insert')
    or has_table_privilege('authenticated','public.admin_roles','update')
    or has_table_privilege('authenticated','public.admin_roles','delete')
    or has_table_privilege('authenticated','forge_private.owner_role_audit','select')
    or has_table_privilege('authenticated','forge_private.owner_role_audit','insert')
    or has_table_privilege('authenticated','forge_private.owner_role_audit','update')
    or has_table_privilege('authenticated','forge_private.owner_role_audit','delete') then raise exception 'Unexpected grants'; end if;
  begin
    insert into auth.users(id,aud,role,created_at,updated_at,email,email_confirmed_at) values
      (a,'authenticated','authenticated',now(),now(),null,null),
      (b,'authenticated','authenticated',now(),now(),null,null),
      (c,'authenticated','authenticated',now(),now(),'fixture-'||c||'@example.invalid',now()),
      (d,'authenticated','authenticated',now(),now(),null,null),
      (e,'authenticated','authenticated',now(),now(),null,null);
    insert into public.admin_roles(user_id,role) values(a,'owner'),(b,'admin'),(d,'owner');
    insert into auth.sessions(id,user_id,created_at,updated_at,not_after) values
      (sa,a,now(),now(),now()+interval '1 hour'),(sb,b,now(),now(),now()+interval '1 hour'),
      (sc,c,now(),now(),now()+interval '1 hour'),(sx,a,now(),now(),now()-interval '1 hour');
    perform set_config('request.jwt.claim.sub',a::text,true);
    perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','session_id',sa,'is_anonymous',false)::text,true);
    set local role authenticated;
    if public.owner_set_account_role(c,'user','admin') is distinct from 'admin' then raise exception 'Promotion failed'; end if;
    begin perform public.owner_set_account_role(c,'user','admin'); raise exception 'Stale write accepted'; exception when serialization_failure then null; end;
    begin perform public.owner_set_account_role(a,'admin','user'); raise exception 'Self update accepted'; exception when insufficient_privilege then null; end;
    begin perform public.owner_set_account_role(d,'admin','user'); raise exception 'Other owner update accepted'; exception when insufficient_privilege then null; end;
    begin perform public.owner_set_account_role(c,'admin','owner'); raise exception 'Owner assignment accepted'; exception when invalid_parameter_value then null; end;
    begin perform public.owner_set_account_role(e,'user','admin'); raise exception 'Unconfirmed promotion accepted'; exception when invalid_parameter_value then null; end;
    perform set_config('request.jwt.claim.sub',c::text,true);
    perform set_config('request.jwt.claims',jsonb_build_object('sub',c,'role','authenticated','session_id',sc,'is_anonymous',false)::text,true);
    if not exists(select 1 from public.admin_roles where user_id=c and role='admin') then raise exception 'Promoted role not persisted'; end if;
    begin perform public.owner_set_account_role(b,'admin','user'); raise exception 'Admin mutation accepted'; exception when insufficient_privilege then null; end;
    begin perform * from public.owner_role_history(null,1); raise exception 'Admin audit access accepted'; exception when insufficient_privilege then null; end;
    perform set_config('request.jwt.claim.sub',a::text,true);
    perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','session_id',sx,'is_anonymous',false)::text,true);
    begin perform public.owner_set_account_role(c,'admin','user'); raise exception 'Expired owner accepted'; exception when insufficient_privilege then null; end;
    perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','session_id',sa,'is_anonymous',true)::text,true);
    begin perform public.owner_set_account_role(c,'admin','user'); raise exception 'Anonymous owner accepted'; exception when insufficient_privilege then null; end;
    perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','session_id',sa,'is_anonymous',false)::text,true);
    if public.owner_set_account_role(c,'admin','user') is distinct from 'user' then raise exception 'Demotion failed'; end if;
    select count(*) into n from public.owner_role_history(null,50) where actor_id=a and target_id=c;
    if n<>2 then raise exception 'Audit count incorrect'; end if;
    if not exists(select 1 from public.owner_role_history(null,50) where actor_id=a and target_id=c and previous_role='user' and new_role='admin')
       or not exists(select 1 from public.owner_role_history(null,50) where actor_id=a and target_id=c and previous_role='admin' and new_role='user') then raise exception 'Audit details incorrect'; end if;
    select count(*) into n from public.owner_role_history(null,1);
    if n<>1 then raise exception 'History page limit failed'; end if;
    perform set_config('request.jwt.claim.sub',c::text,true);
    perform set_config('request.jwt.claims',jsonb_build_object('sub',c,'role','authenticated','session_id',sc,'is_anonymous',false)::text,true);
    if exists(select 1 from public.admin_roles where user_id=c) then raise exception 'Demotion failed to persist'; end if;
    begin perform public.owner_set_account_role(c,'user','admin'); raise exception 'Ordinary user mutation accepted'; exception when insufficient_privilege then null; end;
    reset role;
    if not exists(select 1 from public.admin_roles where user_id=a and role='owner') or not exists(select 1 from public.admin_roles where user_id=d and role='owner') then raise exception 'Owner role changed'; end if;
    raise sqlstate 'ZF003' using message='fixture rollback';
  exception when sqlstate 'ZF003' then null;
  end;
  if exists(select 1 from auth.users where id in(a,b,c,d,e))
    or exists(select 1 from auth.sessions where id in(sa,sb,sc,sx))
    or exists(select 1 from public.admin_roles where user_id in(a,b,c,d,e))
    or exists(select 1 from forge_private.owner_role_audit where actor_id=a or target_id=c) then raise exception 'Fixture cleanup failed'; end if;
end
$test$;
select 'PASS: owner-only promotion/demotion, audit, stale-write and owner protection, unauthorized denial, rollback' as result;
