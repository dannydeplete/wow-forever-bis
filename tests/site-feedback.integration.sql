begin;
select set_config('request.jwt.claim.sub',(select user_id::text from public.admin_roles where role in ('owner','admin') limit 1),true) is not null;
set local role authenticated;
do $$
declare me text:=auth.uid()::text; r jsonb; k uuid; body text:='Fixture '||gen_random_uuid();
begin
 if me is null then raise exception 'missing admin fixture';end if;
 if has_table_privilege('authenticated','public.site_feedback','select') or has_table_privilege('anon','public.site_feedback','insert') or has_function_privilege('anon','public.submit_feedback(text,text,text)','execute') or has_function_privilege('anon','public.manage_feedback(text,integer,uuid,integer,text)','execute') then raise exception 'grants';end if;
 begin perform public.submit_feedback('bug','general','    x   ');raise exception 'short';exception when others then if sqlerrm<>'invalid message' then raise;end if;end;
 perform public.submit_feedback('idea','raidView',body);
 perform public.submit_feedback('idea','raidView',body);
 r:=public.manage_feedback();
 if (select count(*) from jsonb_array_elements(r) t where t->>'message'=body)<>1 or (r->0)?'author_id' then raise exception 'projection';end if;
 select (t->>'id')::uuid into k from jsonb_array_elements(r) t where t->>'message'=body;
 perform set_config('request.jwt.claim.sub',gen_random_uuid()::text,true);
 begin perform public.manage_feedback();raise exception 'foreign';exception when others then if sqlerrm<>'not available' then raise;end if;end;
 begin perform public.manage_feedback('all',0,k,1,'done');raise exception 'foreign update';exception when others then if sqlerrm<>'not available' then raise;end if;end;
 perform set_config('request.jwt.claim.sub',me,true);
 r:=public.manage_feedback('done',0,k,1,'done');
 if not exists(select from jsonb_array_elements(r) t where t->>'message'=body and t->>'revision'='2') then raise exception 'status';end if;
 begin perform public.manage_feedback('open',0,k,1,'review');raise exception 'unexpected';exception when others then if sqlerrm<>'stale' then raise;end if;end;
end $$;
rollback;