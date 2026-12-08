import axios from 'axios';
import api from './api';

export function extractTaskErrorMessage(err, fallback = 'Task request failed.') {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
  }
  return fallback;
}

export async function fetchTasks(params = {}) {
  const cleanParams = {};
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

  const response = await api.get('/api/v1/tasks', {
    params: cleanParams,
  });
  return response.data;
}

export async function fetchTaskById(taskId) {
  const response = await api.get(`/api/v1/tasks/${taskId}`);
  return response.data;
}

export async function createTask(payload) {
  const response = await api.post('/api/v1/tasks', payload);
  return response.data;
}

export async function updateTask(taskId, payload) {
  const response = await api.patch(`/api/v1/tasks/${taskId}`, payload);
  return response.data;
}

export async function deleteTask(taskId) {
  await api.delete(`/api/v1/tasks/${taskId}`);
}

export async function createSubtask(taskId, title) {
  const response = await api.post(`/api/v1/tasks/${taskId}/subtasks`, {
    title,
  });
  return response.data;
}

export async function updateSubtask(taskId, subtaskId, payload) {
  const response = await api.patch(
    `/api/v1/tasks/${taskId}/subtasks/${subtaskId}`,
    payload
  );
  return response.data;
}

export async function deleteSubtask(taskId, subtaskId) {
  await api.delete(`/api/v1/tasks/${taskId}/subtasks/${subtaskId}`);
}
