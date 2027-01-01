begin;
select set_config('request.jwt.claim.sub',(select id::text from auth.users limit 1),true) is not null;
set local role authenticated;
do $$
declare c text; a uuid; b uuid; r jsonb;
begin
 if has_function_privilege('anon','public.raid_move_seat(text,uuid,integer,text,integer,uuid,integer)','execute') then raise exception 'anon';end if;
 insert into public.raid_events(title,starts_at,capacity,web_signup) values('Seat smoke',now(),6,true) returning code into c;
 update public.raid_events set published=true where code=c;
 perform public.raid_my_signup(c,null,0,'Alice','frost-mage','yes');
 perform public.raid_my_signup(c,repeat('a',64),0,'Bob','holy-priest','yes');
 r:=public.raid_roster(c);
 a:=(r->0->>'id')::uuid;b:=(r->1->>'id')::uuid;
 if has_function_privilege('anon','public.raid_apply_groups(text,jsonb)','execute') then raise exception 'anon';end if;
 r:=jsonb_build_array(jsonb_build_object('id',a,'seat',1,'revision',1),jsonb_build_object('id',b,'seat',6,'revision',1));
 begin perform public.raid_apply_groups(c,jsonb_set(r,'{0,seat}','6')); raise exception 'duplicate';exception when others then if sqlerrm<>'layout changed' then raise;end if;end;
 perform public.raid_apply_groups(c,r);
 begin perform public.raid_apply_groups(c,r); raise exception 'stale';exception when others then if sqlerrm<>'layout changed' then raise;end if;end;
 r:=jsonb_build_array(jsonb_build_object('id',a,'seat',6,'revision',2),jsonb_build_object('id',b,'seat',1,'revision',2));
 perform public.raid_apply_groups(c,r);
 perform public.raid_pin_seat(c,a,3,true);
 r:=jsonb_build_array(jsonb_build_object('id',a,'seat',1,'revision',4),jsonb_build_object('id',b,'seat',6,'revision',3));
 begin perform public.raid_apply_groups(c,r); raise exception 'locked';exception when others then if sqlerrm<>'layout changed' then raise;end if;end;
end $$;
rollback;