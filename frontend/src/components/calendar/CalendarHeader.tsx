import { Bell, Plus } from 'lucide-react';

interface CalendarHeaderProps {
  upcomingRemindersCount: number;
  onNewEvent: () => void;
}

export function CalendarHeader({
  upcomingRemindersCount,
  onNewEvent,
}: CalendarHeaderProps) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Calendar
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Schedule meetings, track task deadlines, and manage in-app reminders.
        </p>
      </div>

      <div className="flex items-center gap-3">
        {upcomingRemindersCount > 0 && (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-800">
            <Bell className="h-3.5 w-3.5 text-amber-600" />
            {upcomingRemindersCount} upcoming reminder
            {upcomingRemindersCount === 1 ? '' : 's'}
          </span>
        )}
        <button
          type="button"
          onClick={onNewEvent}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white shadow-xs hover:bg-indigo-700"
        >
          <Plus className="h-4 w-4" />
          New Event
        </button>
      </div>
    </div>
  );
}
