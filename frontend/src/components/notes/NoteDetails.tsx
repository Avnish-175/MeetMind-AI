import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Edit3, FileText, Pin, Trash2, Video } from 'lucide-react';
import type { Note, UpdateNotePayload } from '../../types/note';
import { NoteEditor } from './NoteEditor';

interface NoteDetailsProps {
  note: Note | null;
  onUpdate: (noteId: number, payload: UpdateNotePayload) => Promise<void>;
  onTogglePin: (note: Note) => Promise<void>;
  onDelete: (noteId: number) => Promise<void>;
}

export function NoteDetails({
  note,
  onUpdate,
  onTogglePin,
  onDelete,
}: NoteDetailsProps) {
  const [isEditing, setIsEditing] = useState(false);

  if (!note) {
    return (
      <div className="flex h-full min-h-[360px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50/50 p-8 text-center">
        <FileText className="h-8 w-8 text-slate-400" />
        <p className="mt-3 text-sm font-semibold text-slate-700">Select a note</p>
        <p className="mt-1 text-xs text-slate-500">
          Choose a note from the list to read or edit its contents.
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="flex items-start justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-700">
              {note.note_type}
            </span>
            {note.meeting_id && (
              <Link
                to={`/meetings/${note.meeting_id}`}
                className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-medium text-indigo-700 hover:bg-indigo-100"
              >
                <Video className="h-3 w-3" />
                {note.meeting_title || `Meeting #${note.meeting_id}`}
              </Link>
            )}
          </div>
          {!isEditing && (
            <h2 className="mt-2 text-lg font-semibold text-slate-900">
              {note.title}
            </h2>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-1.5">
          <button
            type="button"
            onClick={() => void onTogglePin(note)}
            className={`rounded-lg border p-2 transition-colors ${
              note.is_pinned
                ? 'border-amber-200 bg-amber-50 text-amber-600'
                : 'border-slate-200 text-slate-500 hover:bg-slate-50'
            }`}
            title={note.is_pinned ? 'Unpin note' : 'Pin note'}
            aria-label={note.is_pinned ? 'Unpin note' : 'Pin note'}
          >
            <Pin className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setIsEditing((prev) => !prev)}
            className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50"
            title="Edit note"
            aria-label="Edit note"
          >
            <Edit3 className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => void onDelete(note.id)}
            className="rounded-lg border border-slate-200 p-2 text-rose-600 hover:bg-rose-50"
            title="Delete note"
            aria-label="Delete note"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="mt-4">
        {isEditing ? (
          <NoteEditor
            note={note}
            onSave={async (id, payload) => {
              await onUpdate(id, payload);
              setIsEditing(false);
            }}
            onCancel={() => setIsEditing(false)}
          />
        ) : (
          <div className="space-y-4">
            <div className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
              {note.content || (
                <span className="italic text-slate-400">No content yet.</span>
              )}
            </div>
            <div className="border-t border-slate-100 pt-3 text-[11px] text-slate-400">
              Last updated {new Date(note.updated_at).toLocaleString()}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
