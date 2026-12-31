begin;
select set_config('request.jwt.claim.sub',(select id::text from auth.users limit 1),true) is not null;
set local role authenticated;
do $$
declare c text; a jsonb;
begin
 insert into public.raid_events(title,starts_at,capacity,web_signup,sr_limit,loot_zone) values('Zone smoke',now(),20,true,1,'hyjal-summit') returning code into c;
 perform set_config('test.code',c,true);
 begin update public.raid_events set loot_zone='all' where code=c; raise exception 'zone editable'; exception when insufficient_privilege then null;end;
 update public.raid_events set published=true where code=c;
 if public.raid_by_code(c)->>'loot_zone' is distinct from 'hyjal-summit' then raise exception 'projection';end if;
 begin perform public.raid_reservations(c,true,null,'add',6622,0); raise exception 'HR outside zone';
 exception when others then if sqlerrm<>'wrong zone' then raise;end if;end;
 a:=public.raid_reservations(c,true,null,'add',272403,0);
 if not (a->'allowed' @> '[272403]'::jsonb) or a->'allowed' @> '[6622]'::jsonb then raise exception 'allowed';end if;
 perform public.raid_reservations(c,true,null,'open',null,1);
end $$;
select set_config('request.jwt.claim.sub','',true) is not null;
set local role anon;
do $$
declare c text:=current_setting('test.code');k text:=repeat('b',64);a jsonb;
begin
 perform public.raid_my_signup(c,k,0,'Test Mage','frost-mage','yes');
 begin perform public.raid_reservations(c,false,k,'add',278556,2,1);raise exception 'SR outside zone';
 exception when others then if sqlerrm<>'wrong zone' then raise;end if;end;
 a:=public.raid_reservations(c,false,k,'add',278204,2,1);
 if a->>'signupSpec' is distinct from 'frost-mage' or a::text like '%Test Mage%' or public.raid_reservations(c)->>'signupSpec' is not null then raise exception 'privacy';end if;
end $$;
rollback;
