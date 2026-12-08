import axios from 'axios';
import api from './api';

export function extractCalendarErrorMessage(
  err,
  fallback = 'Calendar request failed.'
) {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
  }
  return fallback;
}

export async function fetchCalendarEvents(params = {}) {
  const cleanParams = {};
  if (params.start_from) cleanParams.start_from = params.start_from;
  if (params.end_to) cleanParams.end_to = params.end_to;
  if (params.event_type) cleanParams.event_type = params.event_type;
  if (params.source_type) cleanParams.source_type = params.source_type;

  const response = await api.get('/api/v1/calendar/events', {
    params: cleanParams,
  });
  return response.data;
}

export async function fetchCalendarEventById(eventId) {
  const response = await api.get(`/api/v1/calendar/events/${eventId}`);
  return response.data;
}

export async function createCalendarEvent(payload) {
  const response = await api.post('/api/v1/calendar/events', payload);
  return response.data;
}

export async function updateCalendarEvent(eventId, payload) {
  const response = await api.patch(`/api/v1/calendar/events/${eventId}`, payload);
  return response.data;
}

export async function deleteCalendarEvent(eventId) {
  await api.delete(`/api/v1/calendar/events/${eventId}`);
}
