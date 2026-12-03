import { ChevronLeft, ChevronRight } from 'lucide-react';
import type { CalendarViewMode } from '../../store/useCalendarStore';

interface CalendarToolbarProps {
  currentDate: Date;
  viewMode: CalendarViewMode;
  onPrev: () => void;
  onNext: () => void;
  onToday: () => void;
  onViewChange: (mode: CalendarViewMode) => void;
}

export function CalendarToolbar({
  currentDate,
  viewMode,
  onPrev,
  onNext,
  onToday,
  onViewChange,
}: CalendarToolbarProps) {
  const title =
    viewMode === 'day'
      ? currentDate.toLocaleDateString(undefined, {
          weekday: 'long',
          month: 'long',
          day: 'numeric',
          year: 'numeric',
        })
      : currentDate.toLocaleDateString(undefined, {
          month: 'long',
          year: 'numeric',
        });

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={onToday}
          className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          Today
        </button>
        <div className="flex items-center rounded-lg border border-slate-200">
          <button
            type="button"
            onClick={onPrev}
            className="p-1.5 text-slate-600 hover:bg-slate-50"
            aria-label="Previous period"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={onNext}
            className="border-l border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50"
            aria-label="Next period"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
        <h2 className="ml-2 text-base font-semibold text-slate-900">{title}</h2>
      </div>

      <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-1">
        {(['month', 'week', 'day'] as CalendarViewMode[]).map((mode) => (
          <button
            key={mode}
            type="button"
            onClick={() => onViewChange(mode)}
            className={`rounded-md px-3 py-1 text-xs font-medium capitalize transition-colors ${
              viewMode === mode
                ? 'bg-white text-indigo-700 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            {mode}
          </button>
        ))}
      </div>
    </div>
  );
}
