-- Limit new profile, class, and task year levels to six years.
-- NOT VALID preserves any existing rows above Year 6 while enforcing the new limit
-- for inserts and updates, so no existing user data is rewritten or deleted.
alter table public.profiles
  drop constraint if exists profiles_year_level_check,
  add constraint profiles_year_level_check check (year_level between 1 and 6) not valid;

alter table public.class_schedules
  drop constraint if exists class_schedules_year_level_check,
  add constraint class_schedules_year_level_check check (year_level between 1 and 6) not valid;

alter table public.tasks
  drop constraint if exists tasks_year_level_check,
  add constraint tasks_year_level_check check (year_level is null or year_level between 1 and 6) not valid;
