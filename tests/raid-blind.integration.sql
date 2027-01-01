begin;
select set_config('request.jwt.claim.sub',(select id::text from auth.users limit 1),true) is not null;
select set_config('test.uid',current_setting('request.jwt.claim.sub'),true) is not null;
set local role authenticated;
do $$
declare c text; a jsonb;
begin
 if has_column_privilege('authenticated','public.raid_events','blind_sr','update') then raise exception 'mutable';end if;
 insert into public.raid_events(title,starts_at,capacity,web_signup,sr_limit,blind_sr)
 values('Blind smoke',now(),20,true,2,true) returning code into c;
 perform set_config('test.code',c,true);
 update public.raid_events set published=true where code=c;
 if public.raid_by_code(c)->>'blind' is distinct from 'true' then raise exception 'rule';end if;
 perform public.raid_reservations(c,true,null,'add',647,0);
 perform public.raid_reservations(c,true,null,'open',null,1);
 perform public.raid_my_signup(c,null,0,'Mage Test','frost-mage','yes');
 perform public.raid_reservations(c,false,null,'add',812,2,1);
 perform public.raid_reservations(c,false,null,'add',871,3,1);
end $$;
select set_config('request.jwt.claim.sub','',true) is not null;
set local role anon;
do $$
declare c text:=current_setting('test.code');k text:=repeat('b',64);a jsonb;
begin
 a:=public.raid_reservations(c);
 if jsonb_array_length(a->'items')<>1 or a#>>'{items,0,item}' is distinct from '647' then raise exception 'spectator';end if;
 perform public.raid_my_signup(c,k,0,'Tank Test','protection-warrior','yes');
 a:=public.raid_reservations(c,false,k,'add',812,4,1);
 if jsonb_array_length(a->'items')<>2 or a#>>'{items,1,item}' is distinct from '812' or
 a#>>'{items,1,mine}' is distinct from 'true' or a#>>'{items,1,count}' is not null or
 a#>>'{items,1,names}' is not null then raise exception 'guest privacy';end if;
end $$;
select set_config('request.jwt.claim.sub',current_setting('test.uid'),true) is not null;
set local role authenticated;
do $$
declare c text:=current_setting('test.code');a jsonb;
begin
 a:=public.raid_reservations(c,true,null,'locked',null,5);
 if a#>>'{items,1,count}' is distinct from '2' or jsonb_array_length(a#>'{items,1,names}')<>2 then raise exception 'lead';end if;
 a:=public.raid_reservations(c);
 if a#>>'{items,1,count}' is not null or a::text like '%Tank Test%' then raise exception 'locked privacy';end if;
end $$;
rollback;
