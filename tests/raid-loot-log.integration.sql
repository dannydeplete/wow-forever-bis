begin;
select set_config('request.jwt.claim.sub',(select id::text from auth.users limit 1),true) is not null;
set local role authenticated;
do $$
declare c text;a jsonb;
begin
 if has_table_privilege('authenticated','public.raid_loot_history','select') or has_function_privilege('anon','public.raid_loot_log(text,text,int,int,int,text,text,int)','execute') then raise exception 'direct';end if;
 insert into public.raid_events(title,starts_at,capacity,web_signup,loot_zone) values('Log',now(),20,true,'hyjal-summit') returning code into c;
 perform public.raid_reservations(c,true,null,'open',null,0);
 begin perform public.raid_loot_log(c,'award',0,1,278204,'Alice');raise exception 'open';
 exception when others then if sqlerrm<>'not locked' then raise;end if;end;
 perform public.raid_reservations(c,true,null,'locked',null,1);
 begin perform public.raid_loot_log(c,'award',0,2,647,'Alice');raise exception 'zone';
 exception when others then if sqlerrm<>'invalid drop' then raise;end if;end;
 a:=public.raid_loot_log(c,'award',0,2,278204,'Alice','Testboss');
 if a#>>'{entries,0,recipient}' is distinct from 'Alice' or a#>>'{entries,0,boss}' is distinct from 'Testboss' then raise exception 'missing';end if;
 begin perform public.raid_loot_log(c,'award',0,2,278204,'Alice');raise exception 'duplicate';
 exception when others then if sqlerrm<>'stale' then raise;end if;end;
 a:=public.raid_loot_log(c,'reverse',1,p_reverse=>1);
 if a->>'seq' is distinct from '2' or a#>>'{entries,1,reverses}' is distinct from '1' then raise exception 'undo';end if;
 begin perform public.raid_loot_log(c,'reverse',2,p_reverse=>1);raise exception 'double';
 exception when others then if sqlerrm<>'invalid reversal' then raise;end if;end;
 perform set_config('request.jwt.claim.sub',gen_random_uuid()::text,true);
 begin perform public.raid_loot_log(c);raise exception 'foreign';
 exception when others then if sqlerrm<>'not available' then raise;end if;end;
end $$;
rollback;
