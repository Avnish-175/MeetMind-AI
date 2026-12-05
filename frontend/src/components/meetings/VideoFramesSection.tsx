import { useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Film,
  Image as ImageIcon,
  Loader2,
  Maximize2,
  RefreshCw,
  X,
} from 'lucide-react';
import { fetchVideoFrameImageBlobUrl } from '../../services/meetingApi';
import type {
  Meeting,
  MeetingVideoFramesResponse,
  VideoFrame,
} from '../../types/meeting';
import { formatMeetingDate, formatTimestamp } from '../../utils/meetingFormat';

interface VideoFramesSectionProps {
  meeting: Meeting;
  videoFramesData: MeetingVideoFramesResponse | null;
  isLoading: boolean;
  isStarting: boolean;
  error: string | null;
  requestedFrameId?: number | null;
  onTriggerExtraction: () => void;
}

const EMPTY_FRAMES: VideoFrame[] = [];

function getVideoStatusBadge(status: string) {
  switch (status) {
    case 'completed':
      return {
        label: 'Frames Extracted',
        classes: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
      };
    case 'processing':
    case 'pending':
      return {
        label: 'Extracting Frames...',
        classes: 'bg-amber-50 text-amber-700 ring-amber-600/20',
      };
    case 'failed':
      return {
        label: 'Extraction Failed',
        classes: 'bg-rose-50 text-rose-700 ring-rose-600/20',
      };
    default:
      return {
        label: 'Not Extracted',
        classes: 'bg-slate-100 text-slate-700 ring-slate-600/15',
      };
  }
}

export function VideoFramesSection({
  meeting,
  videoFramesData,
  isLoading,
  isStarting,
  error,
  requestedFrameId = null,
  onTriggerExtraction,
}: VideoFramesSectionProps) {
  const [imageUrls, setImageUrls] = useState<Record<number, string>>({});
  const [loadingImageIds, setLoadingImageIds] = useState<Set<number>>(new Set());
  const [inspectedFrameIndex, setInspectedFrameIndex] = useState<number | null>(null);

  const status =
    videoFramesData?.video_processing_status ??
    meeting.video_processing_status ??
    'not_started';
  const statusError =
    error ??
    videoFramesData?.video_processing_error ??
    meeting.video_processing_error ??
    null;
  const frames = useMemo(
    () => videoFramesData?.frames ?? EMPTY_FRAMES,
    [videoFramesData?.frames]
  );
  const isExtracting = isStarting || status === 'pending' || status === 'processing';
  const badge = getVideoStatusBadge(status);

  // Open frame viewer automatically when navigated with ?frame=<id>
  useEffect(() => {
    if (!requestedFrameId || frames.length === 0) {
      return;
    }
    const targetIdx = frames.findIndex((f) => f.id === requestedFrameId);
    if (targetIdx !== -1) {
      document.getElementById('video-frames-section')?.scrollIntoView({
        behavior: 'smooth',
        block: 'start',
      });
      setInspectedFrameIndex(targetIdx);
    }
  }, [requestedFrameId, frames]);

  // Fetch authenticated image blobs for extracted frames and revoke object URLs on cleanup
  useEffect(() => {
    if (frames.length === 0) {
      setImageUrls((prev) => (Object.keys(prev).length === 0 ? prev : {}));
      setLoadingImageIds((prev) => (prev.size === 0 ? prev : new Set()));
      return;
    }

    let isCancelled = false;
    const createdUrls: string[] = [];

    const loadImages = async () => {
      const ids = frames.map((f) => f.id);
      setLoadingImageIds(new Set(ids));

      const entries = await Promise.all(
        frames.map(async (frame) => {
          try {
            const url = await fetchVideoFrameImageBlobUrl(meeting.id, frame.id);
            if (isCancelled) {
              URL.revokeObjectURL(url);
              return [frame.id, ''] as const;
            }
            createdUrls.push(url);
            return [frame.id, url] as const;
          } catch {
            return [frame.id, ''] as const;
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
      setImageUrls(nextMap);
      setLoadingImageIds(new Set());
    };

    void loadImages();

    return () => {
      isCancelled = true;
      createdUrls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [meeting.id, frames]);

  // Keyboard navigation inside frame inspection modal
  useEffect(() => {
    if (inspectedFrameIndex === null) {
      return;
    }

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setInspectedFrameIndex(null);
      } else if (event.key === 'ArrowLeft') {
        setInspectedFrameIndex((prev) =>
          prev !== null && prev > 0 ? prev - 1 : prev
        );
      } else if (event.key === 'ArrowRight') {
        setInspectedFrameIndex((prev) =>
          prev !== null && prev < frames.length - 1 ? prev + 1 : prev
        );
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [inspectedFrameIndex, frames.length]);

  if (meeting.media_type !== 'video') {
    return null;
  }

  const inspectedFrame =
    inspectedFrameIndex !== null && frames[inspectedFrameIndex]
      ? frames[inspectedFrameIndex]
      : null;

  return (
    <section
      id="video-frames-section"
      className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-xs"
    >
      <div className="flex flex-col gap-3 border-b border-slate-100 pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Film className="h-4 w-4 text-indigo-600" />
            <h2 className="text-base font-semibold text-slate-900">Video Frames</h2>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${badge.classes}`}
            >
              {isExtracting ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : status === 'completed' ? (
                <CheckCircle2 className="h-3 w-3" />
              ) : null}
              {badge.label}
            </span>
          </div>
          <p className="mt-0.5 text-xs text-slate-500">
            {frames.length > 0
              ? `${frames.length} representative frame${frames.length === 1 ? '' : 's'} extracted${
                  videoFramesData?.frames_extracted_at
                    ? ` • Updated ${formatMeetingDate(videoFramesData.frames_extracted_at)}`
                    : ''
                }`
              : 'Extract representative video frames via FFmpeg for visual inspection and future multimodal analysis.'}
          </p>
        </div>

        <button
          type="button"
          disabled={isExtracting}
          onClick={onTriggerExtraction}
          className="inline-flex w-fit items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-medium text-indigo-700 transition-colors hover:bg-indigo-100 disabled:opacity-50"
        >
          {isExtracting ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <RefreshCw className="h-3.5 w-3.5" />
          )}
          {frames.length > 0 ? 'Re-extract Frames' : 'Extract Video Frames'}
        </button>
      </div>

      {statusError && status === 'failed' && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{statusError}</span>
        </div>
      )}

      {error && status !== 'failed' && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {isLoading && frames.length === 0 ? (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
          {[1, 2, 3, 4].map((idx) => (
            <div key={idx} className="aspect-video animate-pulse rounded-lg bg-slate-100" />
          ))}
        </div>
      ) : isExtracting ? (
        <div className="flex items-center gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-4 text-xs text-amber-800">
          <Loader2 className="h-4 w-4 animate-spin text-amber-600" />
          <span>
            Extracting representative video frames with FFmpeg... Thumbnails will appear automatically when ready.
          </span>
        </div>
      ) : frames.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50/70 px-4 py-8 text-center text-xs text-slate-500">
          No video frames extracted yet. Click &quot;Extract Video Frames&quot; above to sample representative frames from this video.
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
          {frames.map((frame, index) => {
            const imgUrl = imageUrls[frame.id];
            const isImgLoading = loadingImageIds.has(frame.id);
            return (
              <button
                key={frame.id}
                type="button"
                onClick={() => setInspectedFrameIndex(index)}
                className="group relative overflow-hidden rounded-lg border border-slate-200 bg-slate-50 text-left transition-all hover:border-indigo-300 hover:shadow-xs focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                <div className="relative aspect-video w-full bg-slate-900/5">
                  {imgUrl ? (
                    <img
                      src={imgUrl}
                      alt={`Frame ${frame.frame_index} at ${formatTimestamp(frame.timestamp_seconds)}`}
                      className="h-full w-full object-cover transition-transform duration-200 group-hover:scale-[1.02]"
                    />
                  ) : isImgLoading ? (
                    <div className="flex h-full w-full items-center justify-center">
                      <Loader2 className="h-4 w-4 animate-spin text-slate-400" />
                    </div>
                  ) : (
                    <div className="flex h-full w-full items-center justify-center text-slate-400">
                      <ImageIcon className="h-5 w-5" />
                    </div>
                  )}
                  <span className="absolute right-1.5 top-1.5 rounded bg-slate-900/65 p-1 text-white opacity-0 transition-opacity group-hover:opacity-100">
                    <Maximize2 className="h-3 w-3" />
                  </span>
                </div>
                <div className="flex items-center justify-between px-2.5 py-1.5 text-[11px]">
                  <span className="font-semibold text-slate-700">#{frame.frame_index}</span>
                  <span className="inline-flex items-center gap-1 font-medium text-slate-500">
                    <Clock className="h-3 w-3" />
                    {formatTimestamp(frame.timestamp_seconds)}
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      )}

      {/* Frame Inspection Modal */}
      {inspectedFrame && inspectedFrameIndex !== null && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`Inspect Frame ${inspectedFrame.frame_index}`}
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/80 p-4 backdrop-blur-xs"
          onClick={() => setInspectedFrameIndex(null)}
        >
          <div
            className="relative w-full max-w-4xl overflow-hidden rounded-xl border border-slate-700 bg-slate-950 text-white shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3">
              <div className="flex items-center gap-3 text-sm">
                <span className="font-semibold">
                  Frame #{inspectedFrame.frame_index} of {frames.length}
                </span>
                <span className="inline-flex items-center gap-1 rounded-full bg-slate-800 px-2.5 py-0.5 text-xs text-slate-300">
                  <Clock className="h-3 w-3" />
                  {formatTimestamp(inspectedFrame.timestamp_seconds)} ({inspectedFrame.timestamp_seconds.toFixed(2)}s)
                </span>
              </div>
              <button
                type="button"
                aria-label="Close frame inspector"
                onClick={() => setInspectedFrameIndex(null)}
                className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-800 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="relative flex max-h-[75vh] items-center justify-center bg-black p-4">
              {imageUrls[inspectedFrame.id] ? (
                <img
                  src={imageUrls[inspectedFrame.id]}
                  alt={`Frame ${inspectedFrame.frame_index}`}
                  className="max-h-[68vh] w-auto rounded object-contain"
                />
              ) : (
                <div className="flex h-64 items-center justify-center text-slate-400">
                  <ImageIcon className="h-8 w-8" />
                </div>
              )}

              {inspectedFrameIndex > 0 && (
                <button
                  type="button"
                  aria-label="Previous frame"
                  onClick={() => setInspectedFrameIndex(inspectedFrameIndex - 1)}
                  className="absolute left-3 top-1/2 -translate-y-1/2 rounded-full bg-slate-900/80 p-2 text-white transition-colors hover:bg-slate-800"
                >
                  <ChevronLeft className="h-5 w-5" />
                </button>
              )}

              {inspectedFrameIndex < frames.length - 1 && (
                <button
                  type="button"
                  aria-label="Next frame"
                  onClick={() => setInspectedFrameIndex(inspectedFrameIndex + 1)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 rounded-full bg-slate-900/80 p-2 text-white transition-colors hover:bg-slate-800"
                >
                  <ChevronRight className="h-5 w-5" />
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
