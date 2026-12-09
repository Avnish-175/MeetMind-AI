import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  Calendar,
  CheckCircle2,
  Clock,
  Database,
  FileAudio,
  FileText,
  FileVideo,
  HardDrive,
  Info,
  Loader2,
  MessageSquareText,
  Search,
  Trash2,
} from 'lucide-react';
import { DeleteMeetingModal } from '../../components/meetings/DeleteMeetingModal';
import { MeetingAnalysisSection } from '../../components/meetings/MeetingAnalysisSection';
import { MultimodalUnderstandingSection } from '../../components/meetings/MultimodalUnderstandingSection';
import { VideoFramesSection } from '../../components/meetings/VideoFramesSection';
import { VisualUnderstandingSection } from '../../components/meetings/VisualUnderstandingSection';
import { CreateEventModal } from '../../components/calendar/CreateEventModal';
import { CreateNoteModal } from '../../components/notes/CreateNoteModal';
import { CreateTaskModal } from '../../components/tasks/CreateTaskModal';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import { fetchTasks } from '../../services/taskApi';
import { loadLocalPreferences } from '../../services/settingsApi';
import { useCalendarStore } from '../../store/useCalendarStore';
import { useMeetingStore } from '../../store/useMeetingStore';
import { useNoteStore } from '../../store/useNoteStore';
import { useTaskStore } from '../../store/useTaskStore';
import {
  formatDuration,
  formatFileSize,
  formatMeetingDate,
  formatTimestamp,
  getStatusBadgeInfo,
} from '../../utils/meetingFormat';

const POLL_INTERVAL_MS = 3000;

export function MeetingDetailPage() {
  const { meetingId } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const {
    selectedMeeting,
    transcript,
    analysis,
    videoFramesData,
    visualAnalysisData,
    multimodalFusionData,
    isLoadingDetail,
    isLoadingTranscript,
    isLoadingAnalysis,
    isLoadingVideoFrames,
    isLoadingVisualAnalysis,
    isLoadingMultimodalFusion,
    isStartingTranscription,
    isStartingAnalysis,
    isStartingIndexing,
    isStartingFrameExtraction,
    isStartingVisualAnalysis,
    isStartingMultimodalFusion,
    isDeletingId,
    detailError,
    transcriptError,
    analysisError,
    indexingError,
    videoFramesError,
    visualAnalysisError,
    multimodalFusionError,
    loadMeetingById,
    loadTranscript,
    loadAnalysis,
    loadVideoFrames,
    loadVisualAnalysis,
    loadMultimodalFusion,
    triggerTranscription,
    triggerAnalysis,
    triggerIndexing,
    triggerFrameExtraction,
    triggerVisualAnalysis,
    triggerMultimodalFusion,
    removeMeeting,
    clearSelectedMeeting,
  } = useMeetingStore();

  useDocumentTitle(selectedMeeting ? selectedMeeting.title : 'Meeting Details');

  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const [deleteError, setDeleteError] = useState(null);
  const [activeTab, setActiveTab] = useState('overview');
  const [highlightedSegmentId, setHighlightedSegmentId] = useState(null);
  const [transcriptQuery, setTranscriptQuery] = useState('');
  const [requestedFrameId, setRequestedFrameId] = useState(null);
  const [highlightedInsightId, setHighlightedInsightId] = useState(null);

  const { addTask } = useTaskStore();
  const { addNote } = useNoteStore();
  const { addEvent } = useCalendarStore();

  const [createdActionItemIds, setCreatedActionItemIds] = useState(new Set());
  const [taskModalInitials, setTaskModalInitials] = useState(null);
  const [noteModalInitials, setNoteModalInitials] = useState(null);
  const [eventModalInitials, setEventModalInitials] = useState(null);
  const [integrationBanner, setIntegrationBanner] = useState(null);
  const wasExtractingFramesRef = useRef(false);
  const wasAnalyzingVisualsRef = useRef(false);
  const wasFusingRef = useRef(false);

  const numericId = meetingId ? Number(meetingId) : NaN;
  const isValidId = Number.isInteger(numericId) && numericId > 0;

  useEffect(() => {
    if (!isValidId) {
      return;
    }
    void loadMeetingById(numericId);
    void loadTranscript(numericId);
    void loadAnalysis(numericId);
    void loadMultimodalFusion(numericId);
    void fetchTasks({ meeting_id: numericId, limit: 200 })
      .then((res) => {
        const ids = new Set();
        res.items.forEach((t) => {
          if (t.meeting_action_item_id) ids.add(t.meeting_action_item_id);
        });
        setCreatedActionItemIds(ids);
      })
      .catch(() => {
        setCreatedActionItemIds(new Set());
      });
    return () => {
      clearSelectedMeeting();
    };
  }, [
    isValidId,
    numericId,
    loadMeetingById,
    loadTranscript,
    loadAnalysis,
    loadMultimodalFusion,
    clearSelectedMeeting,
  ]);

  // Poll analysis status while processing or pending; stop on completion/failure/unmount
  useEffect(() => {
    if (!isValidId || !loadLocalPreferences().auto_refresh_meetings) {
      return;
    }
    const status = analysis?.status;
    if (status !== 'processing' && status !== 'pending') {
      return;
    }

    const intervalId = window.setInterval(() => {
      void loadAnalysis(numericId, true);
    }, POLL_INTERVAL_MS);

    return () => {
      window.clearInterval(intervalId);
    };
  }, [isValidId, numericId, analysis?.status, loadAnalysis]);

  // Poll meeting transcription status while processing
  useEffect(() => {
    if (
      !isValidId ||
      !loadLocalPreferences().auto_refresh_meetings ||
      selectedMeeting?.processing_status !== 'processing'
    ) {
      return;
    }

    const intervalId = window.setInterval(() => {
      void loadMeetingById(numericId, true);
      void loadTranscript(numericId, true);
    }, POLL_INTERVAL_MS);

    return () => {
      window.clearInterval(intervalId);
    };
  }, [
    isValidId,
    numericId,
    selectedMeeting?.processing_status,
    loadMeetingById,
    loadTranscript,
  ]);

  // Load extracted video frames for video meetings
  useEffect(() => {
    wasExtractingFramesRef.current = false;
    if (!isValidId || selectedMeeting?.media_type !== 'video') {
      return;
    }
    void loadVideoFrames(numericId);
  }, [isValidId, numericId, selectedMeeting?.media_type, loadVideoFrames]);

  // Poll video frame extraction status while pending or processing, and refresh once on completion
  useEffect(() => {
    const videoStatus = selectedMeeting?.video_processing_status;
    if (!isValidId || selectedMeeting?.media_type !== 'video') {
      wasExtractingFramesRef.current = false;
      return;
    }

    if (
      loadLocalPreferences().auto_refresh_meetings &&
      (videoStatus === 'pending' || videoStatus === 'processing')
    ) {
      wasExtractingFramesRef.current = true;
      const intervalId = window.setInterval(() => {
        void loadMeetingById(numericId, true);
        void loadVideoFrames(numericId, true);
      }, POLL_INTERVAL_MS);

      return () => {
        window.clearInterval(intervalId);
      };
    }

    if (wasExtractingFramesRef.current && (videoStatus === 'completed' || videoStatus === 'failed')) {
      wasExtractingFramesRef.current = false;
      void loadVideoFrames(numericId, true);
    }
  }, [
    isValidId,
    numericId,
    selectedMeeting?.media_type,
    selectedMeeting?.video_processing_status,
    loadMeetingById,
    loadVideoFrames,
  ]);

  // Load visual analysis for video meetings
  useEffect(() => {
    wasAnalyzingVisualsRef.current = false;
    if (!isValidId || selectedMeeting?.media_type !== 'video') {
      return;
    }
    void loadVisualAnalysis(numericId);
  }, [isValidId, numericId, selectedMeeting?.media_type, loadVisualAnalysis]);

  // Poll visual analysis status while pending or processing, and refresh once on completion
  useEffect(() => {
    const visualStatus = selectedMeeting?.visual_analysis_status;
    if (!isValidId || selectedMeeting?.media_type !== 'video') {
      wasAnalyzingVisualsRef.current = false;
      return;
    }

    if (
      loadLocalPreferences().auto_refresh_meetings &&
      (visualStatus === 'pending' || visualStatus === 'processing')
    ) {
      wasAnalyzingVisualsRef.current = true;
      const intervalId = window.setInterval(() => {
        void loadMeetingById(numericId, true);
        void loadVisualAnalysis(numericId, true);
      }, POLL_INTERVAL_MS);

      return () => {
        window.clearInterval(intervalId);
      };
    }

    if (wasAnalyzingVisualsRef.current && (visualStatus === 'completed' || visualStatus === 'failed')) {
      wasAnalyzingVisualsRef.current = false;
      void loadVisualAnalysis(numericId, true);
    }
  }, [
    isValidId,
    numericId,
    selectedMeeting?.media_type,
    selectedMeeting?.visual_analysis_status,
    loadMeetingById,
    loadVisualAnalysis,
  ]);

  // Poll multimodal fusion status while pending or processing, and refresh once on completion
  useEffect(() => {
    const fusionStatus = selectedMeeting?.fusion_status;
    if (!isValidId) {
      wasFusingRef.current = false;
      return;
    }

    if (
      loadLocalPreferences().auto_refresh_meetings &&
      (fusionStatus === 'pending' || fusionStatus === 'processing')
    ) {
      wasFusingRef.current = true;
      const intervalId = window.setInterval(() => {
        void loadMeetingById(numericId, true);
        void loadMultimodalFusion(numericId, true);
      }, POLL_INTERVAL_MS);

      return () => {
        window.clearInterval(intervalId);
      };
    }

    if (wasFusingRef.current && (fusionStatus === 'completed' || fusionStatus === 'failed')) {
      wasFusingRef.current = false;
      void loadMultimodalFusion(numericId, true);
    }
  }, [
    isValidId,
    numericId,
    selectedMeeting?.fusion_status,
    loadMeetingById,
    loadMultimodalFusion,
  ]);

  const handleJumpToSegment = useCallback((segmentId) => {
    setActiveTab('transcript');
    window.setTimeout(() => {
      const element = document.getElementById(`transcript-segment-${segmentId}`);
      if (element) {
        element.scrollIntoView({ behavior: 'smooth', block: 'center' });
        setHighlightedSegmentId(segmentId);
        window.setTimeout(() => {
          setHighlightedSegmentId((current) => (current === segmentId ? null : current));
        }, 2500);
      }
    }, 80);
  }, []);

  // Poll embedding indexing status while pending or processing
  useEffect(() => {
    const embStatus = selectedMeeting?.embedding_status;
    if (
      !isValidId ||
      !loadLocalPreferences().auto_refresh_meetings ||
      (embStatus !== 'pending' && embStatus !== 'processing')
    ) {
      return;
    }

    const intervalId = window.setInterval(() => {
      void loadMeetingById(numericId, true);
    }, POLL_INTERVAL_MS);

    return () => {
      window.clearInterval(intervalId);
    };
  }, [isValidId, numericId, selectedMeeting?.embedding_status, loadMeetingById]);

  // Jump to cited segment if ?segment=<id> is present when transcript loads
  useEffect(() => {
    const segParam = searchParams.get('segment');
    if (!segParam || !transcript?.segments?.length) {
      return;
    }
    const segId = Number(segParam);
    if (Number.isInteger(segId) && segId >= 0) {
      const timer = window.setTimeout(() => {
        handleJumpToSegment(segId);
      }, 150);
      return () => window.clearTimeout(timer);
    }
  }, [searchParams, transcript?.segments, handleJumpToSegment]);

  // Open frame viewer if ?frame=<id> is present
  useEffect(() => {
    const frameParam = searchParams.get('frame');
    if (!frameParam) {
      setRequestedFrameId(null);
      return;
    }
    const frameId = Number(frameParam);
    if (Number.isInteger(frameId) && frameId > 0) {
      setActiveTab('overview');
      setRequestedFrameId(frameId);
    }
  }, [searchParams]);

  // Highlight and scroll to cited multimodal insight if ?insight=<id> is present
  useEffect(() => {
    const insightParam = searchParams.get('insight');
    if (!insightParam || !multimodalFusionData?.insights?.length) {
      return;
    }
    const insightId = Number(insightParam);
    if (Number.isInteger(insightId) && insightId > 0) {
      setActiveTab('intelligence');
      const timer = window.setTimeout(() => {
        const el = document.getElementById(`multimodal-insight-${insightId}`);
        if (el) {
          el.scrollIntoView({ behavior: 'smooth', block: 'center' });
          setHighlightedInsightId(insightId);
          window.setTimeout(() => {
            setHighlightedInsightId((curr) => (curr === insightId ? null : curr));
          }, 2500);
        }
      }, 150);
      return () => window.clearTimeout(timer);
    }
  }, [searchParams, multimodalFusionData?.insights]);

  const handleConfirmDelete = async () => {
    if (!selectedMeeting) {
      return;
    }
    setDeleteError(null);
    try {
      await removeMeeting(selectedMeeting.id);
      setIsDeleteOpen(false);
      navigate('/meetings', { replace: true });
    } catch (err) {
      setDeleteError(
        err instanceof Error ? err.message : 'Failed to delete meeting.'
      );
    }
  };

  if (!isValidId) {
    return (
      <div className="space-y-4">
        <Link
          to="/meetings"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Meetings
        </Link>
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
          Invalid meeting identifier.
        </div>
      </div>
    );
  }

  if (isLoadingDetail) {
    return (
      <div className="space-y-6">
        <div className="h-5 w-32 animate-pulse rounded bg-slate-200" />
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="h-7 w-1/2 animate-pulse rounded bg-slate-200" />
          <div className="h-4 w-2/3 animate-pulse rounded bg-slate-100" />
          <div className="grid grid-cols-1 gap-4 pt-4 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map((idx) => (
              <div key={idx} className="h-16 animate-pulse rounded-lg bg-slate-100" />
            ))}
          </div>
        </div>
      </div>
    );
  }

  if (detailError || !selectedMeeting) {
    return (
      <div className="space-y-4">
        <Link
          to="/meetings"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Meetings
        </Link>
        <div
          role="alert"
          className="flex flex-col gap-3 rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700 sm:flex-row sm:items-center sm:justify-between"
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
            <div>
              <p className="font-semibold">Unable to load meeting</p>
              <p className="mt-0.5">
                {detailError ?? 'This meeting could not be found or you do not have access to it.'}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => navigate('/meetings')}
            className="w-fit rounded-lg border border-rose-200 bg-white px-4 py-2 text-xs font-medium text-rose-700 hover:bg-rose-100"
          >
            Return to Meetings
          </button>
        </div>
      </div>
    );
  }

  const statusBadge = getStatusBadgeInfo(selectedMeeting.processing_status);
  const isVideo = selectedMeeting.media_type === 'video';
  const hasUsableTranscript = Boolean(
    transcript && transcript.segments && transcript.segments.length > 0
  );
  const isTranscribing =
    isStartingTranscription || selectedMeeting.processing_status === 'processing';

  return (
    <div className="space-y-4">
      {/* Breadcrumb Back Navigation */}
      <div className="flex items-center justify-between gap-3">
        <Link
          to="/meetings"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 transition-colors hover:text-slate-900"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Meetings
        </Link>
      </div>

      {/* Header Card */}
      <div className="saas-card p-4 sm:p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3.5">
            <div
              className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                isVideo
                  ? 'bg-violet-50 text-violet-600'
                  : 'bg-indigo-50 text-indigo-600'
              }`}
            >
              {isVideo ? (
                <FileVideo className="h-5 w-5" />
              ) : (
                <FileAudio className="h-5 w-5" />
              )}
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-lg font-semibold tracking-tight text-slate-900 sm:text-xl">
                  {selectedMeeting.title}
                </h1>
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${statusBadge.className}`}
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${statusBadge.dotClass}`} />
                  {statusBadge.label}
                </span>
              </div>
              <p className="mt-0.5 text-xs text-slate-600">
                {selectedMeeting.description || 'No description provided for this meeting.'}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => {
              setDeleteError(null);
              setIsDeleteOpen(true);
            }}
            className="saas-btn-danger w-fit px-3 py-1.5 text-xs"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Delete Meeting
          </button>
        </div>

        {/* Organized Tab Navigation */}
        <div
          className="mt-4 flex items-center gap-1 border-t border-slate-100 pt-3"
          role="tablist"
          aria-label="Meeting sections"
        >
          {[
            { id: 'overview', label: 'Overview' },
            {
              id: 'intelligence',
              label: 'Intelligence',
              dot: analysis?.status === 'completed',
            },
            {
              id: 'transcript',
              label: 'Transcript',
              count: transcript?.segments?.length,
            },
          ].map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium transition-colors ${
                  isActive
                    ? 'bg-indigo-600 text-white shadow-2xs'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <span>{tab.label}</span>
                {tab.dot && (
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      isActive ? 'bg-emerald-300' : 'bg-emerald-500'
                    }`}
                  />
                )}
                {typeof tab.count === 'number' && tab.count > 0 && (
                  <span
                    className={`rounded-full px-1.5 py-0.2 text-[10px] tabular-nums ${
                      isActive
                        ? 'bg-indigo-500 text-white'
                        : 'bg-slate-200/80 text-slate-700'
                    }`}
                  >
                    {tab.count}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {integrationBanner && (
        <div className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
          <span>{integrationBanner}</span>
          <button
            type="button"
            onClick={() => setIntegrationBanner(null)}
            className="underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Overview Tab: Metadata + Video Frames + Visual Understanding */}
      {activeTab === 'overview' && (
        <div className="space-y-4">
          {/* Metadata Grid */}
          <section className="saas-card p-4 sm:p-5">
            <h2 className="text-sm font-semibold text-slate-900">Meeting Metadata</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              File and storage details for this uploaded recording.
            </p>

            <dl className="mt-3.5 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3">
                <dt className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                  {isVideo ? (
                    <FileVideo className="h-3.5 w-3.5 text-violet-500" />
                  ) : (
                    <FileAudio className="h-3.5 w-3.5 text-indigo-500" />
                  )}
                  Media Type
                </dt>
                <dd className="mt-1 text-sm font-semibold capitalize text-slate-900">
                  {selectedMeeting.media_type}
                </dd>
              </div>

              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3">
                <dt className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                  <FileText className="h-3.5 w-3.5 text-slate-400" />
                  Original Filename
                </dt>
                <dd
                  className="mt-1 truncate text-sm font-semibold text-slate-900"
                  title={selectedMeeting.original_filename}
                >
                  {selectedMeeting.original_filename}
                </dd>
              </div>

              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3">
                <dt className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                  <HardDrive className="h-3.5 w-3.5 text-slate-400" />
                  File Size
                </dt>
                <dd className="mt-1 text-sm font-semibold tabular-nums text-slate-900">
                  {formatFileSize(selectedMeeting.file_size_bytes)}
                  <span className="ml-1.5 text-xs font-normal text-slate-500">
                    ({selectedMeeting.file_size_bytes.toLocaleString()} bytes)
                  </span>
                </dd>
              </div>

              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3">
                <dt className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                  <Calendar className="h-3.5 w-3.5 text-slate-400" />
                  Upload Date
                </dt>
                <dd className="mt-1 text-sm font-semibold tabular-nums text-slate-900">
                  {formatMeetingDate(selectedMeeting.created_at)}
                </dd>
              </div>

              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3">
                <dt className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                  <Clock className="h-3.5 w-3.5 text-slate-400" />
                  Duration
                </dt>
                <dd className="mt-1 text-sm font-semibold tabular-nums text-slate-900">
                  {formatDuration(selectedMeeting.duration_seconds)}
                </dd>
              </div>

              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3">
                <dt className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                  <Info className="h-3.5 w-3.5 text-slate-400" />
                  MIME Type &amp; ID
                </dt>
                <dd className="mt-1 text-sm font-semibold text-slate-900">
                  {selectedMeeting.mime_type}
                  <span className="ml-1.5 text-xs font-normal text-slate-500">
                    • #{selectedMeeting.id}
                  </span>
                </dd>
              </div>
            </dl>
          </section>

          {/* Video Frame Extraction Section (Video Meetings Only) */}
          <VideoFramesSection
            meeting={selectedMeeting}
            videoFramesData={videoFramesData}
            isLoading={isLoadingVideoFrames}
            isStarting={isStartingFrameExtraction}
            error={videoFramesError}
            requestedFrameId={requestedFrameId}
            onTriggerExtraction={() => void triggerFrameExtraction(selectedMeeting.id)}
          />

          {/* Visual Understanding Section (Video Meetings Only) */}
          <VisualUnderstandingSection
            meeting={selectedMeeting}
            visualAnalysisData={visualAnalysisData}
            hasExtractedFrames={
              (videoFramesData?.frames?.length ?? 0) > 0 &&
              (videoFramesData?.video_processing_status ?? selectedMeeting.video_processing_status) ===
                'completed'
            }
            isLoading={isLoadingVisualAnalysis}
            isStarting={isStartingVisualAnalysis}
            error={visualAnalysisError}
            onTriggerVisualAnalysis={() => void triggerVisualAnalysis(selectedMeeting.id)}
          />
        </div>
      )}

      {/* Intelligence Tab */}
      {activeTab === 'intelligence' && (
        <div className="space-y-4">
          <MeetingAnalysisSection
            analysis={analysis}
            hasUsableTranscript={hasUsableTranscript}
            isLoading={isLoadingAnalysis}
            isStarting={isStartingAnalysis}
            error={analysisError}
            onStartAnalysis={() => void triggerAnalysis(selectedMeeting.id)}
            onJumpToSegment={handleJumpToSegment}
            createdActionItemIds={createdActionItemIds}
            onCreateTaskFromActionItem={(item, index) => {
              const descParts = [];
              if (item.responsible_person) {
                descParts.push(`Responsible: ${item.responsible_person}`);
              }
              if (item.due_date) {
                descParts.push(`Mentioned Due Date: ${item.due_date}`);
              }
              if (item.transcript_segment_ids?.length) {
                descParts.push(`Transcript Segments: #${item.transcript_segment_ids.join(', #')}`);
              }
              if (item.start_time !== null) {
                descParts.push(`Timestamp: ${formatTimestamp(item.start_time)}`);
              }
              descParts.push(`Source Meeting: ${selectedMeeting.title}`);

              const parsedDue =
                item.due_date && !Number.isNaN(Date.parse(item.due_date))
                  ? new Date(item.due_date).toISOString()
                  : null;

              const priorityMap = {
                high: 'High',
                medium: 'Medium',
                low: 'Low',
              };

              setTaskModalInitials({
                title: item.text.slice(0, 240),
                description: descParts.join('\n'),
                priority: item.priority ? priorityMap[item.priority] : 'Medium',
                status: 'Todo',
                due_date: parsedDue,
                source_type: 'Meeting',
                meeting_id: selectedMeeting.id,
                meeting_action_item_id: `action_${index}`,
              });
            }}
            onCreateNoteFromMeeting={(title, content) => {
              setNoteModalInitials({
                title: `${selectedMeeting.title} — ${title}`.slice(0, 240),
                content,
                note_type: 'Meeting',
                meeting_id: selectedMeeting.id,
              });
            }}
            onCreateCalendarEventFromMeeting={(title, description) => {
              const start = new Date(Date.now() + 24 * 60 * 60 * 1000);
              start.setMinutes(0, 0, 0);
              const end = new Date(start.getTime() + 60 * 60 * 1000);
              setEventModalInitials({
                title: `${selectedMeeting.title}: ${title}`.slice(0, 240),
                description,
                start_datetime: start.toISOString(),
                end_datetime: end.toISOString(),
                event_type: 'Meeting',
                source_type: 'Meeting',
                meeting_id: selectedMeeting.id,
                reminder_minutes: 15,
              });
            }}
          />

          <MultimodalUnderstandingSection
            meeting={selectedMeeting}
            fusionData={multimodalFusionData}
            hasSourceData={
              hasUsableTranscript ||
              (visualAnalysisData?.observations?.some((o) => o.analysis_status === 'completed') ??
                false)
            }
            isLoading={isLoadingMultimodalFusion}
            isStarting={isStartingMultimodalFusion}
            error={multimodalFusionError}
            highlightedInsightId={highlightedInsightId}
            onTriggerFusion={() => void triggerMultimodalFusion(selectedMeeting.id)}
            onJumpToSegment={handleJumpToSegment}
          />
        </div>
      )}

      {/* Transcript Tab */}
      {activeTab === 'transcript' && (
        <section className="saas-card space-y-3 p-4 sm:p-5">
        <div className="flex flex-col gap-3 border-b border-slate-100 pb-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <MessageSquareText className="h-4 w-4 text-indigo-600" />
              <h2 className="text-base font-semibold text-slate-900">Transcript</h2>
            </div>
            <p className="mt-0.5 text-xs text-slate-500">
              {transcript
                ? `${transcript.segments.length} timestamped segments • Language: ${transcript.language ?? 'unknown'} • Model: ${transcript.model_name}`
                : 'Timestamped speech-to-text transcript generated locally via Faster-Whisper.'}
            </p>
          </div>

          {!transcript && !isTranscribing && (
            <button
              type="button"
              onClick={() => void triggerTranscription(selectedMeeting.id)}
              className="inline-flex w-fit items-center gap-2 rounded-lg border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-medium text-indigo-700 transition-colors hover:bg-indigo-100"
            >
              Transcribe Meeting
            </button>
          )}

          {hasUsableTranscript && (
            <div className="flex flex-wrap items-center gap-2">
              {selectedMeeting.embedding_status === 'completed' && (
                <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700 ring-1 ring-inset ring-emerald-600/20">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Indexed for AI Chat
                </span>
              )}
              {(selectedMeeting.embedding_status === 'pending' ||
                selectedMeeting.embedding_status === 'processing' ||
                isStartingIndexing) && (
                <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-700 ring-1 ring-inset ring-amber-600/20">
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Indexing...
                </span>
              )}
              <button
                type="button"
                disabled={
                  isStartingIndexing ||
                  selectedMeeting.embedding_status === 'pending' ||
                  selectedMeeting.embedding_status === 'processing'
                }
                onClick={() => void triggerIndexing(selectedMeeting.id)}
                className="inline-flex w-fit items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-2xs transition-colors hover:bg-slate-50 disabled:opacity-50"
              >
                <Database className="h-3.5 w-3.5 text-indigo-600" />
                {selectedMeeting.embedding_status === 'completed'
                  ? 'Re-index for AI Chat'
                  : 'Index for AI Chat'}
              </button>
            </div>
          )}
        </div>

        {(indexingError ||
          (selectedMeeting.embedding_status === 'failed' &&
            selectedMeeting.embedding_error)) && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>
              {indexingError ?? `Indexing failed: ${selectedMeeting.embedding_error}`}
            </span>
          </div>
        )}

        {transcriptError && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{transcriptError}</span>
          </div>
        )}

        {isLoadingTranscript && !transcript ? (
          <div className="space-y-2.5">
            {[1, 2, 3].map((idx) => (
              <div key={idx} className="h-12 animate-pulse rounded-lg bg-slate-100" />
            ))}
          </div>
        ) : isTranscribing ? (
          <div className="flex items-center gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-4 text-xs text-amber-800">
            <Loader2 className="h-4 w-4 animate-spin text-amber-600" />
            <span>Transcription is in progress... Segments will appear automatically when ready.</span>
          </div>
        ) : !transcript || transcript.segments.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50/70 px-4 py-8 text-center text-xs text-slate-500">
            {selectedMeeting.processing_status === 'failed' && selectedMeeting.processing_error
              ? `Transcription failed: ${selectedMeeting.processing_error}`
              : 'No transcript available yet. Click "Transcribe Meeting" above to generate timestamped segments.'}
          </div>
        ) : (
          <div className="space-y-3">
            <div className="relative">
              <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                type="search"
                value={transcriptQuery}
                onChange={(e) => setTranscriptQuery(e.target.value)}
                placeholder="Filter transcript segments by keyword..."
                aria-label="Filter transcript segments"
                className="saas-input py-1.5 pl-8 text-xs"
              />
            </div>
            <div className="max-h-[calc(100dvh-22rem)] min-h-[260px] space-y-2 overflow-y-auto pr-1">
              {transcript.segments
                .filter((segment) => {
                  const q = transcriptQuery.trim().toLowerCase();
                  return !q || segment.text.toLowerCase().includes(q);
                })
                .map((segment) => {
                  const isHighlighted = highlightedSegmentId === segment.id;
                  return (
                    <div
                      key={segment.id}
                      id={`transcript-segment-${segment.id}`}
                      className={`flex flex-col gap-1.5 rounded-lg border px-3.5 py-2.5 transition-all sm:flex-row sm:items-start sm:gap-4 ${
                        isHighlighted
                          ? 'border-indigo-400 bg-indigo-50/90 ring-2 ring-indigo-300/80'
                          : 'border-slate-100 bg-slate-50/60 hover:border-slate-200 hover:bg-white'
                      }`}
                    >
                      <div className="flex shrink-0 items-center gap-2 sm:w-40">
                        <span className="rounded bg-slate-200/80 px-1.5 py-0.5 text-[11px] font-semibold tabular-nums text-slate-700">
                          #{segment.id}
                        </span>
                        <span className="text-[11px] font-medium tabular-nums text-slate-500">
                          {formatTimestamp(segment.start)} – {formatTimestamp(segment.end)}
                        </span>
                      </div>
                      <p className="text-sm leading-relaxed text-slate-800">
                        {segment.text}
                      </p>
                    </div>
                  );
                })}
            </div>
          </div>
        )}
        </section>
      )}

      {/* Delete Confirmation Modal */}
      <DeleteMeetingModal
        isOpen={isDeleteOpen}
        meetingTitle={selectedMeeting.title}
        isDeleting={isDeletingId === selectedMeeting.id}
        error={deleteError}
        onCancel={() => {
          setDeleteError(null);
          setIsDeleteOpen(false);
        }}
        onConfirm={() => void handleConfirmDelete()}
      />

      <CreateTaskModal
        isOpen={taskModalInitials !== null}
        onClose={() => setTaskModalInitials(null)}
        initialValues={taskModalInitials ?? undefined}
        modalTitle="Create Task from Action Item"
        onSubmit={async (payload) => {
          const created = await addTask(payload);
          if (created.meeting_action_item_id) {
            setCreatedActionItemIds((prev) => {
              const next = new Set(prev);
              next.add(created.meeting_action_item_id);
              return next;
            });
          }
          setIntegrationBanner(`Task "${created.title}" created and linked to this meeting.`);
        }}
      />

      <CreateNoteModal
        isOpen={noteModalInitials !== null}
        onClose={() => setNoteModalInitials(null)}
        initialValues={noteModalInitials ?? undefined}
        modalTitle="Create Smart Note from Meeting"
        onSubmit={async (payload) => {
          const created = await addNote(payload);
          setIntegrationBanner(`Smart note "${created.title}" saved and linked to this meeting.`);
        }}
      />

      <CreateEventModal
        isOpen={eventModalInitials !== null}
        onClose={() => setEventModalInitials(null)}
        initialValues={eventModalInitials ?? undefined}
        modalTitle="Schedule Calendar Event from Meeting"
        onSubmit={async (payload) => {
          const created = await addEvent(payload);
          setIntegrationBanner(`Calendar event "${created.title}" scheduled.`);
        }}
      />
    </div>
  );
}
