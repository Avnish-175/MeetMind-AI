import { useEffect, useMemo, useState } from 'react';
import { Bell } from 'lucide-react';
import { CalendarHeader } from '../../components/calendar/CalendarHeader';
import { CalendarToolbar } from '../../components/calendar/CalendarToolbar';
import { CreateEventModal } from '../../components/calendar/CreateEventModal';
import { DayView } from '../../components/calendar/DayView';
import { EditEventModal } from '../../components/calendar/EditEventModal';
import { MonthView } from '../../components/calendar/MonthView';
import { WeekView } from '../../components/calendar/WeekView';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import { useCalendarStore } from '../../store/useCalendarStore';
import type { CreateCalendarEventPayload } from '../../types/calendar';

export function CalendarPage() {
  useDocumentTitle('Calendar');

  const {
    events,
    viewMode,
    currentDate,
    selectedEvent,
    isLoading,
    error,
    setViewMode,
    setCurrentDate,
    selectEvent,
    loadEvents,
    addEvent,
    editEvent,
    removeEvent,
    clearError,
  } = useCalendarStore();

  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [createInitials, setCreateInitials] = useState<
    Partial<CreateCalendarEventPayload> | undefined
  >(undefined);

  useEffect(() => {
    const start = new Date(
      currentDate.getFullYear(),
      currentDate.getMonth() - 1,
      1
    );
    const end = new Date(
      currentDate.getFullYear(),
      currentDate.getMonth() + 2,
      0,
      23,
      59,
      59
    );
    void loadEvents({
      start_from: start.toISOString(),
      end_to: end.toISOString(),
    });
  }, [currentDate, loadEvents]);

  const upcomingReminders = useMemo(() => {
    const now = Date.now();
    const horizon = now + 7 * 24 * 60 * 60 * 1000;
    return events.filter((ev) => {
      if (!ev.reminder_at) return false;
      const remTime = new Date(ev.reminder_at).getTime();
      const startTime = new Date(ev.start_datetime).getTime();
      return startTime >= now && remTime <= horizon;
    });
  }, [events]);

  const handleNavigate = (dir: -1 | 1) => {
    const next = new Date(currentDate);
    if (viewMode === 'month') {
      next.setMonth(next.getMonth() + dir);
    } else if (viewMode === 'week') {
      next.setDate(next.getDate() + dir * 7);
    } else {
      next.setDate(next.getDate() + dir);
    }
    setCurrentDate(next);
  };

  const handleSelectDay = (day: Date) => {
    const start = new Date(day.getFullYear(), day.getMonth(), day.getDate(), 9, 0);
    const end = new Date(day.getFullYear(), day.getMonth(), day.getDate(), 10, 0);
    setCreateInitials({
      start_datetime: start.toISOString(),
      end_datetime: end.toISOString(),
    });
    setIsCreateOpen(true);
  };

  return (
    <div className="space-y-6">
      <CalendarHeader
        upcomingRemindersCount={upcomingReminders.length}
        onNewEvent={() => {
          setCreateInitials(undefined);
          setIsCreateOpen(true);
        }}
      />

      {upcomingReminders.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-amber-800">
            <Bell className="h-4 w-4 text-amber-600" />
            Upcoming In-App Reminders
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            {upcomingReminders.slice(0, 5).map((ev) => (
              <button
                key={ev.id}
                type="button"
                onClick={() => selectEvent(ev)}
                className="rounded-lg border border-amber-200 bg-white px-3 py-1.5 text-left text-xs text-slate-800 hover:bg-amber-50"
              >
                <span className="font-semibold">{ev.title}</span>
                <span className="ml-2 text-slate-500">
                  {new Date(ev.start_datetime).toLocaleString([], {
                    month: 'short',
                    day: 'numeric',
                    hour: '2-digit',
                    minute: '2-digit',
                  })}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}

      <CalendarToolbar
        currentDate={currentDate}
        viewMode={viewMode}
        onPrev={() => handleNavigate(-1)}
        onNext={() => handleNavigate(1)}
        onToday={() => setCurrentDate(new Date())}
        onViewChange={setViewMode}
      />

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

      {isLoading ? (
        <div className="h-96 animate-pulse rounded-xl border border-slate-200 bg-white" />
      ) : viewMode === 'month' ? (
        <MonthView
          currentDate={currentDate}
          events={events}
          onSelectEvent={selectEvent}
          onSelectDay={handleSelectDay}
        />
      ) : viewMode === 'week' ? (
        <WeekView
          currentDate={currentDate}
          events={events}
          onSelectEvent={selectEvent}
          onSelectDay={handleSelectDay}
        />
      ) : (
        <DayView
          currentDate={currentDate}
          events={events}
          onSelectEvent={selectEvent}
        />
      )}

      <CreateEventModal
        isOpen={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
        initialValues={createInitials}
        onSubmit={async (payload) => {
          await addEvent(payload);
        }}
      />

      <EditEventModal
        event={selectedEvent}
        onClose={() => selectEvent(null)}
        onSubmit={async (id, payload) => {
          await editEvent(id, payload);
        }}
        onDelete={removeEvent}
      />
    </div>
  );
}
