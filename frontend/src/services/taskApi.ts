import axios from 'axios';
import api from './api';
import type {
  CreateTaskPayload,
  Subtask,
  Task,
  TaskFilterParams,
  TaskListResponse,
  UpdateTaskPayload,
} from '../types/task';

export function extractTaskErrorMessage(
  err: unknown,
  fallback = 'Task request failed.'
): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
  }
  return fallback;
}

export async function fetchTasks(params: TaskFilterParams = {}): Promise<TaskListResponse> {
  const cleanParams: Record<string, string | number | boolean> = {};
  if (params.status) cleanParams.status = params.status;
  if (params.priority) cleanParams.priority = params.priority;
  if (params.source_type) cleanParams.source_type = params.source_type;
  if (params.meeting_id) cleanParams.meeting_id = params.meeting_id;
  if (params.overdue_only) cleanParams.overdue_only = true;
  if (params.search?.trim()) cleanParams.search = params.search.trim();
  if (params.sort_by) cleanParams.sort_by = params.sort_by;
  if (params.sort_order) cleanParams.sort_order = params.sort_order;
  if (params.limit !== undefined) cleanParams.limit = params.limit;
  if (params.offset !== undefined) cleanParams.offset = params.offset;

  const response = await api.get<TaskListResponse>('/api/v1/tasks', {
    params: cleanParams,
  });
  return response.data;
}

export async function fetchTaskById(taskId: number): Promise<Task> {
  const response = await api.get<Task>(`/api/v1/tasks/${taskId}`);
  return response.data;
}

export async function createTask(payload: CreateTaskPayload): Promise<Task> {
  const response = await api.post<Task>('/api/v1/tasks', payload);
  return response.data;
}

export async function updateTask(
  taskId: number,
  payload: UpdateTaskPayload
): Promise<Task> {
  const response = await api.patch<Task>(`/api/v1/tasks/${taskId}`, payload);
  return response.data;
}

export async function deleteTask(taskId: number): Promise<void> {
  await api.delete(`/api/v1/tasks/${taskId}`);
}

export async function createSubtask(
  taskId: number,
  title: string
): Promise<Subtask> {
  const response = await api.post<Subtask>(`/api/v1/tasks/${taskId}/subtasks`, {
    title,
  });
  return response.data;
}

export async function updateSubtask(
  taskId: number,
  subtaskId: number,
  payload: { title?: string; is_completed?: boolean }
): Promise<Subtask> {
  const response = await api.patch<Subtask>(
    `/api/v1/tasks/${taskId}/subtasks/${subtaskId}`,
    payload
  );
  return response.data;
}

export async function deleteSubtask(
  taskId: number,
  subtaskId: number
): Promise<void> {
  await api.delete(`/api/v1/tasks/${taskId}/subtasks/${subtaskId}`);
}
