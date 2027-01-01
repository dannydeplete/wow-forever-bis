-- Seat 1..40 maps to a five-person group. NULL also supports older unseated confirmations.
alter table public.raid_signups add column seat smallint,
 add constraint raid_seat_confirmed check (seat is null or (seat between 1 and 40 and placement='confirmed' and attendance='yes')),
 add constraint raid_unique_seat unique (raid_code,seat) deferrable initially immediate;

create function public.raid_clear_seat() returns trigger language plpgsql set search_path='' as $$
begin
 if new.placement<>'confirmed' or new.attendance<>'yes' then new.seat:=null; end if;
 return new;
end $$;
revoke all on function public.raid_clear_seat() from public,anon,authenticated;
create trigger clear_unassigned_seat before update on public.raid_signups for each row execute function public.raid_clear_seat();

-- Lock the same event as signup, roster and reserve changes. Swap both participants in one statement.
create function public.raid_move_seat(p_code text,p_player uuid,p_revision integer,p_place text,
 p_seat integer default null,p_other uuid default null,p_other_revision integer default null)
 returns jsonb language plpgsql security definer set search_path='' as $$
declare n int; src public.raid_signups; dst public.raid_signups;
begin
 select capacity into n from public.raid_events where code=p_code and owner_id=auth.uid() and web_signup for update;
 if not found then raise exception 'not available'; end if;
 if p_place is null or p_place not in ('open','bench','confirmed') or (p_place='confirmed')<>(p_seat is not null)
    or p_seat not between 1 and n then raise exception 'invalid seat'; end if;
 select * into src from public.raid_signups where raid_code=p_code and id=p_player and revision=p_revision and attendance='yes';
 if not found then raise exception 'signup changed';end if;
 select * into dst from public.raid_signups where raid_code=p_code and seat=p_seat;
 if dst.id is distinct from p_other or dst.revision is distinct from p_other_revision or dst.id=src.id
    then raise exception 'seat changed'; end if;
 if p_place='confirmed' and src.placement<>'confirmed' and dst.id is null
    and (select count(*) from public.raid_signups where raid_code=p_code and placement='confirmed')>=n
    then raise exception 'raid full'; end if;
 update public.raid_signups set
  seat=case when id=src.id then p_seat else src.seat end,
  placement=case when id=src.id then p_place else src.placement end
 where raid_code=p_code and id in (src.id,dst.id);
 return public.raid_roster(p_code);
end $$;
revoke all on function public.raid_move_seat(text,uuid,integer,text,integer,uuid,integer) from public,anon,authenticated;
grant execute on function public.raid_move_seat(text,uuid,integer,text,integer,uuid,integer) to authenticated;
