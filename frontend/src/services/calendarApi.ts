import axios from 'axios';
import api from './api';
import type {
  CalendarEventListResponse,
  CalendarEventRecord,
  CalendarFilterParams,
  CreateCalendarEventPayload,
  UpdateCalendarEventPayload,
} from '../types/calendar';

export function extractCalendarErrorMessage(
  err: unknown,
  fallback = 'Calendar request failed.'
): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
  }
  return fallback;
}

export async function fetchCalendarEvents(
  params: CalendarFilterParams = {}
): Promise<CalendarEventListResponse> {
  const cleanParams: Record<string, string> = {};
  if (params.start_from) cleanParams.start_from = params.start_from;
  if (params.end_to) cleanParams.end_to = params.end_to;
  if (params.event_type) cleanParams.event_type = params.event_type;
  if (params.source_type) cleanParams.source_type = params.source_type;

  const response = await api.get<CalendarEventListResponse>(
    '/api/v1/calendar/events',
    { params: cleanParams }
  );
  return response.data;
}

export async function fetchCalendarEventById(
  eventId: number
): Promise<CalendarEventRecord> {
  const response = await api.get<CalendarEventRecord>(
    `/api/v1/calendar/events/${eventId}`
  );
  return response.data;
}

export async function createCalendarEvent(
  payload: CreateCalendarEventPayload
): Promise<CalendarEventRecord> {
  const response = await api.post<CalendarEventRecord>(
    '/api/v1/calendar/events',
    payload
  );
  return response.data;
}

export async function updateCalendarEvent(
  eventId: number,
  payload: UpdateCalendarEventPayload
): Promise<CalendarEventRecord> {
  const response = await api.patch<CalendarEventRecord>(
    `/api/v1/calendar/events/${eventId}`,
    payload
  );
  return response.data;
}

export async function deleteCalendarEvent(eventId: number): Promise<void> {
  await api.delete(`/api/v1/calendar/events/${eventId}`);
}
