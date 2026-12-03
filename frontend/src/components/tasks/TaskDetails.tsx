import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CalendarPlus,
  Edit3,
  Trash2,
  Video,
} from 'lucide-react';
import type { Task, TaskStatus } from '../../types/task';
import { SubtaskList } from './SubtaskList';

interface TaskDetailsProps {
  task: Task | null;
  onEdit: (task: Task) => void;
  onDelete: (taskId: number) => Promise<void>;
  onStatusChange: (taskId: number, status: TaskStatus) => Promise<void>;
  onScheduleOnCalendar: (task: Task) => void;
  onAddSubtask: (taskId: number, title: string) => Promise<void>;
  onToggleSubtask: (taskId: number, subtaskId: number, isCompleted: boolean) => Promise<void>;
  onDeleteSubtask: (taskId: number, subtaskId: number) => Promise<void>;
}

export function TaskDetails({
  task,
  onEdit,
  onDelete,
  onStatusChange,
  onScheduleOnCalendar,
  onAddSubtask,
  onToggleSubtask,
  onDeleteSubtask,
}: TaskDetailsProps) {
  if (!task) {
    return (
      <div className="flex h-full min-h-[320px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50/50 p-8 text-center">
        <p className="text-sm font-semibold text-slate-700">Select a task</p>
        <p className="mt-1 text-xs text-slate-500">
          Choose a task from the list to inspect details, manage subtasks, or schedule it on your calendar.
        </p>
      </div>
    );
  }

  const isOverdue =
    task.status !== 'Completed' &&
    task.due_date !== null &&
    new Date(task.due_date).getTime() < Date.now();

  return (
    <div className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="flex items-start justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-700">
              {task.source_type}
            </span>
            <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-medium text-indigo-700">
              {task.priority} Priority
            </span>
            {isOverdue && (
              <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2.5 py-0.5 text-[11px] font-medium text-rose-700">
                <AlertTriangle className="h-3 w-3" />
                Overdue
              </span>
            )}
          </div>
          <h2 className="mt-2 text-lg font-semibold text-slate-900">{task.title}</h2>
        </div>

        <div className="flex shrink-0 items-center gap-1.5">
          <button
            type="button"
            onClick={() => onEdit(task)}
            className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50"
            title="Edit task"
            aria-label="Edit task"
          >
            <Edit3 className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => void onDelete(task.id)}
            className="rounded-lg border border-slate-200 p-2 text-rose-600 hover:bg-rose-50"
            title="Delete task"
            aria-label="Delete task"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      {task.description && (
        <div>
          <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Description
          </span>
          <p className="mt-1 whitespace-pre-wrap text-sm text-slate-700">
            {task.description}
          </p>
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div>
          <label className="block text-xs font-semibold uppercase tracking-wide text-slate-500">
            Status
          </label>
          <select
            value={task.status}
            onChange={(e) => void onStatusChange(task.id, e.target.value as TaskStatus)}
            className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
          >
            <option value="Todo">Todo</option>
            <option value="In Progress">In Progress</option>
            <option value="Completed">Completed</option>
          </select>
        </div>

        <div>
          <span className="block text-xs font-semibold uppercase tracking-wide text-slate-500">
            Due Date
          </span>
          <p className="mt-2 text-sm text-slate-800">
            {task.due_date ? new Date(task.due_date).toLocaleString() : 'No due date'}
          </p>
        </div>
      </div>

      {task.meeting_id && (
        <div className="rounded-lg border border-indigo-100 bg-indigo-50/50 p-3">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-indigo-700">
            Source Meeting
          </span>
          <Link
            to={`/meetings/${task.meeting_id}`}
            className="mt-1 inline-flex items-center gap-1.5 text-sm font-medium text-indigo-700 hover:underline"
          >
            <Video className="h-4 w-4" />
            {task.meeting_title || `Meeting #${task.meeting_id}`}
          </Link>
        </div>
      )}

      <div className="border-t border-slate-100 pt-4">
        <button
          type="button"
          onClick={() => onScheduleOnCalendar(task)}
          className="inline-flex items-center gap-2 rounded-lg border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
        >
          <CalendarPlus className="h-4 w-4" />
          Schedule on Calendar
        </button>
      </div>

      <div className="border-t border-slate-100 pt-4">
        <SubtaskList
          taskId={task.id}
          subtasks={task.subtasks}
          onAdd={onAddSubtask}
          onToggle={onToggleSubtask}
          onDelete={onDeleteSubtask}
        />
      </div>
    </div>
  );
}
