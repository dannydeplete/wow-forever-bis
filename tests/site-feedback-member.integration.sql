begin;
select set_config('request.jwt.claim.sub',gen_random_uuid()::text,true) is not null;
insert into auth.users(id) values(auth.uid());
set local role authenticated;
do $$
begin
 for i in 1..5 loop
  if not public.submit_feedback('bug','general','Fixture test # '||i) then raise exception 'missing submission';end if;
 end loop;
 begin perform public.submit_feedback('bug','general','Fixture over limit');raise exception 'unexpected submission';exception when others then if sqlerrm<>'rate limited' then raise;end if;end;
 begin perform public.manage_feedback();raise exception 'foreign read';exception when others then if sqlerrm<>'not available' then raise;end if;end;
 begin perform public.manage_feedback('all',0,gen_random_uuid(),1,'done');raise exception 'foreign change';exception when others then if sqlerrm<>'not available' then raise;end if;end;
end $$;
rollback;
