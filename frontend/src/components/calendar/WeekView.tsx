import type { CalendarEventRecord } from '../../types/calendar';
import { CalendarEventCard } from './CalendarEventCard';

interface WeekViewProps {
  currentDate: Date;
  events: CalendarEventRecord[];
  onSelectEvent: (event: CalendarEventRecord) => void;
  onSelectDay: (date: Date) => void;
}

export function WeekView({
  currentDate,
  events,
  onSelectEvent,
  onSelectDay,
}: WeekViewProps) {
  const startOfWeek = new Date(currentDate);
  startOfWeek.setDate(currentDate.getDate() - currentDate.getDay());

  const days: Date[] = [];
  for (let i = 0; i < 7; i++) {
    const d = new Date(startOfWeek);
    d.setDate(startOfWeek.getDate() + i);
    days.push(d);
  }

  const today = new Date();

  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-7">
      {days.map((day, idx) => {
        const dayStart = new Date(
          day.getFullYear(),
          day.getMonth(),
          day.getDate(),
          0,
          0,
          0
        );
        const dayEnd = new Date(
          day.getFullYear(),
          day.getMonth(),
          day.getDate(),
          23,
          59,
          59
        );
        const dayEvents = events.filter((ev) => {
          const s = new Date(ev.start_datetime);
          const e = new Date(ev.end_datetime);
          return s <= dayEnd && e >= dayStart;
        });
        const isToday =
          day.getFullYear() === today.getFullYear() &&
          day.getMonth() === today.getMonth() &&
          day.getDate() === today.getDate();

        return (
          <div
            key={idx}
            onClick={() => onSelectDay(day)}
            className="flex min-h-[260px] cursor-pointer flex-col rounded-xl border border-slate-200 bg-white p-3 shadow-xs hover:border-slate-300"
          >
            <div className="flex items-center justify-between border-b border-slate-100 pb-2">
              <span className="text-xs font-medium text-slate-500">
                {day.toLocaleDateString(undefined, { weekday: 'short' })}
              </span>
              <span
                className={`inline-flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold ${
                  isToday ? 'bg-indigo-600 text-white' : 'text-slate-900'
                }`}
              >
                {day.getDate()}
              </span>
            </div>

            <div className="mt-2.5 flex-1 space-y-2">
              {dayEvents.length === 0 ? (
                <p className="text-[11px] text-slate-400">No events</p>
              ) : (
                dayEvents.map((ev) => (
                  <CalendarEventCard
                    key={ev.id}
                    event={ev}
                    compact
                    onClick={onSelectEvent}
                  />
                ))
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
