-- FORGE: transactional integration test. No test accounts/snapshots survive.
-- Run as database administrator on a test instance or in a rollback-capable SQL session.
-- The inner block deliberately raises a private SQLSTATE to roll back all fixture writes.
do $forge$
declare
 a uuid := gen_random_uuid();
 b uuid := gen_random_uuid();
 r1 uuid := gen_random_uuid();
 r2 uuid := gen_random_uuid();
 n integer;
 sample jsonb := '{"version":1,"storage":{},"characters":[]}'::jsonb;
begin
 begin
  -- No real user IDs or emails are involved. No auth sign-in/session is created.
  insert into auth.users(id,aud,role,created_at,updated_at) values
   (a,'authenticated','authenticated',now(),now()),(b,'authenticated','authenticated',now(),now());
  insert into public.admin_roles(user_id,role) values(b,'admin');
  perform set_config('request.jwt.claim.sub',a::text,true);
  perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','is_anonymous',false)::text,true);
  set local role authenticated;
  if auth.uid() is distinct from a or current_user <> 'authenticated' then raise exception 'Test identity A not applied'; end if;
  insert into public.account_sync_snapshots(user_id,revision,payload) values(a,r1,sample);
  if not exists(select 1 from public.account_sync_snapshots where user_id=a and revision=r1) then raise exception 'Own insert/read failed'; end if;
  begin
   insert into public.account_sync_snapshots(user_id,payload) values(b,sample);
   raise exception 'Foreign insert unexpectedly succeeded';
  exception when insufficient_privilege then null;
  end;
  begin
   insert into public.admin_roles(user_id,role) values(a,'admin');
   raise exception 'Self promotion unexpectedly succeeded';
  exception when insufficient_privilege then null;
  end;
  if exists(select 1 from public.admin_roles where user_id=b) then raise exception 'Foreign admin role disclosed'; end if;
  update public.account_sync_snapshots set revision=r2 where user_id=a and revision=r1;
  get diagnostics n = row_count;
  if n<>1 then raise exception 'Current revision update failed'; end if;
  update public.account_sync_snapshots set revision=gen_random_uuid() where user_id=a and revision=r1;
  get diagnostics n = row_count;
  if n<>0 then raise exception 'Stale revision update succeeded'; end if;
  begin
   update public.account_sync_snapshots set payload='{}'::jsonb where user_id=a;
   raise exception 'Invalid payload unexpectedly accepted';
  exception when check_violation then null;
  end;
  begin
   delete from public.account_sync_snapshots where user_id=a;
   raise exception 'Client delete unexpectedly succeeded';
  exception when insufficient_privilege then null;
  end;
  perform set_config('request.jwt.claim.sub',b::text,true);
  perform set_config('request.jwt.claims',jsonb_build_object('sub',b,'role','authenticated','is_anonymous',false)::text,true);
  if auth.uid() is distinct from b then raise exception 'Test identity B not applied'; end if;
  if exists(select 1 from public.account_sync_snapshots where user_id=a) then raise exception 'Foreign snapshot disclosed'; end if;
  update public.account_sync_snapshots set revision=gen_random_uuid() where user_id=a and revision=r2;
  get diagnostics n = row_count;
  if n<>0 then raise exception 'Foreign snapshot changed'; end if;
  if not exists(select 1 from public.admin_roles where user_id=b and role='admin') then raise exception 'Own role unreadable'; end if;
  begin
   update public.admin_roles set role='owner' where user_id=b;
   raise exception 'Role escalation unexpectedly succeeded';
  exception when insufficient_privilege then null;
  end;
  insert into public.account_sync_snapshots(user_id,payload) values(b,sample);
  if not exists(select 1 from public.account_sync_snapshots where user_id=b) then raise exception 'Account B own snapshot missing'; end if;
  perform set_config('request.jwt.claims',jsonb_build_object('sub',b,'role','authenticated','is_anonymous',true)::text,true);
  if exists(select 1 from public.account_sync_snapshots where user_id=b) then raise exception 'Anonymous auth snapshot read succeeded'; end if;
  if exists(select 1 from public.admin_roles where user_id=b) then raise exception 'Anonymous auth role read succeeded'; end if;
  update public.account_sync_snapshots set revision=gen_random_uuid() where user_id=b;
  get diagnostics n = row_count;
  if n<>0 then raise exception 'Anonymous auth update succeeded'; end if;
  reset role;
  -- Owner/admin are application roles, not database bypass privileges.
  -- Change only the two rollback-only fixtures as the database administrator.
  insert into public.admin_roles(user_id,role) values(a,'admin');
  update public.admin_roles set role='owner' where user_id=b;
  perform set_config('request.jwt.claims',jsonb_build_object('sub',b,'role','authenticated','is_anonymous',false)::text,true);
  set local role authenticated;
  if not exists(select 1 from public.admin_roles where user_id=b and role='owner') then raise exception 'Owner own role unreadable'; end if;
  if exists(select 1 from public.admin_roles where user_id=a) then raise exception 'Owner can read foreign role before management API'; end if;
  begin
   update public.admin_roles set role='owner' where user_id=a;
   raise exception 'Owner direct role update unexpectedly succeeded';
  exception when insufficient_privilege then null;
  end;
  begin
   delete from public.admin_roles where user_id=b;
   raise exception 'Owner direct role deletion unexpectedly succeeded';
  exception when insufficient_privilege then null;
  end;
  reset role;
  delete from public.admin_roles where user_id=b;
  set local role authenticated;
  if exists(select 1 from public.admin_roles where user_id=b) then raise exception 'Revoked role still visible'; end if;
  reset role;
  if has_table_privilege('anon','public.admin_roles','SELECT') or has_table_privilege('anon','public.admin_roles','INSERT') or has_table_privilege('anon','public.admin_roles','UPDATE') or has_table_privilege('anon','public.admin_roles','DELETE') then raise exception 'Guest has role table privileges'; end if;
  if not exists(select 1 from public.account_sync_snapshots where user_id=a and revision=r2 and payload=sample) then raise exception 'Account A snapshot altered'; end if;
  raise sqlstate 'ZF001' using message='FORGE fixture rollback';
 exception when sqlstate 'ZF001' then
  null;
 end;
 -- The exception block is a subtransaction: all fixture writes were rolled back.
 if exists(select 1 from auth.users where id in(a,b)) or
    exists(select 1 from public.account_sync_snapshots where user_id in(a,b)) or
    exists(select 1 from public.admin_roles where user_id in(a,b)) then
  raise exception 'Fixture cleanup failed';
 end if;
end
$forge$;
select 'PASS: two synthetic accounts, RLS, owner/admin/guest role isolation, revocation, stale revision, payload checks, rollback' as result;
