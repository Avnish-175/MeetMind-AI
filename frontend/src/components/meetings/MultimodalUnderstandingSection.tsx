import { useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Film,
  Image as ImageIcon,
  Layers,
  Loader2,
  MessageSquareText,
  RefreshCw,
  Sparkles,
  X,
} from 'lucide-react';
import { fetchVideoFrameImageBlobUrl } from '../../services/meetingApi';
import type {
  Meeting,
  MeetingMultimodalFusionResponse,
  MultimodalInsight,
} from '../../types/meeting';
import { formatMeetingDate, formatTimestamp } from '../../utils/meetingFormat';

interface MultimodalUnderstandingSectionProps {
  meeting: Meeting;
  fusionData: MeetingMultimodalFusionResponse | null;
  hasSourceData: boolean;
  isLoading: boolean;
  isStarting: boolean;
  error: string | null;
  highlightedInsightId?: number | null;
  onTriggerFusion: () => void;
  onJumpToSegment: (segmentId: number) => void;
}

const EMPTY_INSIGHTS: MultimodalInsight[] = [];

function getFusionStatusBadge(status: string) {
  switch (status) {
    case 'completed':
      return {
        label: 'Fusion Ready',
        classes: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
      };
    case 'processing':
    case 'pending':
      return {
        label: 'Fusing Audio & Video...',
        classes: 'bg-amber-50 text-amber-700 ring-amber-600/20',
      };
    case 'failed':
      return {
        label: 'Fusion Failed',
        classes: 'bg-rose-50 text-rose-700 ring-rose-600/20',
      };
    default:
      return {
        label: 'Not Fused',
        classes: 'bg-slate-100 text-slate-700 ring-slate-600/15',
      };
  }
}

function getModalityBadge(modality: string | undefined) {
  switch (modality) {
    case 'both':
      return {
        label: 'Audio + Visual',
        classes: 'bg-indigo-50 text-indigo-700 ring-indigo-600/20',
      };
    case 'visual_only':
      return {
        label: 'Visual Only',
        classes: 'bg-violet-50 text-violet-700 ring-violet-600/20',
      };
    default:
      return {
        label: 'Audio Only',
        classes: 'bg-sky-50 text-sky-700 ring-sky-600/20',
      };
  }
}

export function MultimodalUnderstandingSection({
  meeting,
  fusionData,
  hasSourceData,
  isLoading,
  isStarting,
  error,
  highlightedInsightId = null,
  onTriggerFusion,
  onJumpToSegment,
}: MultimodalUnderstandingSectionProps) {
  const [frameUrls, setFrameUrls] = useState<Record<number, string>>({});
  const [previewFrame, setPreviewFrame] = useState<{
    frameId: number;
    timestamp: number;
  } | null>(null);

  const status = fusionData?.fusion_status ?? meeting.fusion_status ?? 'not_started';
  const statusError = error ?? fusionData?.fusion_error ?? meeting.fusion_error ?? null;
  const totalWindows = fusionData?.fusion_windows_total ?? meeting.fusion_windows_total ?? 0;
  const processedWindows =
    fusionData?.fusion_windows_processed ?? meeting.fusion_windows_processed ?? 0;

  const insights = useMemo(
    () => fusionData?.insights ?? EMPTY_INSIGHTS,
    [fusionData?.insights]
  );

  const isFusing = isStarting || status === 'pending' || status === 'processing';
  const badge = getFusionStatusBadge(status);

  // Load authenticated source frame thumbnails referenced by fused insights
  useEffect(() => {
    const frameIds = Array.from(
      new Set(
        insights.flatMap((ins) => ins.evidence_summary?.source_frame_ids ?? [])
      )
    );
    if (frameIds.length === 0) {
      setFrameUrls((prev) => (Object.keys(prev).length === 0 ? prev : {}));
      return;
    }

    let isCancelled = false;
    const createdUrls: string[] = [];

    const loadFrames = async () => {
      const entries = await Promise.all(
        frameIds.map(async (frameId) => {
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
      setFrameUrls(nextMap);
    };

    void loadFrames();

    return () => {
      isCancelled = true;
      createdUrls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [meeting.id, insights]);

  const progressPercent =
    totalWindows > 0
      ? Math.min(100, Math.round((processedWindows / totalWindows) * 100))
      : 0;

  return (
    <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="flex flex-col gap-3 border-b border-slate-100 pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Layers className="h-4 w-4 text-indigo-600" />
            <h2 className="text-base font-semibold text-slate-900">
              Multimodal Understanding
            </h2>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${badge.classes}`}
            >
              {isFusing ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : status === 'completed' ? (
                <CheckCircle2 className="h-3 w-3" />
              ) : null}
              {badge.label}
            </span>
          </div>
          <p className="mt-0.5 text-xs text-slate-500">
            {insights.length > 0
              ? `${insights.length} chronological fused insight${
                  insights.length === 1 ? '' : 's'
                }${
                  fusionData?.fusion_completed_at
                    ? ` • Updated ${formatMeetingDate(fusionData.fusion_completed_at)}`
                    : ''
                }`
              : 'Align timestamped transcript segments with visual observations into grounded chronological insights.'}
          </p>
        </div>

        <button
          type="button"
          disabled={isFusing || !hasSourceData}
          onClick={onTriggerFusion}
          title={
            !hasSourceData
              ? 'Transcribe the meeting or run visual analysis first'
              : undefined
          }
          className="inline-flex w-fit items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-medium text-indigo-700 transition-colors hover:bg-indigo-100 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isFusing ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : status === 'failed' || insights.length > 0 ? (
            <RefreshCw className="h-3.5 w-3.5" />
          ) : (
            <Sparkles className="h-3.5 w-3.5" />
          )}
          {status === 'failed'
            ? 'Retry Multimodal Fusion'
            : insights.length > 0
              ? 'Re-run Fusion'
              : 'Start Multimodal Fusion'}
        </button>
      </div>

      {statusError && (
        <div
          role="alert"
          className={`flex items-start gap-2.5 rounded-lg border px-4 py-3 text-xs ${
            status === 'completed'
              ? 'border-amber-200 bg-amber-50 text-amber-800'
              : 'border-rose-200 bg-rose-50 text-rose-700'
          }`}
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{statusError}</span>
        </div>
      )}

      {isFusing && (
        <div className="space-y-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3.5 text-xs text-amber-800">
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-2 font-medium">
              <Loader2 className="h-4 w-4 animate-spin text-amber-600" />
              Synchronizing transcript segments and visual observations...
            </span>
            {totalWindows > 0 && (
              <span className="font-semibold">
                {processedWindows} / {totalWindows} windows ({progressPercent}%)
              </span>
            )}
          </div>
          {totalWindows > 0 && (
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-amber-200/70">
              <div
                className="h-full rounded-full bg-amber-500 transition-all duration-300"
                style={{ width: `${progressPercent}%` }}
              />
            </div>
          )}
        </div>
      )}

      {isLoading && insights.length === 0 ? (
        <div className="space-y-2.5">
          {[1, 2, 3].map((idx) => (
            <div key={idx} className="h-24 animate-pulse rounded-lg bg-slate-100" />
          ))}
        </div>
      ) : insights.length === 0 && !isFusing ? (
        <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50/70 px-4 py-8 text-center text-xs text-slate-500">
          {!hasSourceData
            ? 'Generate a transcript or run Visual Analysis first, then click "Start Multimodal Fusion".'
            : 'No multimodal insights generated yet. Click "Start Multimodal Fusion" above to align audio and visual evidence.'}
        </div>
      ) : (
        <div className="space-y-3">
          {insights.map((ins) => {
            const summary = ins.evidence_summary;
            const modalityBadge = getModalityBadge(summary?.modality);
            const audioTimestamps = summary?.audio_timestamps ?? [];
            const visualTimestamps = summary?.visual_timestamps ?? [];
            const isHighlighted = highlightedInsightId === ins.id;

            return (
              <div
                key={ins.id}
                id={`multimodal-insight-${ins.id}`}
                className={`space-y-2.5 rounded-lg border p-4 transition-colors ${
                  isHighlighted
                    ? 'border-indigo-400 bg-indigo-50/70 ring-2 ring-indigo-300'
                    : 'border-slate-200 bg-white'
                }`}
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                    <Clock className="h-3 w-3" />
                    {formatTimestamp(ins.timestamp_start)} –{' '}
                    {formatTimestamp(ins.timestamp_end)}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${modalityBadge.classes}`}
                  >
                    {modalityBadge.label}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium capitalize text-slate-700">
                    {ins.category.replace(/_/g, ' ')}
                  </span>
                </div>

                <p className="text-sm font-medium leading-relaxed text-slate-900">
                  {ins.insight}
                </p>

                {(summary?.observed_facts || summary?.model_interpretation) && (
                  <div className="space-y-1 rounded-md bg-slate-50 p-2.5 text-xs text-slate-700">
                    {summary.observed_facts && (
                      <p>
                        <span className="font-semibold text-slate-800">
                          Observed facts:{' '}
                        </span>
                        {summary.observed_facts}
                      </p>
                    )}
                    {summary.model_interpretation && (
                      <p className="text-slate-600">
                        <span className="font-semibold text-slate-700">
                          Interpretation:{' '}
                        </span>
                        {summary.model_interpretation}
                      </p>
                    )}
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-2 pt-0.5">
                  {ins.audio_segment_ids.map((segId) => {
                    const tsInfo = audioTimestamps.find(
                      (t) => t.segment_id === segId
                    );
                    return (
                      <button
                        key={`aud-${segId}`}
                        type="button"
                        onClick={() => onJumpToSegment(segId)}
                        className="inline-flex items-center gap-1 rounded-md border border-sky-200 bg-sky-50 px-2 py-1 text-[11px] font-medium text-sky-700 transition-colors hover:bg-sky-100"
                      >
                        <MessageSquareText className="h-3 w-3" />
                        Segment #{segId}
                        {tsInfo ? ` (${formatTimestamp(tsInfo.start)})` : ''}
                      </button>
                    );
                  })}

                  {visualTimestamps.map((vt) => (
                    <button
                      key={`vis-${vt.observation_id}`}
                      type="button"
                      onClick={() =>
                        setPreviewFrame({
                          frameId: vt.source_frame_id,
                          timestamp: vt.timestamp,
                        })
                      }
                      className="inline-flex items-center gap-1.5 rounded-md border border-violet-200 bg-violet-50 px-2 py-1 text-[11px] font-medium text-violet-700 transition-colors hover:bg-violet-100"
                    >
                      <Film className="h-3 w-3" />
                      Frame at {formatTimestamp(vt.timestamp)}
                    </button>
                  ))}

                  {visualTimestamps.length > 0 && (
                    <a
                      href="#video-frames-section"
                      className="ml-auto text-[11px] font-medium text-indigo-600 hover:text-indigo-700 hover:underline"
                    >
                      View in Frames
                    </a>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {previewFrame && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/80 p-4 backdrop-blur-xs"
          onClick={() => setPreviewFrame(null)}
        >
          <div
            className="relative w-full max-w-3xl overflow-hidden rounded-xl border border-slate-700 bg-slate-950 text-white shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3 text-sm">
              <span className="font-semibold">
                Source Frame at {formatTimestamp(previewFrame.timestamp)}
              </span>
              <button
                type="button"
                onClick={() => setPreviewFrame(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex max-h-[70vh] items-center justify-center bg-black p-4">
              {frameUrls[previewFrame.frameId] ? (
                <img
                  src={frameUrls[previewFrame.frameId]}
                  alt={`Frame at ${formatTimestamp(previewFrame.timestamp)}`}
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
