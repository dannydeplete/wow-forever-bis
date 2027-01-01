create table public.site_feedback (
 id uuid primary key default gen_random_uuid(),
 author_id uuid references auth.users(id) on delete set null,
 category text not null check (category in ('bug','idea','data','other')),
 area text not null check (area in ('general','itemView','specView','catalogView','matrixView','gearView','myBisView','raidView','dashboardView','characterView','adminView')),
 message text not null check (char_length(message) between 5 and 2000),
 state text not null default 'open' check (state in ('open','review','done')),
 created_at timestamptz not null default now(),
 revision int not null default 1
);
alter table public.site_feedback enable row level security;
revoke all on table public.site_feedback from public, anon, authenticated;
create index site_feedback_created on public.site_feedback(created_at desc,id);
create index site_feedback_author on public.site_feedback(author_id,created_at desc);

create function public.submit_feedback(p_category text,p_area text,p_message text)
returns boolean language plpgsql security definer set search_path='' as $$
declare u uuid:=auth.uid(); body text:=btrim(p_message,E' \r\n\t');
begin
 if u is null or not exists(select from auth.users where id=u) then raise exception 'not available';end if;
 if body is null or char_length(body) not between 5 and 2000 then raise exception 'invalid message';end if;
 perform pg_advisory_xact_lock(hashtextextended('site_feedback/'||u::text,0));
 if (select count(*) from public.site_feedback where author_id=u and created_at>now()-interval '10 minutes')>=5 then raise exception 'rate limited';end if;
 if exists(select from public.site_feedback where author_id=u and message=body and category=p_category and area=p_area and created_at>now()-interval '2 minutes') then return true;end if;
 insert into public.site_feedback(author_id,category,area,message) values(u,p_category,p_area,body);
 return true;
end $$;

create function public.manage_feedback(p_filter text default 'open',p_page integer default 0,p_id uuid default null,p_revision integer default null,p_state text default null)
returns jsonb language plpgsql security definer set search_path='' as $$
begin
 if not exists(select from public.admin_roles r join auth.users u on u.id=r.user_id where r.user_id=auth.uid() and r.role in ('owner','admin')) then raise exception 'not available';end if;
 if p_page is null or p_page not between 0 and 100000 or p_filter is null or p_filter not in ('all','open','review','done') then raise exception 'invalid filter';end if;
 if p_id is not null then
  update public.site_feedback set state=p_state,revision=revision+1 where id=p_id and revision=p_revision;
  if not found then raise exception 'stale';end if;
 end if;
 return coalesce((select jsonb_agg(x order by x.created_at desc,x.id) from
  (select id,category,area,message,state,created_at,revision from public.site_feedback
   where p_filter='all' or state=p_filter order by created_at desc,id limit 21 offset (20*p_page)) x),'[]'::jsonb);
end $$;
revoke all on function public.submit_feedback(text,text,text),public.manage_feedback(text,integer,uuid,integer,text) from public,anon;
grant execute on function public.submit_feedback(text,text,text),public.manage_feedback(text,integer,uuid,integer,text) to authenticated;
