import { Link } from 'react-router-dom';
import { Pin, Video } from 'lucide-react';
import type { Note } from '../../types/note';

interface NoteCardProps {
  note: Note;
  isSelected: boolean;
  onSelect: (note: Note) => void;
  onTogglePin: (note: Note) => void;
}

export function NoteCard({
  note,
  isSelected,
  onSelect,
  onTogglePin,
}: NoteCardProps) {
  return (
    <div
      onClick={() => onSelect(note)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          onSelect(note);
        }
      }}
      className={`cursor-pointer rounded-xl border p-4 transition-all ${
        isSelected
          ? 'border-indigo-500 bg-indigo-50/30 ring-1 ring-indigo-500'
          : 'border-slate-200 bg-white hover:border-slate-300 hover:shadow-xs'
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <span
              className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                note.note_type === 'Meeting'
                  ? 'bg-indigo-50 text-indigo-700'
                  : 'bg-slate-100 text-slate-700'
              }`}
            >
              {note.note_type}
            </span>
            {note.is_pinned && (
              <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
                Pinned
              </span>
            )}
          </div>
          <h3 className="mt-1.5 truncate text-sm font-semibold text-slate-900">
            {note.title}
          </h3>
        </div>

        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onTogglePin(note);
          }}
          className={`rounded-lg p-1.5 transition-colors ${
            note.is_pinned
              ? 'bg-amber-50 text-amber-600 hover:bg-amber-100'
              : 'text-slate-400 hover:bg-slate-100 hover:text-slate-600'
          }`}
          aria-label={note.is_pinned ? 'Unpin note' : 'Pin note'}
        >
          <Pin className="h-4 w-4" />
        </button>
      </div>

      {note.content && (
        <p className="mt-2 line-clamp-2 text-xs text-slate-600">{note.content}</p>
      )}

      <div className="mt-3 flex items-center justify-between text-[11px] text-slate-400">
        {note.meeting_id ? (
          <Link
            to={`/meetings/${note.meeting_id}`}
            onClick={(e) => e.stopPropagation()}
            className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:underline"
          >
            <Video className="h-3 w-3" />
            {note.meeting_title || `Meeting #${note.meeting_id}`}
          </Link>
        ) : (
          <span />
        )}
        <span>Updated {new Date(note.updated_at).toLocaleDateString()}</span>
      </div>
    </div>
  );
}
