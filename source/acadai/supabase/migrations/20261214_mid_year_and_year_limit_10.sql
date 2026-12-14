-- Add Mid Year and restore the supported year-level range through Year 10.
-- NOT VALID preserves any pre-existing rows outside the new constraints while
-- applying the checks to future inserts and updates.
alter table public.class_schedules
  drop constraint if exists class_schedules_semester_check,
  add constraint class_schedules_semester_check
    check (semester in ('1st', '2nd', 'mid_year')) not valid,
  drop constraint if exists class_schedules_year_level_check,
  add constraint class_schedules_year_level_check
    check (year_level between 1 and 10) not valid;

alter table public.tasks
  drop constraint if exists tasks_semester_check,
  add constraint tasks_semester_check
    check (semester is null or semester in ('1st', '2nd', 'mid_year')) not valid,
  drop constraint if exists tasks_year_level_check,
  add constraint tasks_year_level_check
    check (year_level is null or year_level between 1 and 10) not valid;

alter table public.profiles
  drop constraint if exists profiles_year_level_check,
  add constraint profiles_year_level_check
    check (year_level between 1 and 10) not valid;
