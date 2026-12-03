export type NoteType = 'Personal' | 'Meeting';

export interface Note {
  id: number;
  user_id: number;
  title: string;
  content: string;
  note_type: NoteType;
  meeting_id: number | null;
  meeting_title: string | null;
  is_pinned: boolean;
  created_at: string;
  updated_at: string;
}

export interface NoteListResponse {
  items: Note[];
  total: number;
}

export interface CreateNotePayload {
  title: string;
  content: string;
  note_type?: NoteType;
  meeting_id?: number | null;
  is_pinned?: boolean;
}

export interface UpdateNotePayload {
  title?: string;
  content?: string;
  note_type?: NoteType;
  is_pinned?: boolean;
}

export interface NoteFilterParams {
  note_type?: NoteType | '';
  meeting_id?: number;
  pinned_only?: boolean;
  search?: string;
  limit?: number;
  offset?: number;
}
