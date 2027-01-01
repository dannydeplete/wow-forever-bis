-- Append-only approvals store no character names. Only the exact approved roster is readable.
create table public.raid_lineup_log (
 raid_code text not null references public.raid_events(code) on delete cascade,
 version integer not null,
 event_revision integer not null,
 mode text not null check(mode in ('hidden','specs','names')),
 lineup jsonb not null,
 changed_at timestamptz not null default now(),
 primary key (raid_code,version)
);
alter table public.raid_lineup_log enable row level security;
revoke all on public.raid_lineup_log from public,anon,authenticated;

create function public.raid_lineup(p_code text,p_action text default 'read',p_version integer default null,
 p_event integer default null,p_lineup jsonb default null)
 returns jsonb language plpgsql security definer set search_path='' as $$
declare
 ev public.raid_events; last_entry public.raid_lineup_log;
 stamp jsonb; shown jsonb; named jsonb; mode_now text; ver integer;
begin
 if p_action='read' then
  select * into ev from public.raid_events where code=p_code and published and web_signup;
  if not found then return null; end if;
 else
  select * into ev from public.raid_events where code=p_code and owner_id=auth.uid() and web_signup for update;
  if not found or p_action is null or p_action not in ('preview','hidden','specs','names') then raise exception 'not available';end if;
 end if;
 select * into last_entry from public.raid_lineup_log where raid_code=p_code order by version desc limit 1;
 ver:=coalesce(last_entry.version,0);
 if p_action='read' and (ver=0 or last_entry.mode='hidden' or last_entry.event_revision<>ev.revision) then return null;end if;
 select coalesce(jsonb_agg(jsonb_build_array(seat,id,revision) order by seat),'[]'),
  coalesce(jsonb_agg(jsonb_build_object('seat',seat,'spec',spec) order by seat),'[]'),
  coalesce(jsonb_agg(jsonb_build_object('seat',seat,'spec',spec,'name',character_name) order by seat),'[]')
 into stamp,shown,named from public.raid_signups
 where raid_code=p_code and attendance='yes' and placement='confirmed' and seat between 1 and ev.capacity;
 mode_now:=case when ev.published and last_entry.event_revision=ev.revision and last_entry.lineup=stamp then last_entry.mode else 'hidden' end;
 if p_action='read' then
  if mode_now='hidden' then return null;end if;
  return jsonb_build_object('mode',mode_now,'capacity',ev.capacity,'rows',case when mode_now='names' then named else shown end,'changed',last_entry.changed_at);
 end if;
 if p_action<>'preview' then
  if ver is distinct from p_version or ev.revision is distinct from p_event or
     (p_action<>'hidden' and (not ev.published or stamp='[]' or stamp is distinct from p_lineup)) then raise exception 'stale';end if;
  ver:=ver+1;mode_now:=p_action;
  insert into public.raid_lineup_log(raid_code,version,event_revision,mode,lineup)
   values(p_code,ver,ev.revision,p_action,stamp);
 end if;
 return jsonb_build_object('mode',mode_now,'capacity',ev.capacity,'rows',named,'published',ev.published,
  'version',ver,'event',ev.revision,'lineup',stamp);
end $$;
revoke all on function public.raid_lineup(text,text,integer,integer,jsonb) from public,anon,authenticated;
grant execute on function public.raid_lineup(text,text,integer,integer,jsonb) to authenticated,anon;

-- Prevent a temporarily changed composition becoming visible again when the extra member leaves.
create function public.raid_hide_changed_lineup() returns trigger
 language plpgsql security definer set search_path='' as $$
begin
 if new.seat is not null or (tg_op='UPDATE' and old.seat is not null) then
  insert into public.raid_lineup_log(raid_code,version,event_revision,mode,lineup)
  select raid_code,version+1,event_revision,'hidden','[]' from public.raid_lineup_log
   where raid_code=new.raid_code and mode<>'hidden' and version=(
    select max(version) from public.raid_lineup_log where raid_code=new.raid_code);
 end if;
 return null;
end $$;
revoke all on function public.raid_hide_changed_lineup() from public,anon,authenticated;
create trigger hide_changed_lineup after insert or update on public.raid_signups
 for each row execute function public.raid_hide_changed_lineup();
