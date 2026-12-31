begin;
select set_config('request.jwt.claim.sub',(select id::text from auth.users limit 1),true) is not null;
set local role authenticated;
do $$
declare c text; a jsonb;
begin
 insert into public.raid_events(title,starts_at,capacity,web_signup) values('Signup smoke',now(),1,true) returning code into c;
 perform set_config('test.raid_code',c,true);
 begin perform public.raid_my_signup(c);raise exception 'draft leak';
 exception when others then if sqlerrm<>'registration closed' then raise; end if; end;
 update public.raid_events set published=true where code=c;
 a:=public.raid_my_signup(c,null,0,'Test Mage','frost-mage','yes');
 if a->>'placement'<>'open' or a ? 'user_id' then raise exception 'account create'; end if;
end $$;
select set_config('test.previous_uid',current_setting('request.jwt.claim.sub'),true) is not null;
select set_config('request.jwt.claim.sub','',true) is not null;
set local role anon;
do $$
declare c text:=current_setting('test.raid_code'); k text:=repeat('a',64); g jsonb;
begin
 if has_table_privilege('anon','public.raid_signups','select') or has_function_privilege('anon','public.raid_roster(text,uuid,int,text)','execute') then raise exception 'grants';end if;
 g:=public.raid_my_signup(c,k,0,'Test Druid','restoration-druid','yes');
 if g ? 'guest_hash' or public.raid_my_signup(c,repeat('b',64)) is not null then raise exception 'guest privacy';end if;
 begin perform public.raid_my_signup(c,repeat('c',64),0,'test mage','holy-priest','yes');raise exception 'duplicate';exception when unique_violation then null;end;
 begin perform public.raid_my_signup(c,k,0,'Test Druid','restoration-druid','yes');raise exception 'stale';exception when others then if sqlerrm<>'signup changed' then raise;end if;end;
end $$;
select set_config('request.jwt.claim.sub',current_setting('test.previous_uid'),true) is not null;
set local role authenticated;
do $$
declare c text:=current_setting('test.raid_code');r jsonb;g uuid;m uuid;
begin
 r:=public.raid_roster(c);
 if jsonb_array_length(r)<>2 or r->0 ? 'guest_hash' or r->0 ? 'user_id' then raise exception 'projection';end if;
 g:=(r->0->>'id')::uuid; m:=(r->1->>'id')::uuid;
 perform public.raid_roster(c,g,1,'confirmed');
 begin perform public.raid_roster(c,m,1,'confirmed');raise exception 'overbook';exception when others then if sqlerrm<>'raid full' then raise;end if;end;
 perform public.raid_roster(c,m,1,'bench');
 if public.raid_my_signup(c,repeat('a',64),2,'Test Druid','restoration-druid','no')->>'placement'<>'open' then raise exception 'cancel';end if;
 perform public.raid_roster(c,m,2,'confirmed');
 perform set_config('request.jwt.claim.sub',gen_random_uuid()::text,true);
 begin perform public.raid_roster(c);raise exception 'foreign';exception when others then if sqlerrm<>'not available' then raise;end if;end;
end $$;
reset role;
do $$ begin
 if (select count(*) from public.raid_signup_history h join public.raid_signups s on h.signup_id=s.id where s.raid_code=current_setting('test.raid_code'))<>4 then raise exception 'backup';end if;
end $$;
rollback;
