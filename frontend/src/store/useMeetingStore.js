import { create } from 'zustand';
import {
  deleteMeeting,
  extractMeetingErrorMessage,
  fetchMeetingAnalysis,
  fetchMeetingById,
  fetchMeetingMultimodalFusion,
  fetchMeetingTranscript,
  fetchMeetingVideoFrames,
  fetchMeetingVisualAnalysis,
  fetchMeetings,
  startMeetingAnalysis,
  startMeetingIndexing,
  startMeetingMultimodalFusion,
  startMeetingTranscription,
  startMeetingVisualAnalysis,
  startVideoFrameExtraction,
} from '../services/meetingApi';

export const useMeetingStore = create((set, get) => ({
  meetings: [],
  total: 0,
  selectedMeeting: null,
  transcript: null,
  analysis: null,
  videoFramesData: null,
  visualAnalysisData: null,
  multimodalFusionData: null,
  isLoading: false,
  isLoadingDetail: false,
  isLoadingTranscript: false,
  isLoadingAnalysis: false,
  isLoadingVideoFrames: false,
  isLoadingVisualAnalysis: false,
  isLoadingMultimodalFusion: false,
  isStartingTranscription: false,
  isStartingAnalysis: false,
  isStartingIndexing: false,
  isStartingFrameExtraction: false,
  isStartingVisualAnalysis: false,
  isStartingMultimodalFusion: false,
  isDeletingId: null,
  error: null,
  detailError: null,
  transcriptError: null,
  analysisError: null,
  indexingError: null,
  videoFramesError: null,
  visualAnalysisError: null,
  multimodalFusionError: null,

  loadMeetings: async () => {
    set({ isLoading: true, error: null });
    try {
      const data = await fetchMeetings();
      set({
        meetings: data.items,
        total: data.total,
        isLoading: false,
        error: null,
      });
    } catch (err) {
      set({
        isLoading: false,
        error: extractMeetingErrorMessage(err, 'Failed to load meetings.'),
      });
    }
  },

  loadMeetingById: async (meetingId, silent = false) => {
    if (!silent) {
      set({ isLoadingDetail: true, detailError: null, selectedMeeting: null });
    }
    try {
      const meeting = await fetchMeetingById(meetingId);
      set({
        selectedMeeting: meeting,
        isLoadingDetail: false,
        detailError: null,
      });
    } catch (err) {
      set({
        selectedMeeting: silent ? get().selectedMeeting : null,
        isLoadingDetail: false,
        detailError: extractMeetingErrorMessage(err, 'Failed to load meeting details.'),
      });
    }
  },

  loadTranscript: async (meetingId, silent = false) => {
    if (!silent) {
      set({ isLoadingTranscript: true, transcriptError: null });
    }
    try {
      const transcript = await fetchMeetingTranscript(meetingId);
      set({
        transcript,
        isLoadingTranscript: false,
        transcriptError: null,
      });
    } catch (err) {
      set({
        isLoadingTranscript: false,
        transcriptError: extractMeetingErrorMessage(err, 'Failed to load meeting transcript.'),
      });
    }
  },

  loadAnalysis: async (meetingId, silent = false) => {
    if (!silent) {
      set({ isLoadingAnalysis: true, analysisError: null });
    }
    try {
      const analysis = await fetchMeetingAnalysis(meetingId);
      set({
        analysis,
        isLoadingAnalysis: false,
        analysisError: null,
      });
      return analysis;
    } catch (err) {
      set({
        isLoadingAnalysis: false,
        analysisError: extractMeetingErrorMessage(err, 'Failed to load meeting analysis.'),
      });
      return null;
    }
  },

  triggerTranscription: async (meetingId) => {
    set({ isStartingTranscription: true, transcriptError: null });
    try {
      await startMeetingTranscription(meetingId);
      await get().loadMeetingById(meetingId, true);
      set({ isStartingTranscription: false });
    } catch (err) {
      set({
        isStartingTranscription: false,
        transcriptError: extractMeetingErrorMessage(err, 'Failed to start transcription.'),
      });
    }
  },

  triggerAnalysis: async (meetingId) => {
    const current = get().analysis;
    if (get().isStartingAnalysis || current?.status === 'processing') {
      return;
    }
    set({ isStartingAnalysis: true, analysisError: null });
    try {
      await startMeetingAnalysis(meetingId);
      const updated = await fetchMeetingAnalysis(meetingId);
      set({
        analysis: updated,
        isStartingAnalysis: false,
        analysisError: null,
      });
    } catch (err) {
      set({
        isStartingAnalysis: false,
        analysisError: extractMeetingErrorMessage(err, 'Failed to start meeting analysis.'),
      });
    }
  },

  triggerIndexing: async (meetingId) => {
    if (get().isStartingIndexing) {
      return;
    }
    set({ isStartingIndexing: true, indexingError: null });
    try {
      await startMeetingIndexing(meetingId);
      await get().loadMeetingById(meetingId, true);
      set({ isStartingIndexing: false });
    } catch (err) {
      set({
        isStartingIndexing: false,
        indexingError: extractMeetingErrorMessage(err, 'Failed to start meeting indexing.'),
      });
    }
  },

  loadVideoFrames: async (meetingId, silent = false) => {
    if (!silent) {
      set({ isLoadingVideoFrames: true, videoFramesError: null });
    }
    try {
      const data = await fetchMeetingVideoFrames(meetingId);
      set({
        videoFramesData: data,
        isLoadingVideoFrames: false,
        videoFramesError: null,
      });
    } catch (err) {
      set({
        isLoadingVideoFrames: false,
        videoFramesError: extractMeetingErrorMessage(err, 'Failed to load extracted video frames.'),
      });
    }
  },

  triggerFrameExtraction: async (meetingId, options) => {
    if (get().isStartingFrameExtraction) {
      return;
    }
    set({ isStartingFrameExtraction: true, videoFramesError: null });
    try {
      await startVideoFrameExtraction(meetingId, options);
      await get().loadMeetingById(meetingId, true);
      await get().loadVideoFrames(meetingId, true);
      set({ isStartingFrameExtraction: false });
    } catch (err) {
      set({
        isStartingFrameExtraction: false,
        videoFramesError: extractMeetingErrorMessage(
          err,
          'Failed to start video frame extraction.'
        ),
      });
    }
  },

  loadVisualAnalysis: async (meetingId, silent = false) => {
    if (!silent) {
      set({ isLoadingVisualAnalysis: true, visualAnalysisError: null });
    }
    try {
      const data = await fetchMeetingVisualAnalysis(meetingId);
      set({
        visualAnalysisData: data,
        isLoadingVisualAnalysis: false,
        visualAnalysisError: null,
      });
    } catch (err) {
      set({
        isLoadingVisualAnalysis: false,
        visualAnalysisError: extractMeetingErrorMessage(
          err,
          'Failed to load visual meeting analysis.'
        ),
      });
    }
  },

  triggerVisualAnalysis: async (meetingId) => {
    if (get().isStartingVisualAnalysis) {
      return;
    }
    set({ isStartingVisualAnalysis: true, visualAnalysisError: null });
    try {
      await startMeetingVisualAnalysis(meetingId);
      await get().loadMeetingById(meetingId, true);
      await get().loadVisualAnalysis(meetingId, true);
      set({ isStartingVisualAnalysis: false });
    } catch (err) {
      set({
        isStartingVisualAnalysis: false,
        visualAnalysisError: extractMeetingErrorMessage(
          err,
          'Failed to start visual meeting analysis.'
        ),
      });
    }
  },

  loadMultimodalFusion: async (meetingId, silent = false) => {
    if (!silent) {
      set({ isLoadingMultimodalFusion: true, multimodalFusionError: null });
    }
    try {
      const data = await fetchMeetingMultimodalFusion(meetingId);
      set({
        multimodalFusionData: data,
        isLoadingMultimodalFusion: false,
        multimodalFusionError: null,
      });
    } catch (err) {
      set({
        isLoadingMultimodalFusion: false,
        multimodalFusionError: extractMeetingErrorMessage(
          err,
          'Failed to load multimodal understanding insights.'
        ),
      });
    }
  },

  triggerMultimodalFusion: async (meetingId) => {
    if (get().isStartingMultimodalFusion) {
      return;
    }
    set({ isStartingMultimodalFusion: true, multimodalFusionError: null });
    try {
      await startMeetingMultimodalFusion(meetingId);
      await get().loadMeetingById(meetingId, true);
      await get().loadMultimodalFusion(meetingId, true);
      set({ isStartingMultimodalFusion: false });
    } catch (err) {
      set({
        isStartingMultimodalFusion: false,
        multimodalFusionError: extractMeetingErrorMessage(
          err,
          'Failed to start multimodal audio+video fusion.'
        ),
      });
    }
  },

  removeMeeting: async (meetingId) => {
    set({ isDeletingId: meetingId, error: null });
    try {
      await deleteMeeting(meetingId);
      const currentSelected = get().selectedMeeting;
      set({
        selectedMeeting: currentSelected?.id === meetingId ? null : currentSelected,
        isDeletingId: null,
      });
      await get().loadMeetings();
    } catch (err) {
      const message = extractMeetingErrorMessage(err, 'Failed to delete meeting.');
      set({ isDeletingId: null, error: message });
      throw new Error(message);
    }
  },

  clearSelectedMeeting: () =>
    set({
      selectedMeeting: null,
      transcript: null,
      analysis: null,
      videoFramesData: null,
      visualAnalysisData: null,
      multimodalFusionData: null,
      detailError: null,
      transcriptError: null,
      analysisError: null,
      videoFramesError: null,
      visualAnalysisError: null,
      multimodalFusionError: null,
      isStartingTranscription: false,
      isStartingAnalysis: false,
      isStartingFrameExtraction: false,
      isStartingVisualAnalysis: false,
      isStartingMultimodalFusion: false,
    }),

  clearMeetings: () =>
    set({
      meetings: [],
      total: 0,
      selectedMeeting: null,
      transcript: null,
      analysis: null,
      videoFramesData: null,
      visualAnalysisData: null,
      multimodalFusionData: null,
      isLoading: false,
      isLoadingDetail: false,
      isLoadingTranscript: false,
      isLoadingAnalysis: false,
      isLoadingVideoFrames: false,
      isLoadingVisualAnalysis: false,
      isLoadingMultimodalFusion: false,
      isStartingTranscription: false,
      isStartingAnalysis: false,
      isStartingFrameExtraction: false,
      isStartingVisualAnalysis: false,
      isStartingMultimodalFusion: false,
      isDeletingId: null,
      error: null,
      detailError: null,
      transcriptError: null,
      analysisError: null,
      videoFramesError: null,
      visualAnalysisError: null,
      multimodalFusionError: null,
    }),

  clearError: () => set({ error: null }),
}));
