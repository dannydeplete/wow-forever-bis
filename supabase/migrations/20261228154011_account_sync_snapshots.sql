create table public.account_sync_snapshots (
 user_id uuid primary key references auth.users(id) on delete cascade,
 revision uuid not null default gen_random_uuid(),
 payload jsonb not null,
 updated_at timestamptz not null default now(),
 constraint account_sync_format check (jsonb_typeof(payload)='object' and payload->>'version'='1' and jsonb_typeof(payload->'storage')='object' and jsonb_typeof(payload->'characters')='array' and jsonb_array_length(payload->'characters')<=20 and pg_column_size(payload)<=4194304)
);
alter table public.account_sync_snapshots enable row level security;
revoke all on table public.account_sync_snapshots from public, anon, authenticated;
grant select,insert,update on table public.account_sync_snapshots to authenticated;
create policy account_sync_read on public.account_sync_snapshots for select to authenticated using ((select auth.uid())=user_id and not coalesce((select (auth.jwt()->>'is_anonymous')::boolean),false));
create policy account_sync_insert on public.account_sync_snapshots for insert to authenticated with check ((select auth.uid())=user_id and not coalesce((select (auth.jwt()->>'is_anonymous')::boolean),false));
create policy account_sync_update on public.account_sync_snapshots for update to authenticated using ((select auth.uid())=user_id and not coalesce((select (auth.jwt()->>'is_anonymous')::boolean),false)) with check ((select auth.uid())=user_id and not coalesce((select (auth.jwt()->>'is_anonymous')::boolean),false));
