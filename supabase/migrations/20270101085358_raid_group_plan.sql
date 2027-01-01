create function public.raid_apply_groups(p_code text,p_layout jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare n int; k int;
begin
 select capacity into n from public.raid_events where code=p_code and owner_id=auth.uid() and web_signup for update;
 if not found then raise exception 'not available';end if;
 k:=jsonb_array_length(p_layout);
 if k is null or k>n or k=0 then raise exception 'invalid layout';end if;
 perform 1 from public.raid_signups where raid_code=p_code for update;
 if k<>least(n,(select count(*) from public.raid_signups where raid_code=p_code and attendance='yes' and placement in ('confirmed','open')))
 or (with plan as (select * from jsonb_to_recordset(p_layout) as x(id uuid,revision int,seat int))
 select count(distinct p.id)<>k or count(distinct p.seat)<>k from plan p join public.raid_signups s on s.id=p.id and s.revision=p.revision
 where s.raid_code=p_code and s.attendance='yes' and s.placement in ('confirmed','open')
 and p.seat between 1 and n and (not s.seat_locked or s.seat=p.seat))
 or exists(select from public.raid_signups s where s.raid_code=p_code and s.placement='confirmed' and s.attendance='yes'
 and not exists(select from jsonb_to_recordset(p_layout) as x(id uuid) where x.id=s.id))
 then raise exception 'layout changed';end if;
 update public.raid_signups s set seat=p.seat,placement='confirmed'
 from jsonb_to_recordset(p_layout) as p(id uuid,seat int)
 where s.raid_code=p_code and s.id=p.id and s.seat is distinct from p.seat;
 return public.raid_roster(p_code);
end $$;
revoke all on function public.raid_apply_groups(text,jsonb) from public,anon;
grant execute on function public.raid_apply_groups(text,jsonb) to authenticated;
