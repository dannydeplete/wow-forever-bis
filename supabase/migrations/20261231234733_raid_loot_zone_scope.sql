-- Direct drops from numeric tooltip records, Pages run 53054245301.
alter table public.raid_events add column loot_zone text not null default 'all'
 check(loot_zone in ('all','hyjal-summit','barrow-deeps','onyxias-lair'));
grant insert(loot_zone) on public.raid_events to authenticated;
create table public.raid_loot_zones(
 zone text not null, item_id int not null references public.raid_loot_ids(item_id),
 primary key(zone,item_id)
);
alter table public.raid_loot_zones enable row level security;
revoke all on public.raid_loot_zones from public,anon,authenticated;
insert into public.raid_loot_zones select 'hyjal-summit',unnest(array[272403,278204,278205,278207,278208,278209,278210,278211,278212,278215,278216,278217,278218,278219,278220,278224,278226,278228,278229,278236,278237,278239,278247,278248,278250,278251,278255,278256,278257,278259,278260,278263,278267,278269,278270,278271,278272,278273,278274,278275,278277,278278,278280,278294,278295,278296,278297,278298,278300,278301,278302,278303,278304,278305,278306,278307,278308,278311,278314,278315,278317,278318,278320,278321,278322,278323,278389,278390,278392,278395,278405,278408,278409,278410,278412,278413,278414,278416,278418,278420,278422,278424,278426,278427,278428,278429,278430,278432,278433,278434,278435,278436,278441,278442,278443,278444,278445,278446,278447,278448,278451,278452,278453,278455,278457,278459,278460,278461,278463,278464,278474,278475,278477,278478,278480,278481,278486,278488,278495,278496,278497,278498,278499,278500,278501,278502,278505,278506,278507,278508,278509,278510,278513,278519,278520,278522,278537,278538,278539,278541,278542,278546,279482,279484,279486,279487,279489,279490,279491,279518,280205,280206,280207,280208,280209,280210,280212,280213,280450,280452,280454,280876,280878,280879,280882,280883,280889,280894,280896,280897,280900,280902,280903,280906,280908,280909,280912,280917,280919,280921,280926,280929,280932,280939,280941,280942,280945,280953,280955,280956,280987,280988,280990,280993,280996,281002]);
insert into public.raid_loot_zones select 'barrow-deeps',unnest(array[278556,278607,278608,278613,278614,278615,278616,278658,278659,278660,278661,278663,278664,278666,278667,278669,278670,278671,278678,278685,278913,278914,278915,278916,278917,278920,278921,278922,278923,278924,278925,278926,278928,278930,278932,278933,278934,278935,278936,278938,278939,278940,278941,278945,278946,278947,278948,278951,278957,278958,278959,278961,278962,278964,278965,278966,278967,278968,278969,278971,278975,278976,278977,278978,278979,278981,278985,278986,278988,278989,278990,278992,279494,279495,279496,279497,279498,279499,279503,280451,280453,280872,280875,280886,280888,280893,280895,280899,280901,280905,280913,280915,280938,280940,280971,280989,280991]);
insert into public.raid_loot_zones select 'onyxias-lair',unnest(array[6622,10252,17067,17068,17078,18205,228166,278548,278549,278550,278551,278552,279047,280455,280877,280887,280898,280904,280910,280924,280937,280963]);
create or replace function public.raid_by_code(p_code text) returns jsonb language sql stable security definer set search_path='' as $$
 select jsonb_build_object('code',code,'title',title,'starts_at',starts_at,'capacity',capacity,'loot_zone',loot_zone,
 'sr_limit',sr_limit,'rules',rules,'discord_message',discord_message,'web_signup',web_signup)
 from public.raid_events where published and code=p_code and p_code ~ '^[A-F0-9]{12}$'
$$;

create or replace function public.raid_reservations(p_code text,p_lead boolean default false,p_secret text default null,
 p_action text default 'read',p_item integer default null,p_version integer default null,p_signup_revision integer default null)
 returns jsonb language plpgsql security definer set search_path='' as $$
declare
 e public.raid_events; me public.raid_signups; state public.raid_reserve_state;
 mine uuid; groups_json jsonb;
begin
 if p_lead is null or p_action is null then raise exception 'invalid request'; end if;
 select * into e from public.raid_events where code=p_code and
 ((p_lead and owner_id=auth.uid()) or (not p_lead and published)) for update;
 if not found then raise exception 'raid unavailable'; end if;
 if not p_lead and e.web_signup then
  select * into me from public.raid_signups where raid_code=p_code and
   ((p_secret is null and user_id=auth.uid()) or
    (p_secret ~ '^[a-f0-9]{64}$' and guest_hash=sha256(convert_to(p_secret,'UTF8'))));
  if me.attendance='yes' then mine:=me.id; end if;
 end if;
 select * into state from public.raid_reserve_state where code=p_code;
 if not found then
  if not p_lead then return jsonb_build_object('phase','draft'); end if;
  insert into public.raid_reserve_state(code) values(p_code) returning * into state;
 end if;
 if not p_lead and state.phase='draft' then return jsonb_build_object('phase','draft'); end if;
 if p_action<>'read' then
  if p_version is distinct from state.version then raise exception 'stale'; end if;
  if p_lead and p_action in ('open','locked') then
   if p_action='locked' and state.phase<>'open' then raise exception 'invalid phase'; end if;
   state.phase:=p_action;
  elsif p_action in ('add','remove') then
   if state.phase='locked' then raise exception 'locked'; end if;
   if not p_lead and (mine is null or state.phase<>'open' or p_signup_revision is distinct from me.revision)
    then raise exception 'signup required'; end if;
   if p_action='remove' then
    update public.raid_reserves set ended_at=now() where code=p_code and item_id=p_item
     and signup_id is not distinct from mine and ended_at is null;
    if not found then raise exception 'not reserved'; end if;
   else
    if not exists(select from public.raid_loot_ids where item_id=p_item) then raise exception 'unknown item'; end if;
    if e.loot_zone<>'all' and not exists(select from public.raid_loot_zones where zone=e.loot_zone and item_id=p_item)
     then raise exception 'wrong zone'; end if;
    if exists(select from public.raid_reserves where code=p_code and item_id=p_item and ended_at is null
       and (p_lead or signup_id is null or signup_id=mine)) then raise exception 'conflict'; end if;
    if not p_lead and (select count(*) from public.raid_reserves where signup_id=mine and ended_at is null)>=e.sr_limit
       then raise exception 'limit'; end if;
    insert into public.raid_reserves(code,item_id,signup_id) values(p_code,p_item,mine);
   end if;
  else raise exception 'action denied'; end if;
  update public.raid_reserve_state set phase=state.phase,version=version+1 where code=p_code returning * into state;
 end if;
 select coalesce(jsonb_agg(jsonb_build_object('item',a.item_id,'hr',a.hr,'count',a.n,'mine',a.own,'names',a.names) order by a.item_id),'[]'::jsonb)
 into groups_json from (
  select r.item_id,bool_or(r.signup_id is null) hr,count(r.signup_id) n,
   coalesce(bool_or(r.signup_id=mine),false) own,
   case when p_lead then jsonb_agg(s.character_name order by s.character_name) filter(where s.id is not null) end names
  from public.raid_reserves r left join public.raid_signups s on s.id=r.signup_id
  where r.code=p_code and r.ended_at is null group by r.item_id
 ) a;
 return jsonb_build_object('phase',state.phase,'version',state.version,'items',groups_json,
  'zone',e.loot_zone,'allowed',case when e.loot_zone<>'all' then (select jsonb_agg(item_id order by item_id) from public.raid_loot_zones where zone=e.loot_zone) end,
  'signupSpec',me.spec,
  'limit',case when e.web_signup then e.sr_limit else 0 end,'eligible',mine is not null,'signupRevision',me.revision);
end $$;
revoke all on function public.raid_reservations(text,boolean,text,text,integer,integer,integer) from public,anon,authenticated;
grant execute on function public.raid_reservations(text,boolean,text,text,integer,integer,integer) to anon,authenticated;
