-- Normalize accidental display-label values to the stored semester key.
alter table public.class_schedules
  drop constraint if exists class_schedules_semester_check;
alter table public.tasks
  drop constraint if exists tasks_semester_check;

update public.class_schedules
set semester = 'mid_year'
where lower(trim(semester)) = 'mid year';

update public.tasks
set semester = 'mid_year'
where lower(trim(semester)) = 'mid year';

alter table public.class_schedules
  add constraint class_schedules_semester_check
    check (semester in ('1st', '2nd', 'mid_year')) not valid;
alter table public.tasks
  add constraint tasks_semester_check
    check (semester is null or semester in ('1st', '2nd', 'mid_year')) not valid;
