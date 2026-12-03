import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Circle,
  Clock,
  ListChecks,
  Video,
} from 'lucide-react';
import type { Task } from '../../types/task';

interface TaskCardProps {
  task: Task;
  isSelected: boolean;
  onSelect: (task: Task) => void;
  onToggleComplete: (task: Task) => void;
}

const priorityStyles: Record<string, string> = {
  Urgent: 'bg-rose-50 text-rose-700 ring-rose-200',
  High: 'bg-amber-50 text-amber-700 ring-amber-200',
  Medium: 'bg-sky-50 text-sky-700 ring-sky-200',
  Low: 'bg-slate-100 text-slate-600 ring-slate-200',
};

const statusStyles: Record<string, string> = {
  Todo: 'bg-slate-100 text-slate-700',
  'In Progress': 'bg-indigo-50 text-indigo-700',
  Completed: 'bg-emerald-50 text-emerald-700',
};

export function TaskCard({
  task,
  isSelected,
  onSelect,
  onToggleComplete,
}: TaskCardProps) {
  const isCompleted = task.status === 'Completed';
  const isOverdue =
    !isCompleted &&
    task.due_date !== null &&
    new Date(task.due_date).getTime() < Date.now();

  const completedSubtasks = task.subtasks.filter((s) => s.is_completed).length;

  return (
    <div
      onClick={() => onSelect(task)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          onSelect(task);
        }
      }}
      className={`cursor-pointer rounded-xl border p-4 transition-all ${
        isSelected
          ? 'border-indigo-500 bg-indigo-50/30 ring-1 ring-indigo-500'
          : 'border-slate-200 bg-white hover:border-slate-300 hover:shadow-xs'
      }`}
    >
      <div className="flex items-start gap-3">
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onToggleComplete(task);
          }}
          className="mt-0.5 shrink-0 text-slate-400 hover:text-indigo-600"
          aria-label={isCompleted ? 'Mark task incomplete' : 'Mark task complete'}
        >
          {isCompleted ? (
            <CheckCircle2 className="h-5 w-5 text-emerald-600" />
          ) : (
            <Circle className="h-5 w-5" />
          )}
        </button>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <h3
              className={`text-sm font-semibold ${
                isCompleted ? 'text-slate-400 line-through' : 'text-slate-900'
              }`}
            >
              {task.title}
            </h3>
            <div className="flex flex-wrap items-center gap-1.5">
              <span
                className={`rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${
                  priorityStyles[task.priority] ?? priorityStyles.Medium
                }`}
              >
                {task.priority}
              </span>
              <span
                className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                  statusStyles[task.status] ?? statusStyles.Todo
                }`}
              >
                {task.status}
              </span>
            </div>
          </div>

          {task.description && (
            <p className="mt-1 line-clamp-2 text-xs text-slate-600">
              {task.description}
            </p>
          )}

          <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-slate-500">
            {task.due_date && (
              <span
                className={`inline-flex items-center gap-1 font-medium ${
                  isOverdue ? 'text-rose-600' : 'text-slate-600'
                }`}
              >
                {isOverdue ? (
                  <AlertTriangle className="h-3.5 w-3.5" />
                ) : (
                  <CalendarClock className="h-3.5 w-3.5 text-slate-400" />
                )}
                {isOverdue ? 'Overdue • ' : 'Due '}
                {new Date(task.due_date).toLocaleDateString()}
              </span>
            )}

            {task.subtasks.length > 0 && (
              <span className="inline-flex items-center gap-1 text-slate-600">
                <ListChecks className="h-3.5 w-3.5 text-slate-400" />
                {completedSubtasks}/{task.subtasks.length} subtasks
              </span>
            )}

            {task.meeting_id && (
              <Link
                to={`/meetings/${task.meeting_id}`}
                onClick={(e) => e.stopPropagation()}
                className="inline-flex items-center gap-1 rounded bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700 hover:bg-indigo-100"
              >
                <Video className="h-3 w-3" />
                {task.meeting_title || `Meeting #${task.meeting_id}`}
              </Link>
            )}

            <span className="ml-auto inline-flex items-center gap-1 text-[11px] text-slate-400">
              <Clock className="h-3 w-3" />
              {new Date(task.created_at).toLocaleDateString()}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
