export type EventSourceType = 'Manual' | 'Meeting' | 'Task';
export type EventType =
  | 'General'
  | 'Meeting'
  | 'Task'
  | 'Reminder'
  | 'Personal'
  | 'Deadline';

export interface CalendarEventRecord {
  id: number;
  user_id: number;
  title: string;
  description: string | null;
  start_datetime: string;
  end_datetime: string;
  all_day: boolean;
  location: string | null;
  event_type: EventType;
  reminder_minutes: number | null;
  reminder_at: string | null;
  source_type: EventSourceType;
  meeting_id: number | null;
  task_id: number | null;
  meeting_title: string | null;
  task_title: string | null;
  has_overlap: boolean;
  created_at: string;
  updated_at: string;
}

export interface CalendarEventListResponse {
  items: CalendarEventRecord[];
  total: number;
}

export interface CreateCalendarEventPayload {
  title: string;
  description?: string | null;
  start_datetime: string;
  end_datetime: string;
  all_day?: boolean;
  location?: string | null;
  event_type?: EventType;
  reminder_minutes?: number | null;
  source_type?: EventSourceType;
  meeting_id?: number | null;
  task_id?: number | null;
}

export interface UpdateCalendarEventPayload {
  title?: string;
  description?: string | null;
  start_datetime?: string;
  end_datetime?: string;
  all_day?: boolean;
  location?: string | null;
  event_type?: EventType;
  reminder_minutes?: number | null;
  clear_reminder?: boolean;
}

export interface CalendarFilterParams {
  start_from?: string;
  end_to?: string;
  event_type?: EventType | '';
  source_type?: EventSourceType | '';
}
