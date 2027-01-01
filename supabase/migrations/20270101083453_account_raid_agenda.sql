-- Account agenda: never link guest signups by name or expose other players.
create function public.raid_agenda() returns jsonb language sql stable security definer set search_path='' as $$
 select coalesce(jsonb_agg(to_jsonb(r) order by r.starts_at,r.code),'[]'::jsonb) from (
  select e.code,e.title,e.starts_at,e.capacity,e.loot_zone,e.published,e.owner_id=auth.uid() as leader,
   s.character_name,s.spec,s.attendance,s.placement,s.seat,e.sr_limit,coalesce(rs.phase,'draft') as phase,
   (select coalesce(sum(rr.quantity),0) from public.raid_reserves rr where rr.signup_id=s.id and rr.ended_at is null) as used
  from public.raid_events e
  left join public.raid_signups s on s.raid_code=e.code and s.user_id=auth.uid()
  left join public.raid_reserve_state rs on rs.code=e.code
  where auth.uid() is not null and e.starts_at>=now()-interval '6 hours'
   and (e.owner_id=auth.uid() or (e.published and s.attendance in ('yes','maybe')))
  order by e.starts_at,e.code limit 50
 ) r
$$;
revoke all on function public.raid_agenda() from public,anon,authenticated;
grant execute on function public.raid_agenda() to authenticated;
