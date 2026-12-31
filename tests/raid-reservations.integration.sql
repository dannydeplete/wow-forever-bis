begin;
select set_config('request.jwt.claim.sub',(select id::text from auth.users limit 1),true) is not null;
select set_config('test.uid',current_setting('request.jwt.claim.sub'),true) is not null;
set local role authenticated;
do $$
declare c text; a jsonb;
begin
 insert into public.raid_events(title,starts_at,capacity,web_signup,sr_limit) values('Reserve smoke',now(),20,true,1) returning code into c;
 perform set_config('test.code',c,true);
 update public.raid_events set published=true where code=c;
 perform public.raid_reservations(c,true,null,'add',647,0);
 if public.raid_reservations(c)->>'phase'<>'draft' then raise exception 'draft leak'; end if;
 perform public.raid_reservations(c,true,null,'open',null,1);
 perform public.raid_my_signup(c,null,0,'Mage Test','frost-mage','yes');
 perform public.raid_reservations(c,false,null,'add',812,2,1);
 begin perform public.raid_reservations(c,true,null,'add',812,3);raise exception 'HR displaced SR';
 exception when others then if sqlerrm<>'conflict' then raise; end if; end;
 perform set_config('request.jwt.claim.sub',gen_random_uuid()::text,true);
 begin perform public.raid_reservations(c,true);raise exception 'non owner';
 exception when others then if sqlerrm<>'raid unavailable' then raise; end if; end;
end $$;
select set_config('request.jwt.claim.sub','',true) is not null;
set local role anon;
do $$
declare c text:=current_setting('test.code');k text:=repeat('b',64);a jsonb;
begin
 if has_table_privilege('anon','public.raid_reserves','select') then raise exception 'grants';end if;
 perform public.raid_my_signup(c,k,0,'Tank Test','protection-warrior','yes');
 begin perform public.raid_reservations(c,false,k,'add',647,3,1);raise exception 'HR bypass';
 exception when others then if sqlerrm<>'conflict' then raise; end if; end;
 begin perform public.raid_reservations(c,false,k,'add',-1,3,1);raise exception 'item bypass';
 exception when others then if sqlerrm<>'unknown item' then raise; end if; end;
 a:=public.raid_reservations(c,false,k,'add',812,3,1);
 if a::text like '%Test%' or a#>>'{items,1,count}'<>'2' or a#>>'{items,1,mine}'<>'true' then raise exception 'guest projection';end if;
 begin perform public.raid_reservations(c,false,k,'add',871,4,1);raise exception 'quota bypass';
 exception when others then if sqlerrm<>'limit' then raise; end if; end;
 begin perform public.raid_reservations(c,false,k,'remove',812,3,1);raise exception 'version bypass';
 exception when others then if sqlerrm<>'stale' then raise; end if; end;
 begin perform public.raid_reservations(c,false,repeat('c',64),'remove',812,4,1);raise exception 'foreign';
 exception when others then if sqlerrm<>'signup required' then raise; end if; end;
 begin perform public.raid_reservations(c,false,k,'locked',null,4,1);raise exception 'guest lock';
 exception when others then if sqlerrm<>'action denied' then raise; end if; end;
end $$;
select set_config('request.jwt.claim.sub',current_setting('test.uid'),true) is not null;
set local role authenticated;
do $$
declare c text:=current_setting('test.code'); a jsonb;
begin
 a:=public.raid_reservations(c,true,null,'locked',null,4);
 if jsonb_array_length(a#>'{items,1,names}')<>2 then raise exception 'leader list';end if;
 begin perform public.raid_reservations(c,false,null,'remove',812,5,1);raise exception 'lock bypass';
 exception when others then if sqlerrm<>'locked' then raise; end if; end;
 perform public.raid_my_signup(c,null,1,'Mage Test','frost-mage','no');
 a:=public.raid_reservations(c,true,null,'open',null,6);
 if a#>>'{items,1,count}'<>'1' then raise exception 'withdrawal';end if;
 perform public.raid_reservations(c,true,null,'remove',647,7);
 perform public.raid_reservations(c,false,repeat('b',64),'remove',812,8,1);
 if public.raid_reservations(c,true)->'items'<>'[]'::jsonb then raise exception 'remove';end if;
end $$;
rollback;
