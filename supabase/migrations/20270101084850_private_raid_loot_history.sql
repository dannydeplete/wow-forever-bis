-- Only the creator may maintain this event's ledger. Corrections append a reversal.
create table public.raid_loot_history(
 code text not null references public.raid_events(code) on delete cascade,
 seq integer not null check(seq>0),
 item_id integer not null references public.raid_loot_ids(item_id),
 recipient text not null,
 boss text not null default '',
 sr_version integer not null,
 recorded_at timestamptz not null default clock_timestamp(),
 reverses integer,
 primary key(code,seq),
 unique(code,reverses),
 foreign key(code,reverses) references public.raid_loot_history(code,seq)
);
alter table public.raid_loot_history enable row level security;
revoke all on public.raid_loot_history from public,anon,authenticated;

create function public.raid_loot_log(p_code text,p_action text default 'read',p_seq integer default null,
 p_version integer default null,p_item integer default null,p_recipient text default null,
 p_boss text default '',p_reverse integer default null)
 returns jsonb language plpgsql security definer set search_path='' as $$
declare ev public.raid_events; pos int; prior public.raid_loot_history;
begin
 select * into ev from public.raid_events where code=p_code and owner_id=auth.uid() for update;
 if not found then raise exception 'not available';end if;
 select coalesce(max(seq),0) into pos from public.raid_loot_history where code=p_code;
 if p_action is null or p_action not in ('read','award','reverse') then raise exception 'invalid action';end if;
 if p_action<>'read' then
  if p_seq is distinct from pos then raise exception 'stale';end if;
  if p_action='award' then
   if not exists(select from public.raid_reserve_state where code=p_code and phase='locked' and version=p_version)
     then raise exception 'not locked';end if;
   if p_recipient is null or char_length(btrim(p_recipient)) not between 2 and 32 or p_recipient ~ '[[:cntrl:]]'
     or p_boss is null or char_length(p_boss)>100 or p_boss ~ '[[:cntrl:]]' then raise exception 'invalid input';end if;
   if not exists(select from public.raid_loot_ids where item_id=p_item)
    or (ev.loot_zone<>'all' and not exists(select from public.raid_loot_zones where zone=ev.loot_zone and item_id=p_item))
    then raise exception 'invalid drop';end if;
   insert into public.raid_loot_history(code,seq,item_id,recipient,boss,sr_version)
    values(p_code,pos+1,p_item,btrim(p_recipient),btrim(p_boss),p_version);
  else
   select * into prior from public.raid_loot_history where code=p_code and seq=p_reverse and reverses is null;
   if not found or exists(select from public.raid_loot_history where code=p_code and reverses=p_reverse)
    then raise exception 'invalid reversal';end if;
   insert into public.raid_loot_history(code,seq,item_id,recipient,boss,sr_version,reverses)
    values(p_code,pos+1,prior.item_id,prior.recipient,prior.boss,prior.sr_version,p_reverse);
  end if;
  pos:=pos+1;
 end if;
 return jsonb_build_object('seq',pos,'entries',coalesce((select jsonb_agg(jsonb_build_object(
  'seq',seq,'itemId',item_id,'recipient',recipient,'boss',boss,'version',sr_version,
  'recordedAt',recorded_at,'reverses',reverses) order by seq) from public.raid_loot_history where code=p_code),'[]'::jsonb));
end $$;
revoke all on function public.raid_loot_log(text,text,int,int,int,text,text,int) from public,anon,authenticated;
grant execute on function public.raid_loot_log(text,text,int,int,int,text,text,int) to authenticated;
