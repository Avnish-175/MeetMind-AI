import { create } from 'zustand';
import {
  createSubtask,
  createTask,
  deleteSubtask,
  deleteTask,
  extractTaskErrorMessage,
  fetchTaskById,
  fetchTasks,
  updateSubtask,
  updateTask,
} from '../services/taskApi';
import type {
  CreateTaskPayload,
  Task,
  TaskFilterParams,
  TaskSummaryCounts,
  UpdateTaskPayload,
} from '../types/task';

interface TaskState {
  tasks: Task[];
  total: number;
  counts: TaskSummaryCounts;
  selectedTask: Task | null;
  filters: TaskFilterParams;
  isLoading: boolean;
  isSaving: boolean;
  error: string | null;
  setFilters: (patch: Partial<TaskFilterParams>) => void;
  loadTasks: (overrideFilters?: TaskFilterParams) => Promise<void>;
  selectTask: (task: Task | null) => void;
  refreshTask: (taskId: number) => Promise<void>;
  addTask: (payload: CreateTaskPayload) => Promise<Task>;
  editTask: (taskId: number, payload: UpdateTaskPayload) => Promise<Task>;
  removeTask: (taskId: number) => Promise<void>;
  addSubtask: (taskId: number, title: string) => Promise<void>;
  toggleSubtask: (taskId: number, subtaskId: number, isCompleted: boolean) => Promise<void>;
  removeSubtask: (taskId: number, subtaskId: number) => Promise<void>;
  clearError: () => void;
}

const defaultCounts: TaskSummaryCounts = {
  total: 0,
  todo: 0,
  in_progress: 0,
  completed: 0,
  overdue: 0,
};

export const useTaskStore = create<TaskState>((set, get) => ({
  tasks: [],
  total: 0,
  counts: defaultCounts,
  selectedTask: null,
  filters: {
    status: '',
    priority: '',
    source_type: '',
    overdue_only: false,
    search: '',
    sort_by: 'created_at',
    sort_order: 'desc',
    limit: 50,
    offset: 0,
  },
  isLoading: false,
  isSaving: false,
  error: null,

  setFilters: (patch) => {
    set((state) => ({
      filters: { ...state.filters, ...patch },
    }));
  },

  loadTasks: async (overrideFilters) => {
    const activeFilters = overrideFilters ?? get().filters;
    set({ isLoading: true, error: null });
    try {
      const data = await fetchTasks(activeFilters);
      const currentSelectedId = get().selectedTask?.id;
      const updatedSelected = currentSelectedId
        ? data.items.find((t) => t.id === currentSelectedId) ?? get().selectedTask
        : null;
      set({
        tasks: data.items,
        total: data.total,
        counts: data.counts,
        selectedTask: updatedSelected,
        isLoading: false,
      });
    } catch (err) {
      set({
        error: extractTaskErrorMessage(err, 'Failed to load tasks.'),
        isLoading: false,
      });
    }
  },

  selectTask: (task) => set({ selectedTask: task }),

  refreshTask: async (taskId) => {
    try {
      const updated = await fetchTaskById(taskId);
      set((state) => ({
        tasks: state.tasks.map((t) => (t.id === taskId ? updated : t)),
        selectedTask: state.selectedTask?.id === taskId ? updated : state.selectedTask,
      }));
    } catch {
      // Keep existing state if refresh fails silently
    }
  },

  addTask: async (payload) => {
    set({ isSaving: true, error: null });
    try {
      const created = await createTask(payload);
      set({ isSaving: false });
      await get().loadTasks();
      return created;
    } catch (err) {
      const msg = extractTaskErrorMessage(err, 'Failed to create task.');
      set({ error: msg, isSaving: false });
      throw new Error(msg);
    }
  },

  editTask: async (taskId, payload) => {
    set({ isSaving: true, error: null });
    try {
      const updated = await updateTask(taskId, payload);
      set((state) => ({
        tasks: state.tasks.map((t) => (t.id === taskId ? updated : t)),
        selectedTask: state.selectedTask?.id === taskId ? updated : state.selectedTask,
        isSaving: false,
      }));
      await get().loadTasks();
      return updated;
    } catch (err) {
      const msg = extractTaskErrorMessage(err, 'Failed to update task.');
      set({ error: msg, isSaving: false });
      throw new Error(msg);
    }
  },

  removeTask: async (taskId) => {
    set({ isSaving: true, error: null });
    try {
      await deleteTask(taskId);
      set((state) => ({
        tasks: state.tasks.filter((t) => t.id !== taskId),
        selectedTask: state.selectedTask?.id === taskId ? null : state.selectedTask,
        isSaving: false,
      }));
      await get().loadTasks();
    } catch (err) {
      const msg = extractTaskErrorMessage(err, 'Failed to delete task.');
      set({ error: msg, isSaving: false });
      throw new Error(msg);
    }
  },

  addSubtask: async (taskId, title) => {
    set({ error: null });
    try {
      await createSubtask(taskId, title);
      await get().refreshTask(taskId);
    } catch (err) {
      const msg = extractTaskErrorMessage(err, 'Failed to add subtask.');
      set({ error: msg });
      throw new Error(msg);
    }
  },

  toggleSubtask: async (taskId, subtaskId, isCompleted) => {
    set({ error: null });
    try {
      await updateSubtask(taskId, subtaskId, { is_completed: isCompleted });
      await get().refreshTask(taskId);
    } catch (err) {
      const msg = extractTaskErrorMessage(err, 'Failed to update subtask.');
      set({ error: msg });
      throw new Error(msg);
    }
  },

  removeSubtask: async (taskId, subtaskId) => {
    set({ error: null });
    try {
      await deleteSubtask(taskId, subtaskId);
      await get().refreshTask(taskId);
    } catch (err) {
      const msg = extractTaskErrorMessage(err, 'Failed to delete subtask.');
      set({ error: msg });
      throw new Error(msg);
    }
  },

  clearError: () => set({ error: null }),
}));
