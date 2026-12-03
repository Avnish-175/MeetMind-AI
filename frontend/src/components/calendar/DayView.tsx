import { Calendar } from 'lucide-react';
import type { CalendarEventRecord } from '../../types/calendar';
import { CalendarEventCard } from './CalendarEventCard';

interface DayViewProps {
  currentDate: Date;
  events: CalendarEventRecord[];
  onSelectEvent: (event: CalendarEventRecord) => void;
}

export function DayView({ currentDate, events, onSelectEvent }: DayViewProps) {
  const dayStart = new Date(
    currentDate.getFullYear(),
    currentDate.getMonth(),
    currentDate.getDate(),
    0,
    0,
    0
  );
  const dayEnd = new Date(
    currentDate.getFullYear(),
    currentDate.getMonth(),
    currentDate.getDate(),
    23,
    59,
    59
  );

  const dayEvents = events.filter((ev) => {
    const s = new Date(ev.start_datetime);
    const e = new Date(ev.end_datetime);
    return s <= dayEnd && e >= dayStart;
  });

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <h3 className="text-sm font-semibold text-slate-900">
        Schedule for{' '}
        {currentDate.toLocaleDateString(undefined, {
          weekday: 'long',
          month: 'long',
          day: 'numeric',
        })}
      </h3>

      {dayEvents.length === 0 ? (
        <div className="mt-6 flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50/50 py-12 text-center">
          <Calendar className="h-8 w-8 text-slate-400" />
          <p className="mt-2 text-sm font-medium text-slate-700">
            No events scheduled for this day
          </p>
        </div>
      ) : (
        <div className="mt-4 space-y-3">
          {dayEvents.map((ev) => (
            <CalendarEventCard
              key={ev.id}
              event={ev}
              onClick={onSelectEvent}
            />
          ))}
        </div>
      )}
    </div>
  );
}
