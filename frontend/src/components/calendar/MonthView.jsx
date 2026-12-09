import { CalendarEventCard } from './CalendarEventCard';

function isSameDay(a, b) {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

export function MonthView({
  currentDate,
  events,
  onSelectEvent,
  onSelectDay,
}) {
  const year = currentDate.getFullYear();
  const month = currentDate.getMonth();
  const firstOfMonth = new Date(year, month, 1);
  const startDay = new Date(firstOfMonth);
  startDay.setDate(firstOfMonth.getDate() - firstOfMonth.getDay());

  const cells = [];
  for (let i = 0; i < 42; i++) {
    const d = new Date(startDay);
    d.setDate(startDay.getDate() + i);
    cells.push(d);
  }

  const today = new Date();
  const weekdays = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
      <div className="grid grid-cols-7 border-b border-slate-200 bg-slate-50">
        {weekdays.map((day) => (
          <div
            key={day}
            className="px-2 py-2.5 text-center text-xs font-semibold uppercase tracking-wide text-slate-500"
          >
            {day}
          </div>
        ))}
      </div>

      <div className="grid grid-cols-7 divide-x divide-y divide-slate-200">
        {cells.map((cellDate, idx) => {
          const inMonth = cellDate.getMonth() === month;
          const isToday = isSameDay(cellDate, today);
          const dayStart = new Date(
            cellDate.getFullYear(),
            cellDate.getMonth(),
            cellDate.getDate(),
            0,
            0,
            0
          );
          const dayEnd = new Date(
            cellDate.getFullYear(),
            cellDate.getMonth(),
            cellDate.getDate(),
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
            <div
              key={idx}
              onClick={() => onSelectDay(cellDate)}
              className={`min-h-[82px] xl:min-h-[100px] cursor-pointer p-1.5 transition-colors ${
                isToday
                  ? 'bg-indigo-50/35 ring-1 ring-inset ring-indigo-200/80 hover:bg-indigo-50/50'
                  : inMonth
                    ? 'bg-white hover:bg-slate-50/80'
                    : 'bg-slate-50/60 text-slate-400 hover:bg-slate-100/60'
              }`}
            >
              <div className="flex items-center justify-between">
                <span
                  className={`inline-flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold tabular-nums ${
                    isToday
                      ? 'bg-indigo-600 text-white shadow-2xs'
                      : inMonth
                        ? 'text-slate-800'
                        : 'text-slate-400'
                  }`}
                >
                  {cellDate.getDate()}
                </span>
                {dayEvents.length > 0 && (
                  <span className="text-[10px] font-medium tabular-nums text-slate-400">
                    {dayEvents.length}
                  </span>
                )}
              </div>

              <div className="mt-1.5 space-y-1">
                {dayEvents.slice(0, 3).map((ev) => (
                  <CalendarEventCard
                    key={ev.id}
                    event={ev}
                    compact
                    onClick={onSelectEvent}
                  />
                ))}
                {dayEvents.length > 3 && (
                  <p className="px-1 text-[10px] font-medium text-slate-500">
                    +{dayEvents.length - 3} more
                  </p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
