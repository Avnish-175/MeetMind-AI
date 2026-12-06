import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  Bot,
  Calendar,
  CheckSquare,
  Clock,
  Loader2,
  Plus,
  RefreshCw,
  Sparkles,
  Video,
} from 'lucide-react';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import { fetchCalendarEvents } from '../../services/calendarApi';
import { fetchMeetings } from '../../services/meetingApi';
import { fetchTasks } from '../../services/taskApi';
import { useAuthStore } from '../../store/useAuthStore';
import type { CalendarEventRecord } from '../../types/calendar';
import type { Meeting } from '../../types/meeting';
import type { Task, TaskSummaryCounts } from '../../types/task';
import {
  formatDuration,
  formatMeetingDate,
  getPreferredTimeZone,
  getStatusBadgeInfo,
} from '../../utils/meetingFormat';

function formatHoursTranscribed(totalSeconds: number): string {
  if (totalSeconds <= 0) return '0.0h';
  const hours = totalSeconds / 3600;
  if (hours < 0.1) {
    const mins = Math.max(1, Math.round(totalSeconds / 60));
    return `${mins}m`;
  }
  return `${hours.toFixed(1)}h`;
}

function formatEventTimeRange(event: CalendarEventRecord): string {
  const start = new Date(event.start_datetime);
  const end = new Date(event.end_datetime);
  if (Number.isNaN(start.getTime())) return 'Scheduled';

  const timeZone = getPreferredTimeZone();
  const tzOpt = timeZone ? { timeZone } : {};

  let datePart: string;
  let timeFmt: Intl.DateTimeFormat;
  try {
    datePart = new Intl.DateTimeFormat(undefined, {
      month: 'short',
      day: 'numeric',
      ...tzOpt,
    }).format(start);
    timeFmt = new Intl.DateTimeFormat(undefined, {
      hour: 'numeric',
      minute: '2-digit',
      ...tzOpt,
    });
  } catch {
    datePart = new Intl.DateTimeFormat(undefined, {
      month: 'short',
      day: 'numeric',
    }).format(start);
    timeFmt = new Intl.DateTimeFormat(undefined, {
      hour: 'numeric',
      minute: '2-digit',
    });
  }

  if (event.all_day) {
    return `${datePart} • All day`;
  }

  const startTime = timeFmt.format(start);
  const endTime = Number.isNaN(end.getTime()) ? '' : ` – ${timeFmt.format(end)}`;
  return `${datePart}, ${startTime}${endTime}`;
}

function getPriorityBadgeClass(priority: Task['priority']): string {
  switch (priority) {
    case 'Urgent':
      return 'bg-rose-50 text-rose-700 ring-1 ring-inset ring-rose-200';
    case 'High':
      return 'bg-amber-50 text-amber-700 ring-1 ring-inset ring-amber-200';
    case 'Medium':
      return 'bg-indigo-50 text-indigo-700 ring-1 ring-inset ring-indigo-200';
    default:
      return 'bg-slate-100 text-slate-700 ring-1 ring-inset ring-slate-200';
  }
}

export function DashboardPage() {
  useDocumentTitle('Dashboard');
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);

  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [totalMeetings, setTotalMeetings] = useState(0);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [taskCounts, setTaskCounts] = useState<TaskSummaryCounts>({
    total: 0,
    todo: 0,
    in_progress: 0,
    completed: 0,
    overdue: 0,
  });
  const [upcomingEvents, setUpcomingEvents] = useState<CalendarEventRecord[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(async (refresh = false) => {
    if (refresh) {
      setIsRefreshing(true);
    } else {
      setIsLoading(true);
    }
    setError(null);

    try {
      const nowIso = new Date().toISOString();
      const [meetingsRes, tasksRes, eventsRes] = await Promise.all([
        fetchMeetings(),
        fetchTasks({ limit: 50, sort_by: 'due_date', sort_order: 'asc' }),
        fetchCalendarEvents({ start_from: nowIso }),
      ]);

      setMeetings(meetingsRes.items);
      setTotalMeetings(meetingsRes.total);
      setTasks(tasksRes.items);
      setTaskCounts(tasksRes.counts);
      setUpcomingEvents(eventsRes.items.slice(0, 5));
    } catch {
      setError('Unable to load workspace overview. Please check your connection and try again.');
    } finally {
      setIsLoading(false);
      setIsRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadDashboard(false);
  }, [loadDashboard]);

  const stats = useMemo(() => {
    const transcribedMeetings = meetings.filter(
      (m) => m.processing_status === 'transcribed' || m.processing_status === 'completed'
    );
    const analyzedMeetings = meetings.filter(
      (m) => m.processing_status === 'completed'
    );
    const totalTranscribedSeconds = transcribedMeetings.reduce(
      (acc, m) => acc + (m.duration_seconds ?? 0),
      0
    );
    const openTasksCount = taskCounts.todo + taskCounts.in_progress;

    return [
      {
        label: 'Total Meetings',
        value: String(totalMeetings),
        change: `${transcribedMeetings.length} transcribed`,
        icon: Video,
      },
      {
        label: 'Open Tasks',
        value: String(openTasksCount),
        change:
          taskCounts.overdue > 0
            ? `${taskCounts.overdue} overdue`
            : `${taskCounts.completed} completed`,
        icon: CheckSquare,
      },
      {
        label: 'Hours Transcribed',
        value: formatHoursTranscribed(totalTranscribedSeconds),
        change: 'Local-first storage',
        icon: Clock,
      },
      {
        label: 'AI Summaries Ready',
        value: String(analyzedMeetings.length),
        change: '100% processed locally',
        icon: Sparkles,
      },
    ];
  }, [meetings, totalMeetings, taskCounts]);

  const recentMeetings = useMemo(() => meetings.slice(0, 5), [meetings]);

  const openTasks = useMemo(
    () => tasks.filter((t) => t.status !== 'Completed').slice(0, 5),
    [tasks]
  );

  return (
    <div className="space-y-8">
      {/* Welcome Heading & Quick Actions */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            {user?.full_name ? `Welcome back, ${user.full_name.split(' ')[0]}` : 'Welcome back to MeetMind AI'}
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Understand. Organize. Act. Here is a live snapshot of your workspace.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => void loadDashboard(true)}
            disabled={isLoading || isRefreshing}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 shadow-xs transition-colors hover:bg-slate-50 disabled:opacity-50"
            title="Refresh dashboard"
          >
            <RefreshCw className={`h-4 w-4 ${isRefreshing ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <button
            type="button"
            onClick={() => navigate('/meetings')}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-xs transition-colors hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            New Meeting
          </button>
          <button
            type="button"
            onClick={() => navigate('/chat')}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 shadow-xs transition-colors hover:bg-slate-50"
          >
            <Bot className="h-4 w-4 text-indigo-600" />
            Ask AI Assistant
          </button>
        </div>
      </div>

      {/* Error State */}
      {error && (
        <div className="flex flex-col gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2.5">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => void loadDashboard(false)}
            className="w-fit rounded-lg bg-white px-3 py-1.5 text-xs font-medium text-rose-700 ring-1 ring-rose-200 hover:bg-rose-100"
          >
            Retry
          </button>
        </div>
      )}

      {/* Overview Statistic Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((stat) => {
          const Icon = stat.icon;
          return (
            <div
              key={stat.label}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-slate-600">{stat.label}</span>
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              {isLoading ? (
                <div className="mt-3 flex items-center gap-2 text-slate-400">
                  <Loader2 className="h-5 w-5 animate-spin" />
                  <span className="text-sm">Loading...</span>
                </div>
              ) : (
                <>
                  <p className="mt-3 text-2xl font-semibold text-slate-900">{stat.value}</p>
                  <p className="mt-1 text-xs text-slate-500">{stat.change}</p>
                </>
              )}
            </div>
          );
        })}
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Recent Meetings (2 columns wide on lg) */}
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Recent Meetings</h2>
            <button
              type="button"
              onClick={() => navigate('/meetings')}
              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700"
            >
              View all <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          {isLoading ? (
            <div className="flex items-center justify-center py-10 text-sm text-slate-500">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-indigo-600" />
              Loading meetings...
            </div>
          ) : recentMeetings.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50/70 p-8 text-center">
              <Video className="mx-auto h-8 w-8 text-slate-400" />
              <p className="mt-2 text-sm font-medium text-slate-900">No meetings uploaded yet</p>
              <p className="mt-1 text-xs text-slate-500">
                Upload an audio or video recording to transcribe and analyze it locally.
              </p>
              <button
                type="button"
                onClick={() => navigate('/meetings')}
                className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-700"
              >
                <Plus className="h-3.5 w-3.5" />
                Upload Meeting
              </button>
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {recentMeetings.map((meeting) => {
                const statusBadge = getStatusBadgeInfo(meeting.processing_status);
                return (
                  <button
                    key={meeting.id}
                    type="button"
                    onClick={() => navigate(`/meetings/${meeting.id}`)}
                    className="flex w-full flex-col gap-2 py-3.5 text-left transition-colors first:pt-0 last:pb-0 hover:bg-slate-50/70 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-900">{meeting.title}</p>
                      <div className="mt-1 flex flex-wrap items-center gap-2.5 text-xs text-slate-500">
                        <span>{formatMeetingDate(meeting.created_at)}</span>
                        <span>•</span>
                        <span>{formatDuration(meeting.duration_seconds)}</span>
                        <span>•</span>
                        <span className="capitalize">{meeting.media_type}</span>
                      </div>
                    </div>
                    <span
                      className={`inline-flex w-fit shrink-0 items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${statusBadge.className}`}
                    >
                      {statusBadge.label}
                    </span>
                  </button>
                );
              })}
            </div>
          )}
        </section>

        {/* Upcoming Events */}
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Upcoming Events</h2>
            <button
              type="button"
              onClick={() => navigate('/calendar')}
              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700"
            >
              Calendar <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          {isLoading ? (
            <div className="flex items-center justify-center py-10 text-sm text-slate-500">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-indigo-600" />
              Loading events...
            </div>
          ) : upcomingEvents.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50/70 p-6 text-center">
              <Calendar className="mx-auto h-7 w-7 text-slate-400" />
              <p className="mt-2 text-sm font-medium text-slate-900">No upcoming events</p>
              <p className="mt-1 text-xs text-slate-500">
                Schedule events from your calendar, meetings, or tasks.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {upcomingEvents.map((event) => (
                <button
                  key={event.id}
                  type="button"
                  onClick={() => navigate('/calendar')}
                  className="w-full rounded-lg border border-slate-100 bg-slate-50/70 p-3.5 text-left transition-colors hover:border-indigo-200 hover:bg-indigo-50/30"
                >
                  <div className="flex items-start gap-3">
                    <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-indigo-100 text-indigo-600">
                      <Calendar className="h-4 w-4" />
                    </div>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-900">{event.title}</p>
                      <p className="mt-0.5 text-xs text-slate-600">
                        {formatEventTimeRange(event)}
                      </p>
                      <p className="mt-1 text-[11px] text-slate-500">
                        {event.event_type}
                        {event.location ? ` • ${event.location}` : ''}
                      </p>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Upcoming Tasks */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-900">Upcoming Tasks</h2>
          <button
            type="button"
            onClick={() => navigate('/tasks')}
            className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700"
          >
            View tasks <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>

        {isLoading ? (
          <div className="flex items-center justify-center py-8 text-sm text-slate-500">
            <Loader2 className="mr-2 h-4 w-4 animate-spin text-indigo-600" />
            Loading tasks...
          </div>
        ) : openTasks.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50/70 p-6 text-center">
            <CheckSquare className="mx-auto h-7 w-7 text-slate-400" />
            <p className="mt-2 text-sm font-medium text-slate-900">All caught up!</p>
            <p className="mt-1 text-xs text-slate-500">
              No pending tasks. Create a task or convert action items from a meeting.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {openTasks.map((task) => (
              <button
                key={task.id}
                type="button"
                onClick={() => navigate('/tasks')}
                className="flex w-full flex-col gap-2 py-3 text-left transition-colors first:pt-0 last:pb-0 hover:bg-slate-50/70 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex items-start gap-3 min-w-0">
                  <CheckSquare className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-900">{task.title}</p>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {task.meeting_title
                        ? `From: ${task.meeting_title}`
                        : `Source: ${task.source_type}`}
                      {task.due_date
                        ? ` • Due ${new Date(task.due_date).toLocaleDateString()}`
                        : ''}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <span
                    className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${getPriorityBadgeClass(task.priority)}`}
                  >
                    {task.priority}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">
                    {task.status}
                  </span>
                </div>
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
