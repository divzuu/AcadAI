-- Adds semester/year metadata while preserving existing class and task rows.
alter table public.class_schedules
  add column if not exists semester text not null default '1st',
  add column if not exists year_level smallint not null default 1;

alter table public.class_schedules
  drop constraint if exists class_schedules_semester_check,
  add constraint class_schedules_semester_check check (semester in ('1st', '2nd', 'mid_year')),
  drop constraint if exists class_schedules_year_level_check,
  add constraint class_schedules_year_level_check check (year_level between 1 and 10);

alter table public.tasks
  add column if not exists semester text,
  add column if not exists year_level smallint;

alter table public.tasks
  drop constraint if exists tasks_semester_check,
  add constraint tasks_semester_check check (semester is null or semester in ('1st', '2nd', 'mid_year')),
  drop constraint if exists tasks_year_level_check,
  add constraint tasks_year_level_check check (year_level is null or year_level between 1 and 10);
