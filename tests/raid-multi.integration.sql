begin;
select set_config('request.jwt.claim.sub',(select id::text from auth.users limit 1),true) is not null;
set local role authenticated;
do $$
declare c text; a jsonb; k text:=repeat('b',64); hidden boolean;
begin
 foreach hidden in array array[false,true] loop
 insert into public.raid_events(title,starts_at,capacity,web_signup,sr_limit,sr_per_item,blind_sr)
 values('Multi smoke',now(),20,true,3,2,hidden) returning code into c;
 update public.raid_events set published=true where code=c;
 perform public.raid_reservations(c,true,null,'open',null,0);
 perform public.raid_my_signup(c,null,0,'Alice','frost-mage','yes');
 perform public.raid_my_signup(c,k,0,'Bob','holy-priest','yes');
 perform public.raid_reservations(c,false,k,'add',647,1,1);
 a:=public.raid_reservations(c,false,k,'increase',647,2,1);
 if a#>>'{items,0,ownCount}' is distinct from '2' or a->>'perItem' is distinct from '2' then raise exception 'quantity';end if;
 if hidden and (a#>>'{items,0,count}' is not null or a#>>'{items,0,players}' is not null) then raise exception 'leak';end if;
 begin perform public.raid_reservations(c,false,k,'increase',647,3,1);raise exception 'overflow';
 exception when others then if sqlerrm<>'item limit' then raise;end if;end;
 perform public.raid_reservations(c,false,null,'add',647,3,1);
 a:=public.raid_reservations(c,true);
 if a#>>'{items,0,players}' is distinct from '2' or a#>>'{items,0,count}' is distinct from '3' or jsonb_array_length(a#>'{items,0,names}')<>3 then raise exception 'totals';end if;
 perform public.raid_reservations(c,false,k,'add',812,4,1);
 begin perform public.raid_reservations(c,false,k,'increase',812,5,1);raise exception 'total';
 exception when others then if sqlerrm<>'limit' then raise;end if;end;
 a:=public.raid_reservations(c,false,k,'remove',647,5,1);
 if a#>>'{items,0,ownCount}' is distinct from '1' then raise exception 'minus';end if;
 begin perform public.raid_reservations(c,false,k,'increase',647,5,1);raise exception 'version';
 exception when others then if sqlerrm<>'stale' then raise;end if;end;
 perform public.raid_reservations(c,true,null,'locked',null,6);
 begin perform public.raid_reservations(c,false,k,'increase',647,7,1);raise exception 'lock';
 exception when others then if sqlerrm<>'locked' then raise;end if;end;
 end loop;
end $$;
rollback;
