-- Existing reservations count once. Quantity changes archive the old row.
alter table public.raid_events add column sr_per_item integer not null default 1
 check(sr_per_item between 1 and greatest(1,sr_limit));
grant insert(sr_per_item) on public.raid_events to authenticated;
alter table public.raid_reserves add column quantity integer not null default 1
 check(quantity between 1 and 10 and (signup_id is not null or quantity=1));

create or replace function public.raid_by_code(p_code text) returns jsonb language sql stable security definer set search_path='' as $$
 select jsonb_build_object('code',code,'title',title,'starts_at',starts_at,'capacity',capacity,'loot_zone',loot_zone,
 'perItem',sr_per_item,'blind',blind_sr,'sr_limit',sr_limit,'rules',rules,'discord_message',discord_message,'web_signup',web_signup)
 from public.raid_events where published and code=p_code and p_code ~ '^[A-F0-9]{12}$'
$$;

create or replace function public.raid_reservations(p_code text,p_lead boolean default false,p_secret text default null,
 p_action text default 'read',p_item integer default null,p_version integer default null,p_signup_revision integer default null)
 returns jsonb language plpgsql security definer set search_path='' as $$
declare
 e public.raid_events; me public.raid_signups; state public.raid_reserve_state;
 qty integer; mine uuid; groups_json jsonb;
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
  elsif p_action in ('add','remove','increase') then
   if state.phase='locked' then raise exception 'locked'; end if;
   if not p_lead and (mine is null or state.phase<>'open' or p_signup_revision is distinct from me.revision)
    then raise exception 'signup required'; end if;
   if p_action='increase' and p_lead then raise exception 'action denied';end if;
   if p_action='remove' then
    update public.raid_reserves set ended_at=now() where code=p_code and item_id=p_item
     and signup_id is not distinct from mine and ended_at is null returning quantity into qty;
    if not found then raise exception 'not reserved'; end if;
    if qty>1 then
     insert into public.raid_reserves(code,item_id,signup_id,quantity) values(p_code,p_item,mine,qty-1);
    end if;
   else
    if not exists(select from public.raid_loot_ids where item_id=p_item) then raise exception 'unknown item'; end if;
    if e.loot_zone<>'all' and not exists(select from public.raid_loot_zones where zone=e.loot_zone and item_id=p_item)
     then raise exception 'wrong zone'; end if;
    if exists(select from public.raid_reserves where code=p_code and item_id=p_item and ended_at is null
       and (p_lead or signup_id is null or (signup_id=mine and p_action='add'))) then raise exception 'conflict'; end if;
    if not p_lead and (select coalesce(sum(quantity),0) from public.raid_reserves where signup_id=mine and ended_at is null)>=e.sr_limit
       then raise exception 'limit'; end if;
    qty:=0;
    if p_action='increase' then
     update public.raid_reserves set ended_at=now() where code=p_code and item_id=p_item
      and signup_id=mine and ended_at is null returning quantity into qty;
     if not found or qty>=e.sr_per_item then raise exception 'item limit';end if;
    end if;
    insert into public.raid_reserves(code,item_id,signup_id,quantity) values(p_code,p_item,mine,qty+1);
   end if;
  else raise exception 'action denied'; end if;
  update public.raid_reserve_state set phase=state.phase,version=version+1 where code=p_code returning * into state;
 end if;
 select coalesce(jsonb_agg(jsonb_build_object('item',a.item_id,'hr',a.hr,'count',case when not p_lead and e.blind_sr and not a.hr then null else a.n end,'mine',a.own,'ownCount',a.own_count,'players',case when p_lead or not e.blind_sr then a.players end,'names',a.names) order by a.item_id),'[]'::jsonb)
 into groups_json from (
  select r.item_id,bool_or(r.signup_id is null) hr,count(r.signup_id) n,count(distinct r.signup_id) players,count(*) filter(where r.signup_id=mine) own_count,
   coalesce(bool_or(r.signup_id=mine),false) own,
   case when p_lead then jsonb_agg(s.character_name order by s.character_name) filter(where s.id is not null) end names
  from public.raid_reserves r cross join lateral generate_series(1,r.quantity) copies left join public.raid_signups s on s.id=r.signup_id
  where r.code=p_code and r.ended_at is null
   and (p_lead or not e.blind_sr or r.signup_id is null or r.signup_id=mine)
  group by r.item_id
 ) a;
 return jsonb_build_object('phase',state.phase,'version',state.version,'items',groups_json,
  'perItem',e.sr_per_item,'blind',e.blind_sr,'zone',e.loot_zone,'allowed',case when e.loot_zone<>'all' then (select jsonb_agg(item_id order by item_id) from public.raid_loot_zones where zone=e.loot_zone) end,
  'signupSpec',me.spec,
  'limit',case when e.web_signup then e.sr_limit else 0 end,'eligible',mine is not null,'signupRevision',me.revision);
end $$;
revoke all on function public.raid_reservations(text,boolean,text,text,integer,integer,integer) from public,anon,authenticated;
grant execute on function public.raid_reservations(text,boolean,text,text,integer,integer,integer) to anon,authenticated;
