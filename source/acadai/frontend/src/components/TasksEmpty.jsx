import { EmptyState } from './ui'

export default function TasksEmpty({ hasTasks, onAdd }) {
  return hasTasks ? (
    <EmptyState title="Nothing matches these filters">Clear the search or pick a different tab.</EmptyState>
  ) : (
    <EmptyState title="No tasks yet">
      Add your first assignment, quiz or exam to start tracking deadlines.
      <div className="mt-3">
        <button type="button" className="btn-primary" onClick={onAdd}>Add a task</button>
      </div>
    </EmptyState>
  )
}
