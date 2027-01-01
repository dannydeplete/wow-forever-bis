-- Pins protect both sides of swaps. Participants can always withdraw or change character.
alter table public.raid_signups add column seat_locked boolean not null default false,
 add constraint raid_pin_requires_seat check (not seat_locked or seat is not null);
create function public.raid_guard_pin() returns trigger language plpgsql set search_path='' as $$
begin
 if new.attendance<>'yes' or new.spec<>old.spec or new.character_name<>old.character_name then
  new.seat_locked:=false;
 elsif old.seat_locked and (new.seat is distinct from old.seat or new.placement<>old.placement) then
  raise exception 'seat locked';
 end if;
 return new;
end $$;
revoke all on function public.raid_guard_pin() from public,anon,authenticated;
create trigger guard_fixed_seat before update on public.raid_signups for each row execute function public.raid_guard_pin();

create function public.raid_pin_seat(p_code text,p_player uuid,p_revision integer,p_locked boolean)
 returns jsonb language plpgsql security definer set search_path='' as $$
begin
 perform 1 from public.raid_events where code=p_code and owner_id=auth.uid() and web_signup for update;
 if not found then raise exception 'not available'; end if;
 update public.raid_signups set seat_locked=p_locked
 where raid_code=p_code and id=p_player and revision=p_revision and seat is not null and seat_locked<>p_locked;
 if not found then raise exception 'signup changed';end if;
 return public.raid_roster(p_code);
end $$;
revoke all on function public.raid_pin_seat(text,uuid,integer,boolean) from public,anon,authenticated;
grant execute on function public.raid_pin_seat(text,uuid,integer,boolean) to authenticated;
