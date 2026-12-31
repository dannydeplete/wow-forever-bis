-- Website signups are opt-in. Existing Discord-only events keep their workflow.
alter table public.raid_events add column web_signup boolean not null default false;
grant insert(web_signup) on public.raid_events to authenticated;
create or replace function public.raid_by_code(p_code text) returns jsonb language sql stable security definer set search_path='' as $$
 select jsonb_build_object('code',code,'title',title,'starts_at',starts_at,'capacity',capacity,
 'sr_limit',sr_limit,'rules',rules,'discord_message',discord_message,'web_signup',web_signup)
 from public.raid_events where published and code=p_code and p_code ~ '^[A-F0-9]{12}$'
$$;

create table public.raid_signups(
 id uuid primary key default gen_random_uuid(),
 raid_code text not null references public.raid_events(code) on delete cascade,
 user_id uuid references auth.users(id) on delete cascade,
 guest_hash bytea,
 character_name text not null check (char_length(character_name) between 2 and 32 and character_name ~ '^[[:alpha:]][[:alpha:] ''’-]*$'),
 spec text not null check(spec in ('balance-druid','feral-bear-druid','feral-cat-druid','restoration-druid','beast-mastery-hunter','marksmanship-hunter','melee-hunter','survival-melee-weave-hunter','survival-hunter','arcane-fire-mage','arcane-mage','fire-mage','frost-mage','frostfire-mage','holy-paladin','protection-paladin','retribution-paladin','shockadin-paladin','discipline-priest','holy-priest','shadow-priest','assassination-rogue','combat-daggers-rogue','combat-rogue','subtlety-rogue','elemental-shaman','enhancement-shaman','restoration-shaman','affliction-warlock','demonology-fire-warlock','demonology-shadow-warlock','demonology-warlock','destruction-warlock','arms-warrior','fury-warrior','protection-warrior')),
 attendance text not null check(attendance in ('yes','maybe','no')),
 placement text not null default 'open' check(placement in ('open','bench','confirmed')),
 revision int not null default 1,
 check ((user_id is null) <> (guest_hash is null)),
 check(attendance='yes' or placement='open'),
 unique(raid_code,user_id), unique(raid_code,guest_hash)
);
create unique index raid_active_character on public.raid_signups(raid_code,lower(character_name)) where attendance<>'no';
create table public.raid_signup_history(
 signup_id uuid references public.raid_signups(id) on delete cascade,
 revision int not null, changed_at timestamptz not null default now(), previous jsonb not null,
 primary key(signup_id,revision)
);
alter table public.raid_signups enable row level security;
alter table public.raid_signup_history enable row level security;
revoke all on public.raid_signups,public.raid_signup_history from public,anon,authenticated;

create function public.raid_backup_signup() returns trigger language plpgsql set search_path='' as $$
begin
 insert into public.raid_signup_history(signup_id,revision,previous)
 values(old.id,old.revision,to_jsonb(old)-'user_id'-'guest_hash');
 new.revision:=old.revision+1;
 return new;
end $$;
revoke all on function public.raid_backup_signup() from public,anon,authenticated;
create trigger signup_revision before update on public.raid_signups for each row execute function public.raid_backup_signup();

-- No revision means read own signup. Revision 0 creates, positive revisions amend.
create function public.raid_my_signup(p_code text,p_secret text default null,p_revision int default null,
 p_name text default null,p_spec text default null,p_attendance text default null)
 returns jsonb language plpgsql security definer set search_path='' as $$
declare
 u uuid:=auth.uid(); h bytea; s public.raid_signups;
begin
 if p_secret is not null then
  if p_secret !~ '^[a-f0-9]{64}$' then raise exception 'invalid guest key'; end if;
  h:=sha256(convert_to(p_secret,'UTF8')); u:=null;
 elsif u is null then raise exception 'identity required'; end if;
 perform 1 from public.raid_events where code=p_code and published and web_signup for update;
 if not found then raise exception 'registration closed'; end if;
 select * into s from public.raid_signups where raid_code=p_code and (user_id=u or guest_hash=h);
 if p_revision is not null then
  if coalesce(s.revision,0)<>p_revision then raise exception 'signup changed'; end if;
  if s.id is null then
   if p_attendance='no' or (select count(*) from public.raid_signups where raid_code=p_code)>=160 then
    raise exception 'signup unavailable'; end if;
   insert into public.raid_signups(raid_code,user_id,guest_hash,character_name,spec,attendance)
    values(p_code,u,h,btrim(p_name),p_spec,p_attendance) returning * into s;
  else
   update public.raid_signups set character_name=btrim(p_name),spec=p_spec,attendance=p_attendance,
    placement=case when p_attendance='yes' and spec=p_spec and character_name=btrim(p_name) then placement else 'open' end
    where id=s.id returning * into s;
  end if;
 end if;
 if s.id is null then return null; end if;
 return to_jsonb(s)-'user_id'-'guest_hash'-'id';
end $$;

-- Leader reads roster or changes one placement while holding the same event lock.
create function public.raid_roster(p_code text,p_signup uuid default null,p_revision int default null,p_place text default null)
 returns jsonb language plpgsql security definer set search_path='' as $$
declare n int;
begin
 select capacity into n from public.raid_events where code=p_code and owner_id=auth.uid() and web_signup for update;
 if not found then raise exception 'not available'; end if;
 if p_signup is not null then
  if p_place='confirmed' and (select count(*) from public.raid_signups where raid_code=p_code and placement='confirmed' and id<>p_signup)>=n
   then raise exception 'raid full'; end if;
  update public.raid_signups set placement=p_place where raid_code=p_code and id=p_signup and revision=p_revision and attendance='yes';
  if not found then raise exception 'signup changed'; end if;
 end if;
 return coalesce((select jsonb_agg(to_jsonb(s)-'user_id'-'guest_hash' order by lower(s.character_name)) from public.raid_signups s where raid_code=p_code),'[]'::jsonb);
end $$;
revoke all on function public.raid_my_signup(text,text,int,text,text,text),public.raid_roster(text,uuid,int,text) from public,anon,authenticated;
grant execute on function public.raid_my_signup(text,text,int,text,text,text) to authenticated,anon;
grant execute on function public.raid_roster(text,uuid,int,text) to authenticated;
