export const CATEGORIES = [
  { value: 'assignment', label: 'Assignment' },
  { value: 'project', label: 'Project' },
  { value: 'quiz', label: 'Quiz' },
  { value: 'exam', label: 'Exam' },
  { value: 'other', label: 'Other' },
]
export const TASK_TYPES = [
  { value: 'exam', label: 'Exam' },
  { value: 'quiz', label: 'Quiz' },
  { value: 'project_submission', label: 'Project submission' },
  { value: 'presentation', label: 'Presentation' },
  { value: 'lab', label: 'Lab / practical' },
  { value: 'assignment', label: 'Assignment' },
  { value: 'discussion', label: 'Discussion' },
  { value: 'reading', label: 'Reading' },
  { value: 'other', label: 'Other' },
]
export const URGENCIES = [
  { value: 'low', label: 'Light' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'Heavy' },
  { value: 'critical', label: 'Critical' },
]
export const MIN_PASSWORD_LENGTH = 8
export const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
export const labelOf = (list, value) => list.find((i) => i.value === value)?.label ?? value
