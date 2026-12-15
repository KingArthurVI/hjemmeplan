-- Applied as migration "hjemmeplan_shared_household" on the training app's Supabase project.
create table public.hp_households(id uuid primary key default gen_random_uuid(), code text not null unique, created_at timestamptz not null default now());
create table public.hp_members(user_id uuid primary key references auth.users(id) on delete cascade, household uuid not null references public.hp_households(id) on delete cascade, joined_at timestamptz not null default now());
create index on public.hp_members(household);
create table public.hp_docs(
  household uuid not null references public.hp_households(id) on delete cascade,
  col text not null check (col in ('plan','checks','chores','extras','spend','settings')),
  id text not null check (length(id) between 1 and 100),
  data jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now(),
  primary key(household,col,id));
alter table public.hp_docs replica identity full;
alter table public.hp_households enable row level security;
alter table public.hp_members enable row level security;
alter table public.hp_docs enable row level security;
create or replace function public.hp_my_household() returns uuid language sql stable security definer set search_path = public as
$$ select household from public.hp_members where user_id = auth.uid() $$;
create policy hp_households_read on public.hp_households for select to authenticated using (id = (select public.hp_my_household()));
create policy hp_members_read on public.hp_members for select to authenticated using (household = (select public.hp_my_household()));
create policy hp_docs_all on public.hp_docs for all to authenticated using (household = (select public.hp_my_household())) with check (household = (select public.hp_my_household()));
-- hp_create(), hp_deep_merge(a,b) and hp_patch(col,id,patch): see the migration in the Supabase dashboard.
-- hp_join(code): see hp_join_maks_to.sql (at most two members per household).
alter publication supabase_realtime add table public.hp_docs;
