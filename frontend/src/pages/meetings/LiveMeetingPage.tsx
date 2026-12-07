import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  ExternalLink,
  Info,
  Loader2,
  Mic,
  MonitorSpeaker,
  Pause,
  Play,
  Radio,
  Square,
  XCircle,
} from 'lucide-react';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import { useLiveMeetingCapture } from '../../hooks/useLiveMeetingCapture';
import type { LiveCaptureMode } from '../../types/liveSession';
import { formatTimestamp } from '../../utils/meetingFormat';

export function LiveMeetingPage() {
  useDocumentTitle('Live Meeting');
  const navigate = useNavigate();
  const transcriptEndRef = useRef<HTMLDivElement | null>(null);

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [selectedMode, setSelectedMode] = useState<LiveCaptureMode>('microphone');
  const [validationError, setValidationError] = useState<string | null>(null);

  const live = useLiveMeetingCapture();

  const isSessionRunning =
    live.state === 'connecting' ||
    live.state === 'live' ||
    live.state === 'paused' ||
    live.state === 'disconnected' ||
    live.state === 'finalizing';

  useEffect(() => {
    transcriptEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [live.segments.length]);

  const handleStart = async (event: React.FormEvent) => {
    event.preventDefault();
    setValidationError(null);

    const trimmedTitle = title.trim();
    if (!trimmedTitle) {
      setValidationError('Please enter a meeting title before starting.');
      return;
    }
    if (trimmedTitle.length > 255) {
      setValidationError('Meeting title must be 255 characters or fewer.');
      return;
    }
    if (description.trim().length > 2000) {
      setValidationError('Description must be 2000 characters or fewer.');
      return;
    }

    await live.startSession({
      title: trimmedTitle,
      description,
      captureMode: selectedMode,
    });
  };

  const handleStartAnother = () => {
    live.resetSession();
    setTitle('');
    setDescription('');
    setValidationError(null);
  };

  const activeError = validationError || live.error;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <Link
            to="/meetings"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 transition-colors hover:text-slate-800"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Meetings
          </Link>
          <div className="mt-1.5 flex items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              Live Meeting Capture
            </h1>
            {live.state === 'live' && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-semibold text-rose-700 ring-1 ring-inset ring-rose-200">
                <span className="h-2 w-2 animate-pulse rounded-full bg-rose-600" />
                LIVE
              </span>
            )}
            {live.state === 'paused' && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800 ring-1 ring-inset ring-amber-200">
                PAUSED
              </span>
            )}
            {live.state === 'disconnected' && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-semibold text-rose-700 ring-1 ring-inset ring-rose-200">
                CONNECTION LOST
              </span>
            )}
            {live.state === 'completed' && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 ring-1 ring-inset ring-emerald-200">
                SAVED
              </span>
            )}
          </div>
          <p className="mt-1 text-sm text-slate-600">
            Capture live microphone or browser-tab meeting audio with incremental local Faster-Whisper transcription.
          </p>
        </div>

        {(isSessionRunning || live.state === 'completed') && (
          <div className="rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-right shadow-2xs">
            <span className="block text-[11px] font-medium uppercase tracking-wide text-slate-400">
              Duration
            </span>
            <span className="font-mono text-lg font-semibold text-slate-900 tabular-nums">
              {formatTimestamp(live.durationSeconds)}
            </span>
          </div>
        )}
      </div>

      {!live.isSupported && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900"
        >
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <p className="font-medium">Live capture is not supported in this browser.</p>
            <p className="mt-1 text-xs text-amber-800">
              Please use a modern Chrome or Edge browser on localhost or HTTPS, or use Upload / Record Meeting on the Meetings page.
            </p>
          </div>
        </div>
      )}

      {activeError && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{activeError}</span>
        </div>
      )}

      {live.notice && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-sky-800"
        >
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-600" />
          <span>{live.notice}</span>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Column: Setup & Controls */}
        <div className="space-y-5 lg:col-span-5">
          <form
            onSubmit={handleStart}
            className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
          >
            <div>
              <label
                htmlFor="live-meeting-title"
                className="block text-sm font-medium text-slate-700"
              >
                Meeting title <span className="text-rose-500">*</span>
              </label>
              <input
                id="live-meeting-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                disabled={isSessionRunning || live.state === 'completed'}
                maxLength={255}
                required
                placeholder="e.g., Weekly Product Standup"
                className="mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm text-slate-900 placeholder-slate-400 shadow-2xs focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none disabled:bg-slate-100"
              />
            </div>

            <div>
              <label
                htmlFor="live-meeting-description"
                className="block text-sm font-medium text-slate-700"
              >
                Description{' '}
                <span className="text-xs font-normal text-slate-400">(optional)</span>
              </label>
              <textarea
                id="live-meeting-description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                disabled={isSessionRunning || live.state === 'completed'}
                maxLength={2000}
                rows={2}
                placeholder="Agenda, participants, or context..."
                className="mt-1.5 block w-full resize-none rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm text-slate-900 placeholder-slate-400 shadow-2xs focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none disabled:bg-slate-100"
              />
            </div>

            {/* Capture Mode Selector */}
            <div>
              <span className="block text-sm font-medium text-slate-700">
                Audio capture source
              </span>
              <div className="mt-2 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                <button
                  type="button"
                  disabled={isSessionRunning || live.state === 'completed'}
                  onClick={() => setSelectedMode('microphone')}
                  className={`flex flex-col items-start rounded-xl border p-3 text-left transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${
                    selectedMode === 'microphone'
                      ? 'border-indigo-500 bg-indigo-50/70 ring-1 ring-indigo-500'
                      : 'border-slate-200 bg-white hover:bg-slate-50'
                  }`}
                >
                  <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                    <Mic className="h-4 w-4 text-rose-600" />
                    Microphone
                  </div>
                  <span className="mt-1 text-xs text-slate-500">
                    Capture your local mic directly in MeetMind.
                  </span>
                </button>

                <button
                  type="button"
                  disabled={
                    isSessionRunning ||
                    live.state === 'completed' ||
                    !live.isTabSupported
                  }
                  onClick={() => setSelectedMode('tab_audio')}
                  className={`flex flex-col items-start rounded-xl border p-3 text-left transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${
                    selectedMode === 'tab_audio'
                      ? 'border-indigo-500 bg-indigo-50/70 ring-1 ring-indigo-500'
                      : 'border-slate-200 bg-white hover:bg-slate-50'
                  }`}
                >
                  <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                    <MonitorSpeaker className="h-4 w-4 text-indigo-600" />
                    Meeting Tab
                  </div>
                  <span className="mt-1 text-xs text-slate-500">
                    Share a Chrome/Edge Google Meet, Zoom, or Teams tab.
                  </span>
                </button>
              </div>

              {selectedMode === 'tab_audio' && (
                <div className="mt-2.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5 text-xs text-slate-600">
                  When prompted by Chrome or Edge, choose your meeting browser tab and enable{' '}
                  <span className="font-semibold text-slate-800">Share tab audio</span>.
                  Your microphone will also be mixed in if permitted. Tab audio availability depends on your browser and OS.
                </div>
              )}
            </div>

            {/* Session Action Controls */}
            <div className="border-t border-slate-100 pt-4">
              {live.state === 'idle' && (
                <button
                  type="submit"
                  disabled={!live.isSupported}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-rose-600 px-4 py-2.5 text-sm font-medium text-white shadow-xs transition-colors hover:bg-rose-700 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  <Radio className="h-4 w-4" />
                  {selectedMode === 'tab_audio'
                    ? 'Share Meeting Tab & Start'
                    : 'Start Live Session'}
                </button>
              )}

              {live.state === 'connecting' && (
                <button
                  type="button"
                  disabled
                  className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-slate-800 px-4 py-2.5 text-sm font-medium text-white opacity-80"
                >
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Connecting live audio stream...
                </button>
              )}

              {(live.state === 'live' ||
                live.state === 'paused' ||
                live.state === 'disconnected') && (
                <div className="space-y-2.5">
                  <div className="flex gap-2.5">
                    {live.state === 'live' && (
                      <button
                        type="button"
                        onClick={live.pauseSession}
                        className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-50"
                      >
                        <Pause className="h-4 w-4" />
                        Pause
                      </button>
                    )}
                    {live.state === 'paused' && (
                      <button
                        type="button"
                        onClick={live.resumeSession}
                        className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white transition-colors hover:bg-indigo-700"
                      >
                        <Play className="h-4 w-4" />
                        Resume
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => void live.stopAndFinalize()}
                      className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-sm font-medium text-white transition-colors hover:bg-slate-800"
                    >
                      <Square className="h-4 w-4" />
                      Stop &amp; Finalize
                    </button>
                  </div>
                  <button
                    type="button"
                    onClick={() => void live.cancelSession()}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-rose-200 bg-white px-3.5 py-2 text-xs font-medium text-rose-700 transition-colors hover:bg-rose-50"
                  >
                    <XCircle className="h-3.5 w-3.5" />
                    Discard Session
                  </button>
                </div>
              )}

              {live.state === 'finalizing' && (
                <button
                  type="button"
                  disabled
                  className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white opacity-80"
                >
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Finalizing WAV &amp; saving meeting...
                </button>
              )}

              {live.state === 'completed' && live.finalizedResult && (
                <div className="space-y-3">
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-900">
                    <div className="flex items-center gap-2 font-semibold">
                      <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                      Meeting saved successfully
                    </div>
                    <p className="mt-1 text-emerald-800">
                      {live.finalizedResult.message}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      navigate(`/meetings/${live.finalizedResult!.meeting.id}`)
                    }
                    className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white shadow-xs transition-colors hover:bg-indigo-700"
                  >
                    <ExternalLink className="h-4 w-4" />
                    View Saved Meeting
                  </button>
                  <button
                    type="button"
                    onClick={handleStartAnother}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-50"
                  >
                    Start Another Live Meeting
                  </button>
                </div>
              )}
            </div>
          </form>
        </div>

        {/* Right Column: Live Transcript Feed */}
        <div className="flex flex-col rounded-2xl border border-slate-200 bg-white shadow-xs lg:col-span-7">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Live Transcript
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">
                Incremental local Faster-Whisper transcription updates every few seconds.
              </p>
            </div>
            {live.language && (
              <span className="rounded-md bg-slate-100 px-2.5 py-1 text-xs font-medium uppercase text-slate-700">
                {live.language}
              </span>
            )}
          </div>

          <div className="min-h-[360px] max-h-[540px] flex-1 space-y-3 overflow-y-auto p-5">
            {live.segments.length === 0 ? (
              <div className="flex h-full min-h-[300px] flex-col items-center justify-center text-center">
                <Radio
                  className={`h-8 w-8 ${
                    live.state === 'live'
                      ? 'animate-pulse text-rose-500'
                      : 'text-slate-300'
                  }`}
                />
                <p className="mt-3 text-sm font-medium text-slate-700">
                  {live.state === 'live'
                    ? 'Listening for speech...'
                    : live.state === 'completed'
                      ? 'No speech was detected in this session.'
                      : 'Transcript segments will appear here once the live session starts.'}
                </p>
                <p className="mt-1 max-w-sm text-xs text-slate-500">
                  Post-meeting AI summary, action items, decisions, and ChromaDB indexing run automatically after you stop and finalize.
                </p>
              </div>
            ) : (
              live.segments.map((segment) => (
                <div
                  key={`${segment.id}-${segment.start}`}
                  className="flex gap-3 rounded-xl border border-slate-100 bg-slate-50/70 px-3.5 py-2.5"
                >
                  <span className="shrink-0 font-mono text-xs font-medium text-indigo-600 tabular-nums">
                    {formatTimestamp(segment.start)}
                  </span>
                  <p className="text-sm leading-relaxed text-slate-800">
                    {segment.text}
                  </p>
                </div>
              ))
            )}
            <div ref={transcriptEndRef} />
          </div>
        </div>
      </div>
    </div>
  );
}
