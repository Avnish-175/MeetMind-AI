import { useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Eye,
  HelpCircle,
  Image as ImageIcon,
  Loader2,
  RefreshCw,
  Sparkles,
  X,
} from 'lucide-react';
import { fetchVideoFrameImageBlobUrl } from '../../services/meetingApi';
import type {
  Meeting,
  MeetingVisualAnalysisResponse,
  VisualObservation,
} from '../../types/meeting';
import { formatMeetingDate, formatTimestamp } from '../../utils/meetingFormat';

interface VisualUnderstandingSectionProps {
  meeting: Meeting;
  visualAnalysisData: MeetingVisualAnalysisResponse | null;
  hasExtractedFrames: boolean;
  isLoading: boolean;
  isStarting: boolean;
  error: string | null;
  onTriggerVisualAnalysis: () => void;
}

const EMPTY_OBSERVATIONS: VisualObservation[] = [];

function getVisualStatusBadge(status: string) {
  switch (status) {
    case 'completed':
      return {
        label: 'Visual Analysis Ready',
        classes: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
      };
    case 'processing':
    case 'pending':
      return {
        label: 'Analyzing Frames...',
        classes: 'bg-amber-50 text-amber-700 ring-amber-600/20',
      };
    case 'failed':
      return {
        label: 'Analysis Failed',
        classes: 'bg-rose-50 text-rose-700 ring-rose-600/20',
      };
    default:
      return {
        label: 'Not Analyzed',
        classes: 'bg-slate-100 text-slate-700 ring-slate-600/15',
      };
  }
}

export function VisualUnderstandingSection({
  meeting,
  visualAnalysisData,
  hasExtractedFrames,
  isLoading,
  isStarting,
  error,
  onTriggerVisualAnalysis,
}: VisualUnderstandingSectionProps) {
  const [thumbUrls, setThumbUrls] = useState<Record<number, string>>({});
  const [previewObs, setPreviewObs] = useState<VisualObservation | null>(null);

  const status =
    visualAnalysisData?.visual_analysis_status ??
    meeting.visual_analysis_status ??
    'not_started';
  const statusError =
    error ??
    visualAnalysisData?.visual_analysis_error ??
    meeting.visual_analysis_error ??
    null;
  const totalFrames =
    visualAnalysisData?.visual_frames_total ?? meeting.visual_frames_total ?? 0;
  const processedFrames =
    visualAnalysisData?.visual_frames_processed ??
    meeting.visual_frames_processed ??
    0;

  const observations = useMemo(
    () => visualAnalysisData?.observations ?? EMPTY_OBSERVATIONS,
    [visualAnalysisData?.observations]
  );

  const isAnalyzing = isStarting || status === 'pending' || status === 'processing';
  const badge = getVisualStatusBadge(status);

  // Load authenticated source-frame thumbnails for observations
  useEffect(() => {
    if (observations.length === 0) {
      setThumbUrls((prev) => (Object.keys(prev).length === 0 ? prev : {}));
      return;
    }

    let isCancelled = false;
    const createdUrls: string[] = [];

    const uniqueFrameIds = Array.from(
      new Set(observations.map((obs) => obs.source_frame_id))
    );

    const loadThumbnails = async () => {
      const entries = await Promise.all(
        uniqueFrameIds.map(async (frameId) => {
          try {
            const url = await fetchVideoFrameImageBlobUrl(meeting.id, frameId);
            if (isCancelled) {
              URL.revokeObjectURL(url);
              return [frameId, ''] as const;
            }
            createdUrls.push(url);
            return [frameId, url] as const;
          } catch {
            return [frameId, ''] as const;
          }
        })
      );

      if (isCancelled) {
        createdUrls.forEach((url) => URL.revokeObjectURL(url));
        return;
      }

      const nextMap: Record<number, string> = {};
      for (const [id, url] of entries) {
        if (url) {
          nextMap[id] = url;
        }
      }
      setThumbUrls(nextMap);
    };

    void loadThumbnails();

    return () => {
      isCancelled = true;
      createdUrls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [meeting.id, observations]);

  if (meeting.media_type !== 'video') {
    return null;
  }

  const progressPercent =
    totalFrames > 0 ? Math.min(100, Math.round((processedFrames / totalFrames) * 100)) : 0;

  return (
    <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="flex flex-col gap-3 border-b border-slate-100 pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Eye className="h-4 w-4 text-indigo-600" />
            <h2 className="text-base font-semibold text-slate-900">
              Visual Understanding
            </h2>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${badge.classes}`}
            >
              {isAnalyzing ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : status === 'completed' ? (
                <CheckCircle2 className="h-3 w-3" />
              ) : null}
              {badge.label}
            </span>
          </div>
          <p className="mt-0.5 text-xs text-slate-500">
            {observations.length > 0
              ? `${observations.length} timestamped visual observation${
                  observations.length === 1 ? '' : 's'
                }${
                  visualAnalysisData?.visual_analyzed_at
                    ? ` • Updated ${formatMeetingDate(visualAnalysisData.visual_analyzed_at)}`
                    : ''
                }`
              : 'Analyze extracted video frames locally with an Ollama vision-language model.'}
          </p>
        </div>

        <button
          type="button"
          disabled={isAnalyzing || !hasExtractedFrames}
          onClick={onTriggerVisualAnalysis}
          title={
            !hasExtractedFrames
              ? 'Extract video frames first before running visual analysis'
              : undefined
          }
          className="inline-flex w-fit items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-medium text-indigo-700 transition-colors hover:bg-indigo-100 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isAnalyzing ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : status === 'failed' || observations.length > 0 ? (
            <RefreshCw className="h-3.5 w-3.5" />
          ) : (
            <Sparkles className="h-3.5 w-3.5" />
          )}
          {status === 'failed'
            ? 'Retry Visual Analysis'
            : observations.length > 0
              ? 'Re-analyze Visuals'
              : 'Start Visual Analysis'}
        </button>
      </div>

      {statusError && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{statusError}</span>
        </div>
      )}

      {isAnalyzing && (
        <div className="space-y-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3.5 text-xs text-amber-800">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 font-medium">
              <Loader2 className="h-4 w-4 animate-spin text-amber-600" />
              Analyzing frames sequentially with local vision model...
            </span>
            {totalFrames > 0 && (
              <span className="font-semibold">
                {processedFrames} / {totalFrames} frames ({progressPercent}%)
              </span>
            )}
          </div>
          {totalFrames > 0 && (
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-amber-200/70">
              <div
                className="h-full rounded-full bg-amber-500 transition-all duration-300"
                style={{ width: `${progressPercent}%` }}
              />
            </div>
          )}
        </div>
      )}

      {isLoading && observations.length === 0 ? (
        <div className="space-y-2.5">
          {[1, 2, 3].map((idx) => (
            <div key={idx} className="h-20 animate-pulse rounded-lg bg-slate-100" />
          ))}
        </div>
      ) : observations.length === 0 && !isAnalyzing ? (
        <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50/70 px-4 py-8 text-center text-xs text-slate-500">
          {!hasExtractedFrames
            ? 'Extract video frames first in the Video Frames section above, then click "Start Visual Analysis".'
            : 'No visual observations yet. Click "Start Visual Analysis" above to inspect extracted frames.'}
        </div>
      ) : (
        <div className="space-y-3">
          {observations.map((obs) => {
            const thumbUrl = thumbUrls[obs.source_frame_id];
            const details = obs.visual_details;
            const isDuplicate = obs.analysis_status === 'skipped_duplicate';
            const isFailed = obs.analysis_status === 'failed';

            return (
              <div
                key={obs.id}
                className={`flex flex-col gap-3 rounded-lg border p-3.5 sm:flex-row sm:items-start ${
                  isFailed
                    ? 'border-rose-200 bg-rose-50/40'
                    : isDuplicate
                      ? 'border-slate-100 bg-slate-50/50'
                      : 'border-slate-200 bg-white'
                }`}
              >
                <button
                  type="button"
                  onClick={() => setPreviewObs(obs)}
                  className="group relative h-20 w-32 shrink-0 overflow-hidden rounded-md border border-slate-200 bg-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  title="Click to inspect source frame"
                >
                  {thumbUrl ? (
                    <img
                      src={thumbUrl}
                      alt={`Source frame at ${formatTimestamp(obs.timestamp_seconds)}`}
                      className="h-full w-full object-cover transition-transform group-hover:scale-105"
                    />
                  ) : (
                    <div className="flex h-full w-full items-center justify-center text-slate-400">
                      <ImageIcon className="h-5 w-5" />
                    </div>
                  )}
                </button>

                <div className="min-w-0 flex-1 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                      <Clock className="h-3 w-3" />
                      {formatTimestamp(obs.timestamp_seconds)}
                    </span>
                    {details?.content_type && !isDuplicate && !isFailed && (
                      <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-medium capitalize text-indigo-700">
                        {details.content_type.replace('_', ' ')}
                      </span>
                    )}
                    {isDuplicate && (
                      <span className="rounded-full bg-slate-200/80 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                        Skipped (unchanged frame)
                      </span>
                    )}
                    {isFailed && (
                      <span className="rounded-full bg-rose-100 px-2 py-0.5 text-[11px] font-medium text-rose-700">
                        Frame failed
                      </span>
                    )}
                    <a
                      href="#video-frames-section"
                      className="ml-auto text-[11px] font-medium text-indigo-600 hover:text-indigo-700 hover:underline"
                    >
                      View in Frames
                    </a>
                  </div>

                  <p
                    className={`text-sm leading-relaxed ${
                      isDuplicate ? 'text-slate-500 italic' : 'text-slate-800'
                    }`}
                  >
                    {obs.observation}
                  </p>

                  {details?.visible_elements && details.visible_elements.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {details.visible_elements.map((el, i) => (
                        <span
                          key={i}
                          className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-700"
                        >
                          {el}
                        </span>
                      ))}
                    </div>
                  )}

                  {details?.uncertain_interpretations &&
                    details.uncertain_interpretations.length > 0 && (
                      <div className="mt-1.5 flex items-start gap-1.5 rounded bg-amber-50/70 px-2.5 py-1.5 text-[11px] text-amber-800">
                        <HelpCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                        <span>
                          <strong>Uncertain:</strong>{' '}
                          {details.uncertain_interpretations.join('; ')}
                        </span>
                      </div>
                    )}

                  {isFailed && details?.error && (
                    <p className="text-[11px] text-rose-700">Error: {details.error}</p>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {previewObs && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/80 p-4 backdrop-blur-xs"
          onClick={() => setPreviewObs(null)}
        >
          <div
            className="relative w-full max-w-3xl overflow-hidden rounded-xl border border-slate-700 bg-slate-950 text-white shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3 text-sm">
              <span className="font-semibold">
                Source Frame at {formatTimestamp(previewObs.timestamp_seconds)}
              </span>
              <button
                type="button"
                onClick={() => setPreviewObs(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex max-h-[70vh] items-center justify-center bg-black p-4">
              {thumbUrls[previewObs.source_frame_id] ? (
                <img
                  src={thumbUrls[previewObs.source_frame_id]}
                  alt={`Frame at ${formatTimestamp(previewObs.timestamp_seconds)}`}
                  className="max-h-[64vh] w-auto rounded object-contain"
                />
              ) : (
                <ImageIcon className="h-10 w-10 text-slate-500" />
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
