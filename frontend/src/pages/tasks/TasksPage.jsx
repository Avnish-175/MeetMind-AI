import { useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  ListTodo,
  Loader2,
  Plus,
} from 'lucide-react';
import { CreateEventModal } from '../../components/calendar/CreateEventModal';
import { CreateTaskModal } from '../../components/tasks/CreateTaskModal';
import { EditTaskModal } from '../../components/tasks/EditTaskModal';
import { TaskCard } from '../../components/tasks/TaskCard';
import { TaskDetails } from '../../components/tasks/TaskDetails';
import { TaskFilters } from '../../components/tasks/TaskFilters';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import { useCalendarStore } from '../../store/useCalendarStore';
import { useTaskStore } from '../../store/useTaskStore';

export function TasksPage() {
  useDocumentTitle('Tasks');

  const {
    tasks,
    counts,
    selectedTask,
    filters,
    isLoading,
    error,
    setFilters,
    loadTasks,
    selectTask,
    addTask,
    editTask,
    removeTask,
    addSubtask,
    toggleSubtask,
    removeSubtask,
    clearError,
  } = useTaskStore();

  const { addEvent } = useCalendarStore();

  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [editingTask, setEditingTask] = useState(null);
  const [schedulingTask, setSchedulingTask] = useState(null);

  useEffect(() => {
    void loadTasks();
  }, [filters, loadTasks]);

  const handleToggleComplete = async (task) => {
    const nextStatus = task.status === 'Completed' ? 'Todo' : 'Completed';
    await editTask(task.id, { status: nextStatus });
  };

  const buildCalendarInitials = (task) => {
    const base = task.due_date ? new Date(task.due_date) : new Date(Date.now() + 3600000);
    const end = new Date(base.getTime() + 60 * 60 * 1000);
    return {
      title: task.title,
      description: task.description ?? '',
      start_datetime: base.toISOString(),
      end_datetime: end.toISOString(),
      event_type: 'Task',
      source_type: 'Task',
      task_id: task.id,
      meeting_id: task.meeting_id,
      reminder_minutes: 30,
    };
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">Tasks</h1>
          <p className="mt-0.5 text-xs text-slate-600">
            Manage manual tasks and action items extracted from your meetings.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setIsCreateOpen(true)}
          className="saas-btn-primary w-fit px-3.5 py-1.5 text-xs"
        >
          <Plus className="h-3.5 w-3.5" />
          New Task
        </button>
      </div>

      {/* Dashboard counts */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <div className="saas-card px-3.5 py-2.5">
          <div className="flex items-center justify-between text-[11px] font-medium text-slate-500">
            <span>Total Tasks</span>
            <ListTodo className="h-3.5 w-3.5 text-slate-400" />
          </div>
          <p className="mt-1 text-xl font-bold tabular-nums text-slate-900">{counts.total}</p>
        </div>
        <div className="saas-card px-3.5 py-2.5">
          <div className="flex items-center justify-between text-[11px] font-medium text-slate-500">
            <span>Todo</span>
            <Clock className="h-3.5 w-3.5 text-slate-400" />
          </div>
          <p className="mt-1 text-xl font-bold tabular-nums text-slate-900">{counts.todo}</p>
        </div>
        <div className="saas-card px-3.5 py-2.5">
          <div className="flex items-center justify-between text-[11px] font-medium text-indigo-600">
            <span>In Progress</span>
            <Loader2 className="h-3.5 w-3.5 text-indigo-500" />
          </div>
          <p className="mt-1 text-xl font-bold tabular-nums text-indigo-700">{counts.in_progress}</p>
        </div>
        <div className="saas-card px-3.5 py-2.5">
          <div className="flex items-center justify-between text-[11px] font-medium text-emerald-600">
            <span>Completed</span>
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
          </div>
          <p className="mt-1 text-xl font-bold tabular-nums text-emerald-700">{counts.completed}</p>
        </div>
        <div className="saas-card px-3.5 py-2.5">
          <div className="flex items-center justify-between text-[11px] font-medium text-rose-600">
            <span>Overdue</span>
            <AlertCircle className="h-3.5 w-3.5 text-rose-500" />
          </div>
          <p className="mt-1 text-xl font-bold tabular-nums text-rose-700">{counts.overdue}</p>
        </div>
      </div>

      <TaskFilters filters={filters} onChange={setFilters} />

      {error && (
        <div className="flex items-center justify-between rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          <span>{error}</span>
          <button
            type="button"
            onClick={clearError}
            className="text-xs font-medium underline"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="space-y-2.5 lg:col-span-7 lg:max-h-[calc(100dvh-16rem)] lg:overflow-y-auto lg:pr-1">
          {isLoading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((i) => (
                <div
                  key={i}
                  className="h-24 animate-pulse rounded-xl border border-slate-200 bg-white"
                />
              ))}
            </div>
          ) : tasks.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center shadow-xs">
              <div className="flex h-11 w-11 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
                <ListTodo className="h-5 w-5" />
              </div>
              <h3 className="mt-3 text-sm font-semibold text-slate-900">
                No tasks found
              </h3>
              <p className="mt-1 max-w-xs text-xs text-slate-500">
                Create a new task or convert action items from your analyzed meetings.
              </p>
              <button
                type="button"
                onClick={() => setIsCreateOpen(true)}
                className="saas-btn-primary mt-4 text-xs"
              >
                <Plus className="h-3.5 w-3.5" />
                New Task
              </button>
            </div>
          ) : (
            tasks.map((task) => (
              <TaskCard
                key={task.id}
                task={task}
                isSelected={selectedTask?.id === task.id}
                onSelect={selectTask}
                onToggleComplete={(t) => void handleToggleComplete(t)}
              />
            ))
          )}
        </div>

        <div className="lg:col-span-5">
          <TaskDetails
            task={selectedTask}
            onEdit={(t) => setEditingTask(t)}
            onDelete={removeTask}
            onStatusChange={async (id, status) => {
              await editTask(id, { status });
            }}
            onScheduleOnCalendar={(t) => setSchedulingTask(t)}
            onAddSubtask={addSubtask}
            onToggleSubtask={toggleSubtask}
            onDeleteSubtask={removeSubtask}
          />
        </div>
      </div>

      <CreateTaskModal
        isOpen={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
        onSubmit={async (payload) => {
          await addTask(payload);
        }}
      />

      <EditTaskModal
        task={editingTask}
        onClose={() => setEditingTask(null)}
        onSubmit={async (id, payload) => {
          await editTask(id, payload);
        }}
      />

      <CreateEventModal
        isOpen={schedulingTask !== null}
        onClose={() => setSchedulingTask(null)}
        initialValues={schedulingTask ? buildCalendarInitials(schedulingTask) : undefined}
        modalTitle="Schedule Task on Calendar"
        onSubmit={async (payload) => {
          await addEvent(payload);
        }}
      />
    </div>
  );
}
