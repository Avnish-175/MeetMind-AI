import { AlertTriangle, Bell, CheckSquare, MapPin, Video } from 'lucide-react';
import type { CalendarEventRecord } from '../../types/calendar';

interface CalendarEventCardProps {
  event: CalendarEventRecord;
  compact?: boolean;
  onClick: (event: CalendarEventRecord) => void;
}

const categoryColors: Record<string, string> = {
  Meeting: 'border-indigo-200 bg-indigo-50 text-indigo-800',
  Task: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  Deadline: 'border-rose-200 bg-rose-50 text-rose-800',
  Reminder: 'border-amber-200 bg-amber-50 text-amber-800',
  Personal: 'border-violet-200 bg-violet-50 text-violet-800',
  General: 'border-slate-200 bg-slate-100 text-slate-800',
};

export function CalendarEventCard({
  event,
  compact = false,
  onClick,
}: CalendarEventCardProps) {
  const colorClass = categoryColors[event.event_type] ?? categoryColors.General;
  const startTime = new Date(event.start_datetime).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  });
  const endTime = new Date(event.end_datetime).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  });

  if (compact) {
    return (
      <button
        type="button"
        onClick={(e) => {
          e.stopPropagation();
          onClick(event);
        }}
        className={`w-full truncate rounded border px-1.5 py-0.5 text-left text-[11px] font-medium transition-opacity hover:opacity-85 ${colorClass}`}
        title={event.title}
      >
        {!event.all_day && <span className="mr-1 opacity-75">{startTime}</span>}
        {event.title}
      </button>
    );
  }

  return (
    <button
      type="button"
      onClick={() => onClick(event)}
      className={`w-full rounded-xl border p-3.5 text-left transition-shadow hover:shadow-xs ${colorClass}`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wide opacity-80">
              {event.event_type}
            </span>
            {event.has_overlap && (
              <span className="inline-flex items-center gap-0.5 rounded bg-white/80 px-1.5 py-0.5 text-[10px] font-medium text-amber-700">
                <AlertTriangle className="h-3 w-3" />
                Overlap
              </span>
            )}
          </div>
          <h4 className="mt-1 truncate text-sm font-semibold">{event.title}</h4>
          <p className="mt-0.5 text-xs opacity-80">
            {event.all_day ? 'All day' : `${startTime} – ${endTime}`}
          </p>
        </div>

        {event.reminder_minutes !== null && (
          <Bell className="h-3.5 w-3.5 shrink-0 opacity-75" />
        )}
      </div>

      {(event.location || event.meeting_title || event.task_title) && (
        <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] opacity-85">
          {event.location && (
            <span className="inline-flex items-center gap-1">
              <MapPin className="h-3 w-3" />
              {event.location}
            </span>
          )}
          {event.meeting_title && (
            <span className="inline-flex items-center gap-1">
              <Video className="h-3 w-3" />
              {event.meeting_title}
            </span>
          )}
          {event.task_title && (
            <span className="inline-flex items-center gap-1">
              <CheckSquare className="h-3 w-3" />
              {event.task_title}
            </span>
          )}
        </div>
      )}
    </button>
  );
}
