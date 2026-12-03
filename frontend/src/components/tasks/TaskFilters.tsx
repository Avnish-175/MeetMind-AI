import { Search } from 'lucide-react';
import type { TaskFilterParams, TaskPriority, TaskSourceType, TaskStatus } from '../../types/task';

interface TaskFiltersProps {
  filters: TaskFilterParams;
  onChange: (patch: Partial<TaskFilterParams>) => void;
}

export function TaskFilters({ filters, onChange }: TaskFiltersProps) {
  return (
    <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs lg:flex-row lg:items-center">
      <div className="relative flex-1">
        <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
        <input
          type="text"
          value={filters.search ?? ''}
          onChange={(e) => onChange({ search: e.target.value })}
          placeholder="Search tasks by title or description..."
          className="w-full rounded-lg border border-slate-200 py-2 pr-3 pl-9 text-sm text-slate-800 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
        />
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <select
          value={filters.status ?? ''}
          onChange={(e) => onChange({ status: e.target.value as TaskStatus | '' })}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
          aria-label="Filter by status"
        >
          <option value="">All Statuses</option>
          <option value="Todo">Todo</option>
          <option value="In Progress">In Progress</option>
          <option value="Completed">Completed</option>
        </select>

        <select
          value={filters.priority ?? ''}
          onChange={(e) => onChange({ priority: e.target.value as TaskPriority | '' })}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
          aria-label="Filter by priority"
        >
          <option value="">All Priorities</option>
          <option value="Urgent">Urgent</option>
          <option value="High">High</option>
          <option value="Medium">Medium</option>
          <option value="Low">Low</option>
        </select>

        <select
          value={filters.source_type ?? ''}
          onChange={(e) => onChange({ source_type: e.target.value as TaskSourceType | '' })}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
          aria-label="Filter by source"
        >
          <option value="">All Sources</option>
          <option value="Manual">Manual</option>
          <option value="Meeting">Meeting</option>
        </select>

        <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-700">
          <input
            type="checkbox"
            checked={Boolean(filters.overdue_only)}
            onChange={(e) => onChange({ overdue_only: e.target.checked })}
            className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
          />
          Overdue only
        </label>

        <select
          value={`${filters.sort_by ?? 'created_at'}:${filters.sort_order ?? 'desc'}`}
          onChange={(e) => {
            const [sort_by, sort_order] = e.target.value.split(':') as [
              'created_at' | 'due_date' | 'priority',
              'asc' | 'desc',
            ];
            onChange({ sort_by, sort_order });
          }}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
          aria-label="Sort tasks"
        >
          <option value="created_at:desc">Newest first</option>
          <option value="created_at:asc">Oldest first</option>
          <option value="due_date:asc">Due date (earliest)</option>
          <option value="due_date:desc">Due date (latest)</option>
          <option value="priority:desc">Highest priority</option>
        </select>
      </div>
    </div>
  );
}
