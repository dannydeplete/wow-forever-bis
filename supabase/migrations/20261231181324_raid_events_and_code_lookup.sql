-- Owner-only event records. No Discord names, sign-ups or secrets in this table.
create table public.raid_events (
  code text primary key default upper(substr(replace(gen_random_uuid()::text,'-',''),1,12)),
  owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  title text not null check (char_length(btrim(title)) between 1 and 80 and title !~ '[[:cntrl:]]'),
  starts_at timestamptz not null check (isfinite(starts_at)),
  capacity smallint not null check (capacity between 1 and 40),
  sr_limit smallint not null default 0 check (sr_limit between 0 and 10),
  rules text not null default '' check (char_length(rules)<=500),
  discord_message text not null default '' check (discord_message='' or discord_message ~ '^https://discord[.]com/channels/[0-9]{15,20}/[0-9]{15,20}/[0-9]{15,20}$'),
  published boolean not null default false,
  revision integer not null default 1
);
create index raid_events_owner_time on public.raid_events(owner_id,starts_at desc);
alter table public.raid_events enable row level security;
revoke all on public.raid_events from public, anon, authenticated;
grant select,insert(title, starts_at, capacity, sr_limit, rules, discord_message),update(published) on public.raid_events to authenticated;
create policy raid_read on public.raid_events for select to authenticated using (owner_id=(select auth.uid()));
create policy raid_create on public.raid_events for insert to authenticated with check (owner_id=(select auth.uid()));
create policy raid_publish on public.raid_events for update to authenticated using (owner_id=(select auth.uid())) with check (owner_id=(select auth.uid()));

create function public.raid_revision() returns trigger language plpgsql set search_path='' as $$
begin
  new.revision := old.revision + 1;
  return new;
end $$;
revoke all on function public.raid_revision() from public,anon,authenticated;
create trigger raid_version before update on public.raid_events for each row execute function public.raid_revision();

-- Explicit projection for code holders, no listing or private owner fields.
create function public.raid_by_code(p_code text) returns jsonb language sql stable security definer set search_path='' as $$
  select jsonb_build_object('code',code,'title',title,'starts_at',starts_at,'capacity',capacity,
    'sr_limit',sr_limit,'rules',rules,'discord_message',discord_message)
  from public.raid_events where published and code=p_code and p_code ~ '^[A-F0-9]{12}$'
$$;
revoke all on function public.raid_by_code(text) from public,anon,authenticated;
grant execute on function public.raid_by_code(text) to anon,authenticated;
