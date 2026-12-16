-- Add task assessment type and optional course grade weight for priority scoring.
alter table public.tasks add column if not exists task_type text not null default 'other';
alter table public.tasks add column if not exists grade_weight numeric(5,2);

alter table public.tasks drop constraint if exists tasks_task_type_check;
alter table public.tasks add constraint tasks_task_type_check
  check (task_type in ('exam', 'quiz', 'project_submission', 'presentation', 'lab', 'assignment', 'discussion', 'reading', 'other'));

alter table public.tasks drop constraint if exists tasks_grade_weight_check;
alter table public.tasks add constraint tasks_grade_weight_check
  check (grade_weight is null or grade_weight between 0 and 100);

update public.tasks set task_type = case category
  when 'exam' then 'exam'
  when 'quiz' then 'quiz'
  when 'project' then 'project_submission'
  when 'assignment' then 'assignment'
  else 'other'
end
where task_type = 'other';
