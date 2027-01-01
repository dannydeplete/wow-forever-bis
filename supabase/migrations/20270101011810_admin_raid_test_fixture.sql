-- Read-only fixture generator. No production event, account or reservation is returned or written.
create function public.raid_test_fixture(p_scenario text)
returns jsonb language plpgsql stable security invoker set search_path='' as $$
declare
 cap int; total int; players jsonb;
 specs text[]:=array['protection-warrior','feral-bear-druid','holy-priest','restoration-druid','holy-paladin',
  'restoration-shaman','discipline-priest','frost-mage','fury-warrior','combat-rogue',
  'affliction-warlock','marksmanship-hunter','balance-druid','elemental-shaman','shadow-priest',
  'beast-mastery-hunter','fire-mage','retribution-paladin','feral-cat-druid','enhancement-shaman'];
begin
 if not exists(select 1 from public.admin_roles where user_id=auth.uid() and role in ('owner','admin'))
  then raise exception 'admin required' using errcode='42501';end if;
 if p_scenario is null or p_scenario not in ('full','short','large','bench','stress','reserve','missing') then raise exception 'unknown scenario';end if;
 cap:=case when p_scenario in ('large','stress') then 40 else 20 end;
 total:=case p_scenario when 'short' then 16 when 'bench' then 27 when 'stress' then 120 else cap end;
 select jsonb_agg(jsonb_build_object('id','test-'||i,'character_name','Test '||lpad(i::text,3,'0'),
  'spec',case when p_scenario='missing' then 'frost-mage' when p_scenario='short' and i<=2 then 'fire-mage' else specs[1+(i-1)%20] end,
  'attendance','yes','revision',1,'placement',case when i<=cap then 'confirmed' else 'bench' end,
  'seat',case when i<=cap then i end) order by i) into players from generate_series(1,total) i;
 return jsonb_build_object('scenario',p_scenario,'capacity',cap,'rows',players);
end $$;
revoke all on function public.raid_test_fixture(text) from public,anon,authenticated;
grant execute on function public.raid_test_fixture(text) to authenticated;
