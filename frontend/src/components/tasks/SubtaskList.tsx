import { useState } from 'react';
import { Check, Plus, Trash2 } from 'lucide-react';
import type { Subtask } from '../../types/task';

interface SubtaskListProps {
  taskId: number;
  subtasks: Subtask[];
  onAdd: (taskId: number, title: string) => Promise<void>;
  onToggle: (taskId: number, subtaskId: number, isCompleted: boolean) => Promise<void>;
  onDelete: (taskId: number, subtaskId: number) => Promise<void>;
}

export function SubtaskList({
  taskId,
  subtasks,
  onAdd,
  onToggle,
  onDelete,
}: SubtaskListProps) {
  const [newTitle, setNewTitle] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const completedCount = subtasks.filter((s) => s.is_completed).length;
  const progress =
    subtasks.length > 0 ? Math.round((completedCount / subtasks.length) * 100) : 0;

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = newTitle.trim();
    if (!trimmed || isSubmitting) return;
    setIsSubmitting(true);
    try {
      await onAdd(taskId, trimmed);
      setNewTitle('');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Subtasks ({completedCount}/{subtasks.length})
        </span>
        {subtasks.length > 0 && (
          <span className="text-xs font-medium text-indigo-600">{progress}%</span>
        )}
      </div>

      {subtasks.length > 0 && (
        <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
          <div
            className="h-full rounded-full bg-indigo-600 transition-all duration-300"
            style={{ width: `${progress}%` }}
          />
        </div>
      )}

      <ul className="space-y-1.5">
        {subtasks.map((sub) => (
          <li
            key={sub.id}
            className="flex items-center justify-between gap-2 rounded-lg border border-slate-200/80 bg-slate-50/60 px-3 py-2"
          >
            <button
              type="button"
              onClick={() => void onToggle(taskId, sub.id, !sub.is_completed)}
              className="flex flex-1 items-center gap-2.5 text-left"
            >
              <span
                className={`flex h-4 w-4 shrink-0 items-center justify-center rounded border transition-colors ${
                  sub.is_completed
                    ? 'border-indigo-600 bg-indigo-600 text-white'
                    : 'border-slate-300 bg-white'
                }`}
              >
                {sub.is_completed && <Check className="h-3 w-3" />}
              </span>
              <span
                className={`text-sm ${
                  sub.is_completed ? 'text-slate-400 line-through' : 'text-slate-800'
                }`}
              >
                {sub.title}
              </span>
            </button>
            <button
              type="button"
              onClick={() => void onDelete(taskId, sub.id)}
              className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
              aria-label={`Delete subtask ${sub.title}`}
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </li>
        ))}
      </ul>

      <form onSubmit={(e) => void handleAdd(e)} className="flex gap-2">
        <input
          type="text"
          value={newTitle}
          onChange={(e) => setNewTitle(e.target.value)}
          placeholder="Add a subtask..."
          className="flex-1 rounded-lg border border-slate-200 px-3 py-1.5 text-sm text-slate-800 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={!newTitle.trim() || isSubmitting}
          className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
        >
          <Plus className="h-3.5 w-3.5" />
          Add
        </button>
      </form>
    </div>
  );
}
