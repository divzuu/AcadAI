-- =============================================================================
-- AcadAI: Supabase schema, relationships and Row Level Security
-- Run once in the Supabase SQL editor (safe to re-run: it is idempotent).
-- Every table is owned by a student (user_id -> auth.users) and every policy
-- restricts access to rows where user_id = auth.uid().
-- =============================================================================

-- ---------------------------------------------------------------- helpers ---
create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

-- ---------------------------------------------------------------- profiles --
-- One row per student. Default timezone is Asia/Manila (assumed for the PH
-- audience; students can change it in the app).
create table if not exists public.profiles (
  id                uuid primary key references auth.users (id) on delete cascade,
  full_name         text not null default '',
  program           text,
  year_level        smallint check (year_level between 1 and 10),
  timezone          text not null default 'Asia/Manila',
  study_start       time not null default '16:00',
  study_end         time not null default '22:00',
  daily_study_hours numeric(3,1) not null default 3 check (daily_study_hours between 0.5 and 16),
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now(),
  constraint profiles_study_window check (study_end > study_start)
);

drop trigger if exists profiles_updated_at on public.profiles;
create trigger profiles_updated_at before update on public.profiles
  for each row execute function public.set_updated_at();

-- Create a profile automatically whenever a student signs up.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (id, full_name)
  values (new.id, coalesce(new.raw_user_meta_data ->> 'full_name', ''))
  on conflict (id) do nothing;
  return new;
end;
$$;
revoke execute on function public.handle_new_user() from public, anon, authenticated;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users
  for each row execute function public.handle_new_user();

-- ---------------------------------------------------------- class_schedules -
-- Recurring weekly class meetings. day_of_week: 0 = Monday ... 6 = Sunday.
create table if not exists public.class_schedules (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null default auth.uid() references auth.users (id) on delete cascade,
  title       text not null check (char_length(title) between 1 and 120),
  course_code text check (char_length(course_code) <= 30),
  day_of_week smallint not null check (day_of_week between 0 and 6),
  start_time  time not null,
  end_time    time not null,
  location    text check (char_length(location) <= 120),
  semester    text not null default '1st' check (semester in ('1st', '2nd', 'mid_year')),
  year_level  smallint not null default 1 check (year_level between 1 and 10),
  created_at  timestamptz not null default now(),
  constraint class_schedules_time_order check (end_time > start_time)
);
create index if not exists class_schedules_user_day_idx on public.class_schedules (user_id, day_of_week, start_time);

-- -------------------------------------------------------------------- tasks -
create table if not exists public.tasks (
  id              uuid primary key default gen_random_uuid(),
  user_id         uuid not null default auth.uid() references auth.users (id) on delete cascade,
  title           text not null check (char_length(title) between 1 and 200),
  description     text check (char_length(description) <= 5000),
  category        text not null default 'assignment'
                    check (category in ('assignment', 'project', 'quiz', 'exam', 'other')),
  task_type       text not null default 'other'
                    check (task_type in ('exam', 'quiz', 'project_submission', 'presentation', 'lab', 'assignment', 'discussion', 'reading', 'other')),
  grade_weight    numeric(5,2) check (grade_weight is null or grade_weight between 0 and 100),
  urgency         text not null default 'medium'
                    check (urgency in ('low', 'medium', 'high', 'critical')),
  course          text check (char_length(course) <= 60),
  semester        text check (semester is null or semester in ('1st', '2nd', 'mid_year')),
  year_level      smallint check (year_level is null or year_level between 1 and 10),
  due_at          timestamptz not null,
  estimated_hours numeric(5,2) not null default 2 check (estimated_hours > 0 and estimated_hours <= 200),
  status          text not null default 'todo' check (status in ('todo', 'in_progress', 'done')),
  completed_at    timestamptz,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);
create index if not exists tasks_user_due_idx    on public.tasks (user_id, due_at);
create index if not exists tasks_user_status_idx on public.tasks (user_id, status);

-- Safe upgrades for databases created from earlier schema versions.
alter table public.class_schedules add column if not exists semester text not null default '1st';
alter table public.class_schedules add column if not exists year_level smallint not null default 1;
alter table public.tasks add column if not exists semester text;
alter table public.tasks add column if not exists year_level smallint;
alter table public.tasks add column if not exists task_type text not null default 'other';
alter table public.tasks add column if not exists grade_weight numeric(5,2);
alter table public.tasks drop constraint if exists tasks_task_type_check;
alter table public.tasks add constraint tasks_task_type_check
  check (task_type in ('exam', 'quiz', 'project_submission', 'presentation', 'lab', 'assignment', 'discussion', 'reading', 'other'));
alter table public.tasks drop constraint if exists tasks_grade_weight_check;
alter table public.tasks add constraint tasks_grade_weight_check
  check (grade_weight is null or grade_weight between 0 and 100);
update public.tasks set task_type = case category
  when 'exam' then 'exam' when 'quiz' then 'quiz' when 'project' then 'project_submission'
  when 'assignment' then 'assignment' else 'other' end
where task_type = 'other';

drop trigger if exists tasks_updated_at on public.tasks;
create trigger tasks_updated_at before update on public.tasks
  for each row execute function public.set_updated_at();

-- ----------------------------------------------------------------- subtasks -
create table if not exists public.subtasks (
  id              uuid primary key default gen_random_uuid(),
  task_id         uuid not null references public.tasks (id) on delete cascade,
  user_id         uuid not null default auth.uid() references auth.users (id) on delete cascade,
  title           text not null check (char_length(title) between 1 and 200),
  is_done         boolean not null default false,
  position        integer not null default 0,
  estimated_hours numeric(5,2) check (estimated_hours > 0 and estimated_hours <= 100),
  created_at      timestamptz not null default now()
);
create index if not exists subtasks_task_idx on public.subtasks (task_id, position);

-- ------------------------------------------------------------ chat_messages -
create table if not exists public.chat_messages (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null default auth.uid() references auth.users (id) on delete cascade,
  role       text not null check (role in ('user', 'assistant')),
  content    text not null check (char_length(content) between 1 and 20000),
  created_at timestamptz not null default now()
);
create index if not exists chat_messages_user_created_idx on public.chat_messages (user_id, created_at);

-- =============================================================================
-- Row Level Security
-- (select auth.uid()) is wrapped in a sub-select so Postgres evaluates it once
-- per statement instead of once per row.
-- =============================================================================
alter table public.profiles        enable row level security;
alter table public.class_schedules enable row level security;
alter table public.tasks           enable row level security;
alter table public.subtasks        enable row level security;
alter table public.chat_messages   enable row level security;

-- profiles: read / create / update own row (deleted only via auth.users cascade)
drop policy if exists profiles_select_own on public.profiles;
drop policy if exists profiles_insert_own on public.profiles;
drop policy if exists profiles_update_own on public.profiles;
create policy profiles_select_own on public.profiles for select to authenticated
  using ((select auth.uid()) = id);
create policy profiles_insert_own on public.profiles for insert to authenticated
  with check ((select auth.uid()) = id);
create policy profiles_update_own on public.profiles for update to authenticated
  using ((select auth.uid()) = id) with check ((select auth.uid()) = id);

-- class_schedules
drop policy if exists class_schedules_own on public.class_schedules;
create policy class_schedules_own on public.class_schedules for all to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

-- tasks
drop policy if exists tasks_own on public.tasks;
create policy tasks_own on public.tasks for all to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

-- subtasks: also require that the parent task belongs to the same student
drop policy if exists subtasks_own on public.subtasks;
create policy subtasks_own on public.subtasks for all to authenticated
  using ((select auth.uid()) = user_id)
  with check (
    (select auth.uid()) = user_id
    and exists (
      select 1 from public.tasks t
      where t.id = task_id and t.user_id = (select auth.uid())
    )
  );

-- chat_messages: read / write / clear own history (messages are never edited)
drop policy if exists chat_messages_select_own on public.chat_messages;
drop policy if exists chat_messages_insert_own on public.chat_messages;
drop policy if exists chat_messages_delete_own on public.chat_messages;
create policy chat_messages_select_own on public.chat_messages for select to authenticated
  using ((select auth.uid()) = user_id);
create policy chat_messages_insert_own on public.chat_messages for insert to authenticated
  with check ((select auth.uid()) = user_id);
create policy chat_messages_delete_own on public.chat_messages for delete to authenticated
  using ((select auth.uid()) = user_id);

-- ------------------------------------------------------------------ grants --
-- Signed-out (anon) visitors get nothing; signed-in students get only what the
-- policies above then narrow down to their own rows.
revoke all on public.profiles, public.class_schedules, public.tasks,
              public.subtasks, public.chat_messages from anon;

grant select, insert, update          on public.profiles        to authenticated;
grant select, insert, update, delete  on public.class_schedules to authenticated;
grant select, insert, update, delete  on public.tasks           to authenticated;
grant select, insert, update, delete  on public.subtasks        to authenticated;
grant select, insert, delete          on public.chat_messages   to authenticated;
