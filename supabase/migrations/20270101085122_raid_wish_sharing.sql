-- Separate opt-in projection. Full profiles, names of lists, equipment and account IDs stay private.
create table public.raid_wish_shares(
 signup_id uuid primary key references public.raid_signups(id) on delete cascade,
 version integer not null,
 wishes jsonb not null default '{}'::jsonb,
 shared_at timestamptz not null default now()
);
alter table public.raid_wish_shares enable row level security;
revoke all on public.raid_wish_shares from public,anon,authenticated;
create function public.raid_expire_wishes() returns trigger language plpgsql security definer set search_path='' as $$
begin
 if tg_table_name='raid_events' then
  if old.published and not new.published then
   update public.raid_wish_shares set version=version+1,wishes='{}' where signup_id in
    (select id from public.raid_signups where raid_code=new.code) and wishes<>'{}';
  end if;
 elsif new.attendance<>'yes' or new.character_name<>old.character_name or new.spec<>old.spec then
  update public.raid_wish_shares set version=version+1,wishes='{}' where signup_id=new.id and wishes<>'{}';
 end if;
 return null;
end $$;
revoke all on function public.raid_expire_wishes() from public,anon,authenticated;
create trigger expire_signup_wishes after update of attendance,character_name,spec on public.raid_signups for each row execute function public.raid_expire_wishes();
create trigger expire_event_wishes after update of published on public.raid_events for each row execute function public.raid_expire_wishes();

create function public.raid_wish_share(p_code text,p_action text default 'read',p_version int default null,p_signup int default null,
 p_items jsonb default null,p_item int default null)
 returns jsonb language plpgsql security definer set search_path='' as $$
declare ev public.raid_events; me public.raid_signups; v int; vals jsonb;
begin
 select * into ev from public.raid_events where code=p_code and published and web_signup for update;
 if not found or auth.uid() is null then raise exception 'not available';end if;
 if p_action='compare' and ev.owner_id=auth.uid() and p_item is not null then
  return coalesce((select jsonb_agg(jsonb_build_object('name',s.character_name,'spec',s.spec,'seat',s.seat,'placement',s.placement,
   'rank',w.wishes->(p_item::text),'at',w.shared_at) order by (w.wishes->>(p_item::text))::int,s.character_name)
   from public.raid_signups s join public.raid_wish_shares w on w.signup_id=s.id
   where s.raid_code=p_code and s.attendance='yes' and w.wishes ? p_item::text),'[]'::jsonb);
 end if;
 select * into me from public.raid_signups where raid_code=p_code and user_id=auth.uid() and attendance='yes';
 if not found or p_action is null or p_action not in ('read','share','withdraw') then raise exception 'not available';end if;
 select version,wishes into v,vals from public.raid_wish_shares where signup_id=me.id;
 v:=coalesce(v,0);vals:=coalesce(vals,'{}');
 if p_action<>'read' then
  if p_version is distinct from v or (p_action='share' and p_signup is distinct from me.revision) then raise exception 'stale';end if;
  vals:='{}';
  if p_action='share' then
   if jsonb_typeof(p_items) is distinct from 'object' or pg_column_size(p_items)>4096 or p_items='{}' then raise exception 'invalid wishes';end if;
   if (select count(*) from jsonb_each(p_items))>20 or exists(
    select from jsonb_each(p_items) x where x.value not in ('1'::jsonb,'2'::jsonb,'3'::jsonb)
     or not exists(select from public.raid_loot_ids i where i.item_id::text=x.key and
       (ev.loot_zone='all' or exists(select from public.raid_loot_zones z where z.zone=ev.loot_zone and z.item_id=i.item_id))))
    then raise exception 'invalid wishes';end if;
   vals:=p_items;
  end if;
  v:=v+1;
  insert into public.raid_wish_shares(signup_id,version,wishes) values(me.id,v,vals)
   on conflict(signup_id) do update set version=excluded.version,wishes=excluded.wishes,shared_at=now();
 end if;
 return jsonb_build_object('version',v,'items',vals,'signup',me.revision,'zone',ev.loot_zone,'allowed',
  case when ev.loot_zone<>'all' then (select jsonb_agg(item_id order by item_id) from public.raid_loot_zones where zone=ev.loot_zone) end);
end $$;
revoke all on function public.raid_wish_share(text,text,int,int,jsonb,int) from public,anon,authenticated;
grant execute on function public.raid_wish_share(text,text,int,int,jsonb,int) to authenticated;
