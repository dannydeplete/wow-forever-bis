begin;
select set_config('request.jwt.claim.sub',(select id::text from auth.users limit 1),true) is not null;
set local role authenticated;
do $$
declare c text;a jsonb;
begin
 if has_function_privilege('anon','public.raid_agenda()','execute') then raise exception 'anon';end if;
 insert into public.raid_events(title,starts_at,capacity,web_signup,sr_limit,sr_per_item) values('Agenda',now()+interval '1 minute',20,true,2,2) returning code into c;
 if not exists(select from jsonb_array_elements(public.raid_agenda()) x where x->>'code'=c and x->>'published'='false') then raise exception 'draft';end if;
 update public.raid_events set published=true where code=c;
 perform public.raid_reservations(c,true,null,'open',null,0);
 perform public.raid_my_signup(c,null,0,'Alice','frost-mage','yes');
 perform public.raid_my_signup(c,repeat('b',64),0,'Guest Test','holy-priest','yes');
 perform public.raid_reservations(c,false,null,'add',647,1,1);
 perform public.raid_reservations(c,false,null,'increase',647,2,1);
 select x into a from jsonb_array_elements(public.raid_agenda()) x where x->>'code'=c;
 if a->>'used' is distinct from '2' or a->>'character_name' is distinct from 'Alice' or a::text like '%Guest Test%' or a?'user_id' then raise exception 'projection';end if;
 perform set_config('request.jwt.claim.sub',gen_random_uuid()::text,true);
 if public.raid_agenda()<>'[]'::jsonb then raise exception 'foreign';end if;
end $$;
rollback;
