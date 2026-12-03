import { Search } from 'lucide-react';
import type { NoteFilterParams, NoteType } from '../../types/note';

interface NotesSearchProps {
  filters: NoteFilterParams;
  onChange: (patch: Partial<NoteFilterParams>) => void;
}

export function NotesSearch({ filters, onChange }: NotesSearchProps) {
  return (
    <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center">
      <div className="relative flex-1">
        <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
        <input
          type="text"
          value={filters.search ?? ''}
          onChange={(e) => onChange({ search: e.target.value })}
          placeholder="Search notes by title or content..."
          className="w-full rounded-lg border border-slate-200 py-2 pr-3 pl-9 text-sm text-slate-800 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
        />
      </div>

      <div className="flex items-center gap-2">
        <select
          value={filters.note_type ?? ''}
          onChange={(e) => onChange({ note_type: e.target.value as NoteType | '' })}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
          aria-label="Filter by note type"
        >
          <option value="">All Notes</option>
          <option value="Personal">Personal</option>
          <option value="Meeting">Meeting</option>
        </select>

        <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-700">
          <input
            type="checkbox"
            checked={Boolean(filters.pinned_only)}
            onChange={(e) => onChange({ pinned_only: e.target.checked })}
            className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
          />
          Pinned only
        </label>
      </div>
    </div>
  );
}
