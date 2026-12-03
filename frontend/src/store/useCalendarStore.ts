import { create } from 'zustand';
import {
  createCalendarEvent,
  deleteCalendarEvent,
  extractCalendarErrorMessage,
  fetchCalendarEvents,
  updateCalendarEvent,
} from '../services/calendarApi';
import type {
  CalendarEventRecord,
  CalendarFilterParams,
  CreateCalendarEventPayload,
  UpdateCalendarEventPayload,
} from '../types/calendar';

export type CalendarViewMode = 'month' | 'week' | 'day';

interface CalendarState {
  events: CalendarEventRecord[];
  viewMode: CalendarViewMode;
  currentDate: Date;
  selectedEvent: CalendarEventRecord | null;
  isLoading: boolean;
  isSaving: boolean;
  error: string | null;
  setViewMode: (mode: CalendarViewMode) => void;
  setCurrentDate: (date: Date) => void;
  selectEvent: (event: CalendarEventRecord | null) => void;
  loadEvents: (params?: CalendarFilterParams) => Promise<void>;
  addEvent: (payload: CreateCalendarEventPayload) => Promise<CalendarEventRecord>;
  editEvent: (
    eventId: number,
    payload: UpdateCalendarEventPayload
  ) => Promise<CalendarEventRecord>;
  removeEvent: (eventId: number) => Promise<void>;
  clearError: () => void;
}

export const useCalendarStore = create<CalendarState>((set, get) => ({
  events: [],
  viewMode: 'month',
  currentDate: new Date(),
  selectedEvent: null,
  isLoading: false,
  isSaving: false,
  error: null,

  setViewMode: (viewMode) => set({ viewMode }),
  setCurrentDate: (currentDate) => set({ currentDate }),
  selectEvent: (selectedEvent) => set({ selectedEvent }),

  loadEvents: async (params = {}) => {
    set({ isLoading: true, error: null });
    try {
      const data = await fetchCalendarEvents(params);
      set({ events: data.items, isLoading: false });
    } catch (err) {
      set({
        error: extractCalendarErrorMessage(err, 'Failed to load calendar events.'),
        isLoading: false,
      });
    }
  },

  addEvent: async (payload) => {
    set({ isSaving: true, error: null });
    try {
      const created = await createCalendarEvent(payload);
      set((state) => ({
        events: [...state.events, created].sort(
          (a, b) =>
            new Date(a.start_datetime).getTime() -
            new Date(b.start_datetime).getTime()
        ),
        isSaving: false,
      }));
      return created;
    } catch (err) {
      const msg = extractCalendarErrorMessage(err, 'Failed to create event.');
      set({ error: msg, isSaving: false });
      throw new Error(msg);
    }
  },

  editEvent: async (eventId, payload) => {
    set({ isSaving: true, error: null });
    try {
      const updated = await updateCalendarEvent(eventId, payload);
      set((state) => ({
        events: state.events.map((ev) => (ev.id === eventId ? updated : ev)),
        selectedEvent:
          state.selectedEvent?.id === eventId ? updated : state.selectedEvent,
        isSaving: false,
      }));
      return updated;
    } catch (err) {
      const msg = extractCalendarErrorMessage(err, 'Failed to update event.');
      set({ error: msg, isSaving: false });
      throw new Error(msg);
    }
  },

  removeEvent: async (eventId) => {
    set({ isSaving: true, error: null });
    try {
      await deleteCalendarEvent(eventId);
      set((state) => ({
        events: state.events.filter((ev) => ev.id !== eventId),
        selectedEvent:
          state.selectedEvent?.id === eventId ? null : state.selectedEvent,
        isSaving: false,
      }));
    } catch (err) {
      const msg = extractCalendarErrorMessage(err, 'Failed to delete event.');
      set({ error: msg, isSaving: false });
      throw new Error(msg);
    }
  },

  clearError: () => set({ error: null }),
}));
