import axios from 'axios';
import api from './api';

export function extractNoteErrorMessage(err, fallback = 'Notes request failed.') {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
  }
  return fallback;
}

export async function fetchNotes(params = {}) {
  const cleanParams = {};
  if (params.note_type) cleanParams.note_type = params.note_type;
  if (params.meeting_id) cleanParams.meeting_id = params.meeting_id;
  if (params.pinned_only) cleanParams.pinned_only = true;
  if (params.search?.trim()) cleanParams.search = params.search.trim();
  if (params.limit !== undefined) cleanParams.limit = params.limit;
  if (params.offset !== undefined) cleanParams.offset = params.offset;

  const response = await api.get('/api/v1/notes', {
    params: cleanParams,
  });
  return response.data;
}

export async function fetchNoteById(noteId) {
  const response = await api.get(`/api/v1/notes/${noteId}`);
  return response.data;
}

export async function createNote(payload) {
  const response = await api.post('/api/v1/notes', payload);
  return response.data;
}

export async function updateNote(noteId, payload) {
  const response = await api.patch(`/api/v1/notes/${noteId}`, payload);
  return response.data;
}

export async function deleteNote(noteId) {
  await api.delete(`/api/v1/notes/${noteId}`);
}
