-- FORGE owner directory integration test; all fixtures are rolled back.
do $test$
declare
  a uuid := gen_random_uuid();
  b uuid := gen_random_uuid();
  c uuid := ('ffffffff-ffff-4fff-8fff-' || right(gen_random_uuid()::text,12))::uuid;
  cursor_before uuid := 'ffffffff-ffff-4fff-8fff-000000000000';
  sa uuid := gen_random_uuid();
  sb uuid := gen_random_uuid();
  sc uuid := gen_random_uuid();
  expired uuid := gen_random_uuid();
  hint text;
  cr text;
  confirmed boolean;
  n integer;
begin
  if has_function_privilege('anon','public.owner_account_directory(uuid,integer)','execute')
     or has_function_privilege('anon','forge_private.owner_account_directory(uuid,integer)','execute')
     or has_table_privilege('authenticated','auth.users','select')
     or has_table_privilege('authenticated','auth.sessions','select') then
    raise exception 'Unexpected public or raw Auth privilege';
  end if;
  begin
    insert into auth.users(id,aud,role,created_at,updated_at,email,email_confirmed_at) values
      (a,'authenticated','authenticated',now(),now(),null,null),
      (b,'authenticated','authenticated',now(),now(),null,null),
      (c,'authenticated','authenticated',now(),now(),'fixture-'||c||'@example.invalid',now());
    insert into public.admin_roles(user_id,role) values(a,'owner'),(b,'admin');
    insert into auth.sessions(id,user_id,created_at,updated_at,not_after) values
      (sa,a,now(),now(),now()+interval '1 hour'),
      (sb,b,now(),now(),now()+interval '1 hour'),
      (sc,c,now(),now(),now()+interval '1 hour'),
      (expired,a,now(),now(),now()-interval '1 hour');
    perform set_config('request.jwt.claim.sub',a::text,true);
    perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','session_id',sa,'is_anonymous',false)::text,true);
    set local role authenticated;
    select email_hint,account_role,email_confirmed into hint,cr,confirmed
      from public.owner_account_directory(cursor_before,50) where account_id=c;
    if hint is distinct from 'f***@example.invalid' or cr is distinct from 'user' or confirmed is distinct from true then
      raise exception 'Owner read/masking failed';
    end if;
    select count(*) into n from public.owner_account_directory(null,1);
    if n<>1 then raise exception 'Page limit failed'; end if;
    begin
      perform * from public.owner_account_directory(null,51);
      raise exception 'Invalid limit accepted';
    exception when invalid_parameter_value then null;
    end;
    -- Simulate role and session combinations without exposing real data.
    perform set_config('request.jwt.claim.sub',b::text,true);
    perform set_config('request.jwt.claims',jsonb_build_object('sub',b,'role','authenticated','session_id',sb,'is_anonymous',false)::text,true);
    begin perform * from public.owner_account_directory(null,1); raise exception 'Admin can read directory'; exception when insufficient_privilege then null; end;
    perform set_config('request.jwt.claim.sub',c::text,true);
    perform set_config('request.jwt.claims',jsonb_build_object('sub',c,'role','authenticated','session_id',sc,'is_anonymous',false)::text,true);
    begin perform * from public.owner_account_directory(null,1); raise exception 'User can read directory'; exception when insufficient_privilege then null; end;
    perform set_config('request.jwt.claim.sub',a::text,true);
    perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','session_id',sb,'is_anonymous',false)::text,true);
    begin perform * from public.owner_account_directory(null,1); raise exception 'Foreign session accepted'; exception when insufficient_privilege then null; end;
    perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','session_id',expired,'is_anonymous',false)::text,true);
    begin perform * from public.owner_account_directory(null,1); raise exception 'Expired session accepted'; exception when insufficient_privilege then null; end;
    perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','session_id',sa,'is_anonymous',true)::text,true);
    begin perform * from public.owner_account_directory(null,1); raise exception 'Anonymous claim accepted'; exception when insufficient_privilege then null; end;
    perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','is_anonymous',false)::text,true);
    begin perform * from public.owner_account_directory(null,1); raise exception 'Missing session accepted'; exception when insufficient_privilege then null; end;
    reset role;
    update public.admin_roles set role='admin' where user_id=a;
    perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','session_id',sa,'is_anonymous',false)::text,true);
    set local role authenticated;
    begin perform * from public.owner_account_directory(null,1); raise exception 'Revoked owner accepted'; exception when insufficient_privilege then null; end;
    reset role;
    raise sqlstate 'ZF002' using message='fixture rollback';
  exception when sqlstate 'ZF002' then null;
  end;
  if exists(select 1 from auth.users where id in(a,b,c)) or exists(select 1 from auth.sessions where id in(sa,sb,sc,expired))
     or exists(select 1 from public.admin_roles where user_id in(a,b,c)) then raise exception 'Fixture cleanup failed'; end if;
end
$test$;
select 'PASS: owner-only directory, masked emails, paging, admin/user/anonymous/session/role revocation denial, rollback' as result;
