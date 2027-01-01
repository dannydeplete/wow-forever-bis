-- Owner/admin inspection only. No account, raid or reservation data.
create function public.raid_catalog_snapshot() returns jsonb
 language plpgsql stable security definer set search_path='' as $$
begin
 if not exists(select 1 from public.admin_roles where user_id=auth.uid() and role in ('owner','admin')) then
  raise exception 'not available' using errcode='42501';
 end if;
 return jsonb_build_object(
  'all',(select jsonb_agg(item_id order by item_id) from public.raid_loot_ids),
  'zones',(select jsonb_object_agg(zone,ids) from (
   select zone,jsonb_agg(item_id order by item_id) as ids from public.raid_loot_zones group by zone
  ) grouped)
 );
end $$;
revoke all on function public.raid_catalog_snapshot() from public,anon,authenticated;
grant execute on function public.raid_catalog_snapshot() to authenticated;
