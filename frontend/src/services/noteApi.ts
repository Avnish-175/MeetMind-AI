import axios from 'axios';
import api from './api';
import type {
  CreateNotePayload,
  Note,
  NoteFilterParams,
  NoteListResponse,
  UpdateNotePayload,
} from '../types/note';

export function extractNoteErrorMessage(
  err: unknown,
  fallback = 'Notes request failed.'
): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
  }
  return fallback;
}

export async function fetchNotes(
  params: NoteFilterParams = {}
): Promise<NoteListResponse> {
  const cleanParams: Record<string, string | number | boolean> = {};
  if (params.note_type) cleanParams.note_type = params.note_type;
  if (params.meeting_id) cleanParams.meeting_id = params.meeting_id;
  if (params.pinned_only) cleanParams.pinned_only = true;
  if (params.search?.trim()) cleanParams.search = params.search.trim();
  if (params.limit !== undefined) cleanParams.limit = params.limit;
  if (params.offset !== undefined) cleanParams.offset = params.offset;

  const response = await api.get<NoteListResponse>('/api/v1/notes', {
    params: cleanParams,
  });
  return response.data;
}

export async function fetchNoteById(noteId: number): Promise<Note> {
  const response = await api.get<Note>(`/api/v1/notes/${noteId}`);
  return response.data;
}

export async function createNote(payload: CreateNotePayload): Promise<Note> {
  const response = await api.post<Note>('/api/v1/notes', payload);
  return response.data;
}

export async function updateNote(
  noteId: number,
  payload: UpdateNotePayload
): Promise<Note> {
  const response = await api.patch<Note>(`/api/v1/notes/${noteId}`, payload);
  return response.data;
}

export async function deleteNote(noteId: number): Promise<void> {
  await api.delete(`/api/v1/notes/${noteId}`);
}
