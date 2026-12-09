import { useEffect, useState } from 'react';
import { FileText, Plus } from 'lucide-react';
import { CreateNoteModal } from '../../components/notes/CreateNoteModal';
import { NoteCard } from '../../components/notes/NoteCard';
import { NoteDetails } from '../../components/notes/NoteDetails';
import { NotesSearch } from '../../components/notes/NotesSearch';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import { useNoteStore } from '../../store/useNoteStore';

export function NotesPage() {
  useDocumentTitle('Notes');

  const {
    notes,
    selectedNote,
    filters,
    isLoading,
    error,
    setFilters,
    selectNote,
    loadNotes,
    addNote,
    editNote,
    togglePin,
    removeNote,
    clearError,
  } = useNoteStore();

  const [isCreateOpen, setIsCreateOpen] = useState(false);

  useEffect(() => {
    void loadNotes();
  }, [filters, loadNotes]);

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">
            Smart Notes
          </h1>
          <p className="mt-0.5 text-xs text-slate-600">
            Organize personal notes, pinned references, and structured meeting takeaways.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setIsCreateOpen(true)}
          className="saas-btn-primary w-fit px-3.5 py-1.5 text-xs"
        >
          <Plus className="h-3.5 w-3.5" />
          New Note
        </button>
      </div>

      <NotesSearch filters={filters} onChange={setFilters} />

      {error && (
        <div className="flex items-center justify-between rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          <span>{error}</span>
          <button
            type="button"
            onClick={clearError}
            className="text-xs font-medium underline"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="space-y-2.5 lg:col-span-5 lg:max-h-[calc(100dvh-13rem)] lg:overflow-y-auto lg:pr-1">
          {isLoading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((i) => (
                <div
                  key={i}
                  className="h-24 animate-pulse rounded-xl border border-slate-200 bg-white"
                />
              ))}
            </div>
          ) : notes.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center shadow-xs">
              <div className="flex h-11 w-11 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
                <FileText className="h-5 w-5" />
              </div>
              <h3 className="mt-3 text-sm font-semibold text-slate-900">
                No notes found
              </h3>
              <p className="mt-1 max-w-xs text-xs text-slate-500">
                Create a smart note or save highlights from an analyzed meeting.
              </p>
              <button
                type="button"
                onClick={() => setIsCreateOpen(true)}
                className="saas-btn-primary mt-4 text-xs"
              >
                <Plus className="h-3.5 w-3.5" />
                New Note
              </button>
            </div>
          ) : (
            notes.map((note) => (
              <NoteCard
                key={note.id}
                note={note}
                isSelected={selectedNote?.id === note.id}
                onSelect={selectNote}
                onTogglePin={(n) => void togglePin(n)}
              />
            ))
          )}
        </div>

        <div className="lg:col-span-7">
          <NoteDetails
            note={selectedNote}
            onUpdate={async (id, payload) => {
              await editNote(id, payload);
            }}
            onTogglePin={togglePin}
            onDelete={removeNote}
          />
        </div>
      </div>

      <CreateNoteModal
        isOpen={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
        onSubmit={async (payload) => {
          await addNote(payload);
        }}
      />
    </div>
  );
}
