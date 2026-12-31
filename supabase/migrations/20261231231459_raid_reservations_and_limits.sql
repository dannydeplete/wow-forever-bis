-- Initial catalog from Pages 53017823881: numeric ID matches tooltip, artwork present.
create table public.raid_loot_ids(item_id integer primary key);
insert into public.raid_loot_ids select unnest(array[647,812,871,940,944,1443,1728,2100,2246,2662,6622,7371,8217,10247,10252,10256,10265,11662,11748,11815,11819,11822,11832,12103,12543,12545,12554,12590,12640,12651,12653,12654,12784,12927,12930,12936,12967,13023,13098,13170,13213,13249,13285,13340,13369,13396,13400,13409,13937,13938,13951,13965,13967,13968,14136,14140,14146,14152,14153,14552,14553,14557,14558,15056,15058,15062,15063,15065,15066,15067,15411,15805,15873,17067,17068,17078,17774,18042,18202,18204,18205,18307,18323,18330,18348,18371,18375,18386,18392,18395,18405,18407,18413,18421,18465,18466,18467,18468,18470,18471,18495,18497,18500,18510,18530,18537,18681,18686,18691,18717,18723,18736,18761,19024,19107,19108,19120,19288,19289,19315,19323,19325,19426,19491,19595,20133,20512,21278,21563,22008,22077,22240,22241,22254,22267,22268,22315,22321,22339,22340,22342,22345,22383,22384,22395,22398,22403,22433,23197,23198,23199,23203,220606,226772,226773,226774,226776,226777,226778,226792,226797,226801,226803,226804,226826,226827,226829,226830,226831,226857,226881,226885,226910,226911,226929,226930,226931,226933,226935,226936,226947,226949,226950,226952,226953,226955,226957,226958,226959,226969,226970,226971,226973,226974,226975,226976,226989,226991,227001,227002,227003,227006,227007,227008,227017,227018,227019,227023,227024,228166,228175,228176,249385,249473,250599,250619,252483,252484,252486,252487,252561,252605,252606,260205,260217,270125,270275,270276,272393,272395,272396,272397,272403,272406,272408,272411,272414,272427,272428,272429,272430,272431,272432,272433,272435,272436,272437,272438,272439,272496,272596,272604,272640,273560,273575,273577,273598,273622,273632,273902,273903,273932,273933,273934,273935,274387,275977,275980,275981,275982,275983,275984,276541,276786,277202,278204,278205,278207,278208,278209,278210,278211,278212,278215,278216,278217,278218,278219,278220,278224,278226,278228,278229,278236,278237,278239,278247,278248,278250,278251,278255,278256,278257,278259,278260,278263,278267,278269,278270,278271,278272,278273,278274,278275,278277,278278,278280,278294,278295,278296,278297,278298,278300,278301,278302,278303,278304,278305,278306,278307,278308,278311,278314,278315,278317,278318,278320,278321,278322,278323,278389,278390,278392,278395,278405,278408,278409,278410,278412,278413,278414,278416,278418,278420,278422,278424,278426,278427,278428,278429,278430,278432,278433,278434,278435,278436,278441,278442,278443,278444,278445,278446,278447,278448,278451,278452,278453,278455,278457,278459,278460,278461,278463,278464,278474,278475,278477,278478,278480,278481,278486,278488,278495,278496,278497,278498,278499,278500,278501,278502,278505,278506,278507,278508,278509,278510,278513,278519,278520,278522,278537,278538,278539,278541,278542,278546,278548,278549,278550,278551,278552,278556,278607,278608,278613,278614,278615,278616,278658,278659,278660,278661,278663,278664,278666,278667,278669,278670,278671,278678,278685,278913,278914,278915,278916,278917,278920,278921,278922,278923,278924,278925,278926,278928,278930,278932,278933,278934,278935,278936,278938,278939,278940,278941,278945,278946,278947,278948,278951,278957,278958,278959,278961,278962,278964,278965,278966,278967,278968,278969,278971,278972,278975,278976,278977,278978,278979,278981,278985,278986,278987,278988,278989,278990,278992,279047,279246,279248,279249,279250,279251,279253,279261,279262,279263,279265,279273,279482,279484,279486,279487,279489,279490,279491,279494,279495,279496,279497,279498,279499,279503,279518,279910,280020,280057,280065,280205,280206,280207,280208,280209,280210,280212,280213,280450,280451,280452,280453,280454,280455,280872,280875,280876,280877,280878,280879,280882,280883,280886,280887,280888,280889,280893,280894,280895,280896,280897,280898,280899,280900,280901,280902,280903,280904,280905,280906,280908,280909,280910,280912,280913,280915,280917,280919,280921,280924,280926,280929,280932,280937,280938,280939,280940,280941,280942,280945,280953,280955,280956,280963,280971,280987,280988,280989,280990,280991,280993,280996,281002,287033]);

create table public.raid_reserve_state(
 code text primary key references public.raid_events(code) on delete cascade,
 phase text not null default 'draft' check(phase in ('draft','open','locked')),
 version integer not null default 0
);
create table public.raid_reserves(
 id bigint generated always as identity primary key,
 code text not null references public.raid_reserve_state(code) on delete cascade,
 item_id integer not null references public.raid_loot_ids(item_id),
 signup_id uuid references public.raid_signups(id) on delete cascade,
 created_at timestamptz not null default now(), ended_at timestamptz
);
create unique index raid_reserve_unique on public.raid_reserves(code,item_id,signup_id) nulls not distinct where ended_at is null;
create index raid_reserve_player on public.raid_reserves(signup_id) where ended_at is null;
alter table public.raid_loot_ids enable row level security;
alter table public.raid_reserve_state enable row level security;
alter table public.raid_reserves enable row level security;
revoke all on public.raid_loot_ids, public.raid_reserve_state, public.raid_reserves from public,anon,authenticated;

-- The signup RPC already holds the event lock. A cancellation must remain possible while locked.
create function public.raid_release_sr() returns trigger language plpgsql security definer set search_path='' as $$
begin
 if new.attendance<>'yes' or old.character_name<>new.character_name or old.spec<>new.spec then
  update public.raid_reserves set ended_at=now() where signup_id=old.id and ended_at is null;
  if found then update public.raid_reserve_state set version=version+1 where code=old.raid_code; end if;
 end if;
 return new;
end $$;
revoke all on function public.raid_release_sr() from public,anon,authenticated;
create trigger raid_release_after_change after update on public.raid_signups for each row execute function public.raid_release_sr();

-- Every mutation takes the same row lock as signups and placement. No direct table writes.
create function public.raid_reservations(p_code text,p_lead boolean default false,p_secret text default null,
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
  'limit',case when e.web_signup then e.sr_limit else 0 end,'eligible',mine is not null,'signupRevision',me.revision);
end $$;
revoke all on function public.raid_reservations(text,boolean,text,text,integer,integer,integer) from public,anon,authenticated;
grant execute on function public.raid_reservations(text,boolean,text,text,integer,integer,integer) to anon,authenticated;
