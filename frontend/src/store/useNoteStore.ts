import { create } from 'zustand';
import {
  createNote,
  deleteNote,
  extractNoteErrorMessage,
  fetchNotes,
  updateNote,
} from '../services/noteApi';
import type {
  CreateNotePayload,
  Note,
  NoteFilterParams,
  UpdateNotePayload,
} from '../types/note';

interface NoteState {
  notes: Note[];
  total: number;
  selectedNote: Note | null;
  filters: NoteFilterParams;
  isLoading: boolean;
  isSaving: boolean;
  error: string | null;
  setFilters: (patch: Partial<NoteFilterParams>) => void;
  selectNote: (note: Note | null) => void;
  loadNotes: (overrideFilters?: NoteFilterParams) => Promise<void>;
  addNote: (payload: CreateNotePayload) => Promise<Note>;
  editNote: (noteId: number, payload: UpdateNotePayload) => Promise<Note>;
  togglePin: (note: Note) => Promise<void>;
  removeNote: (noteId: number) => Promise<void>;
  clearError: () => void;
}

export const useNoteStore = create<NoteState>((set, get) => ({
  notes: [],
  total: 0,
  selectedNote: null,
  filters: {
    note_type: '',
    pinned_only: false,
    search: '',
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

  selectNote: (selectedNote) => set({ selectedNote }),

  loadNotes: async (overrideFilters) => {
    const activeFilters = overrideFilters ?? get().filters;
    set({ isLoading: true, error: null });
    try {
      const data = await fetchNotes(activeFilters);
      const currentId = get().selectedNote?.id;
      const refreshedSelected = currentId
        ? data.items.find((n) => n.id === currentId) ?? get().selectedNote
        : null;
      set({
        notes: data.items,
        total: data.total,
        selectedNote: refreshedSelected,
        isLoading: false,
      });
    } catch (err) {
      set({
        error: extractNoteErrorMessage(err, 'Failed to load notes.'),
        isLoading: false,
      });
    }
  },

  addNote: async (payload) => {
    set({ isSaving: true, error: null });
    try {
      const created = await createNote(payload);
      set({ selectedNote: created, isSaving: false });
      await get().loadNotes();
      return created;
    } catch (err) {
      const msg = extractNoteErrorMessage(err, 'Failed to create note.');
      set({ error: msg, isSaving: false });
      throw new Error(msg);
    }
  },

  editNote: async (noteId, payload) => {
    set({ isSaving: true, error: null });
    try {
      const updated = await updateNote(noteId, payload);
      set((state) => ({
        notes: state.notes.map((n) => (n.id === noteId ? updated : n)),
        selectedNote: state.selectedNote?.id === noteId ? updated : state.selectedNote,
        isSaving: false,
      }));
      await get().loadNotes();
      return updated;
    } catch (err) {
      const msg = extractNoteErrorMessage(err, 'Failed to update note.');
      set({ error: msg, isSaving: false });
      throw new Error(msg);
    }
  },

  togglePin: async (note) => {
    await get().editNote(note.id, { is_pinned: !note.is_pinned });
  },

  removeNote: async (noteId) => {
    set({ isSaving: true, error: null });
    try {
      await deleteNote(noteId);
      set((state) => ({
        notes: state.notes.filter((n) => n.id !== noteId),
        selectedNote: state.selectedNote?.id === noteId ? null : state.selectedNote,
        isSaving: false,
      }));
      await get().loadNotes();
    } catch (err) {
      const msg = extractNoteErrorMessage(err, 'Failed to delete note.');
      set({ error: msg, isSaving: false });
      throw new Error(msg);
    }
  },

  clearError: () => set({ error: null }),
}));
