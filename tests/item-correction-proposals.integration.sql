-- FORGE: transactional proposal/review test; all fixture rows roll back.
do $test$
declare
  a uuid:=gen_random_uuid(); b uuid:=gen_random_uuid(); c uuid:=gen_random_uuid();
  sa uuid:=gen_random_uuid(); sb uuid:=gen_random_uuid(); sc uuid:=gen_random_uuid(); sx uuid:=gen_random_uuid();
  item text:=(900000000+floor(random()*99999999)::int)::text;
  p1 text; p2 text; p3 text; n integer;
begin
  if has_function_privilege('anon','public.submit_item_correction(text,text,text,jsonb,jsonb,text,text)','execute')
    or has_function_privilege('anon','public.list_item_corrections(text,bigint,integer)','execute')
    or has_function_privilege('anon','public.review_item_correction(bigint,text)','execute')
    or has_table_privilege('authenticated','forge_private.item_correction_proposals','select')
    or has_table_privilege('authenticated','forge_private.item_correction_proposals','insert')
    or has_table_privilege('authenticated','forge_private.item_correction_proposals','update')
    or has_table_privilege('authenticated','forge_private.item_correction_proposals','delete') then raise exception 'Unexpected grants'; end if;
  begin
    insert into auth.users(id,aud,role,created_at,updated_at) values
      (a,'authenticated','authenticated',now(),now()),(b,'authenticated','authenticated',now(),now()),(c,'authenticated','authenticated',now(),now());
    insert into public.admin_roles(user_id,role) values(a,'owner'),(b,'admin');
    insert into auth.sessions(id,user_id,created_at,updated_at,not_after) values
      (sa,a,now(),now(),now()+interval '1 hour'),(sb,b,now(),now(),now()+interval '1 hour'),
      (sc,c,now(),now(),now()+interval '1 hour'),(sx,a,now(),now(),now()-interval '1 hour');
    perform set_config('request.jwt.claim.sub',b::text,true);
    perform set_config('request.jwt.claims',jsonb_build_object('sub',b,'role','authenticated','session_id',sb,'is_anonymous',false)::text,true);
    set local role authenticated;
    p1:=public.submit_item_correction(item,'Synthetic fixture','armor','12'::jsonb,'14'::jsonb,'test source','test reason');
    p2:=public.submit_item_correction(item,'Synthetic fixture','slot','"Head"'::jsonb,'"Chest"'::jsonb,'test source','test reason');
    if not exists(select 1 from public.list_item_corrections('pending',null,50) where proposal_id=p1 and submitted_by=b and status='pending' and proposed_value='14'::jsonb and observed_value='12'::jsonb) then raise exception 'Submission visibility failed'; end if;
    begin perform public.submit_item_correction(item,'Synthetic fixture','armor','12'::jsonb,'15'::jsonb,'test','test'); raise exception 'Duplicate accepted'; exception when unique_violation then null; end;
    begin perform public.submit_item_correction(item,'Synthetic fixture','stats.__proto__','1'::jsonb,'2'::jsonb,'test','test'); raise exception 'Invalid field accepted'; exception when check_violation then null; end;
    begin perform public.submit_item_correction(item,'Synthetic fixture','speed','1'::jsonb,'-2'::jsonb,'test','test'); raise exception 'Negative value accepted'; exception when check_violation then null; end;
    begin perform public.submit_item_correction(item,'Synthetic fixture','minDamage','1'::jsonb,'true'::jsonb,'test','test'); raise exception 'Boolean value accepted'; exception when check_violation then null; end;
    begin perform public.submit_item_correction(item,'Synthetic fixture','maxDamage','1'::jsonb,'1'::jsonb,'test','test'); raise exception 'No-op accepted'; exception when check_violation then null; end;
    begin perform public.review_item_correction(p1::bigint,'approved'); raise exception 'Admin can approve'; exception when insufficient_privilege then null; end;
    perform set_config('request.jwt.claim.sub',c::text,true);
    perform set_config('request.jwt.claims',jsonb_build_object('sub',c,'role','authenticated','session_id',sc,'is_anonymous',false)::text,true);
    begin perform * from public.list_item_corrections('all',null,1); raise exception 'User can read'; exception when insufficient_privilege then null; end;
    begin perform public.submit_item_correction(item,'Synthetic fixture','stats.STRENGTH','1'::jsonb,'2'::jsonb,'test','test'); raise exception 'User can submit'; exception when insufficient_privilege then null; end;
    perform set_config('request.jwt.claim.sub',a::text,true);
    perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','session_id',sx,'is_anonymous',false)::text,true);
    begin perform public.review_item_correction(p1::bigint,'approved'); raise exception 'Expired session accepted'; exception when insufficient_privilege then null; end;
    perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','session_id',sa,'is_anonymous',true)::text,true);
    begin perform public.review_item_correction(p1::bigint,'approved'); raise exception 'Anonymous owner accepted'; exception when insufficient_privilege then null; end;
    perform set_config('request.jwt.claims',jsonb_build_object('sub',a,'role','authenticated','session_id',sa,'is_anonymous',false)::text,true);
    if public.review_item_correction(p1::bigint,'approved') is distinct from 'approved' then raise exception 'Approve failed'; end if;
    if public.review_item_correction(p2::bigint,'rejected') is distinct from 'rejected' then raise exception 'Reject failed'; end if;
    begin perform public.review_item_correction(p1::bigint,'rejected'); raise exception 'Double review accepted'; exception when serialization_failure then null; end;
    begin perform public.submit_item_correction(item,'Synthetic fixture','armor','12'::jsonb,'15'::jsonb,'test','test'); raise exception 'Approved conflict accepted'; exception when unique_violation then null; end;
    p3:=public.submit_item_correction(item,'Synthetic fixture','slot','"Head"'::jsonb,'"Shoulder"'::jsonb,'test','test');
    if not exists(select 1 from public.list_item_corrections('approved',null,50) where proposal_id=p1 and reviewed_by=a and reviewed_at is not null) then raise exception 'Review audit failed'; end if;
    if not exists(select 1 from public.list_item_corrections('rejected',null,50) where proposal_id=p2 and reviewed_by=a) then raise exception 'Reject audit failed'; end if;
    select count(*) into n from public.list_item_corrections('all',null,1);
    if n<>1 then raise exception 'Page limit failed'; end if;
    reset role;
    raise sqlstate 'ZF004' using message='fixture rollback';
  exception when sqlstate 'ZF004' then null;
  end;
  if exists(select 1 from auth.users where id in(a,b,c)) or exists(select 1 from auth.sessions where id in(sa,sb,sc,sx))
     or exists(select 1 from public.admin_roles where user_id in(a,b,c)) or exists(select 1 from forge_private.item_correction_proposals where submitted_by in(a,b,c)) then raise exception 'Fixture cleanup failed'; end if;
end
$test$;
select 'PASS: item proposals, validation, owner review, duplicate/stale protection, role denial, rollback' as result;
