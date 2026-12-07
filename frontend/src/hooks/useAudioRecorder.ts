import { useCallback, useEffect, useRef, useState } from 'react';

export type RecordingStatus = 'idle' | 'recording' | 'paused' | 'recorded';

interface RecorderFormat {
  mimeType?: string;
  baseMime: string;
  extension: string;
}

const PREFERRED_RECORDER_FORMATS: RecorderFormat[] = [
  { mimeType: 'audio/webm;codecs=opus', baseMime: 'audio/webm', extension: '.webm' },
  { mimeType: 'audio/webm', baseMime: 'audio/webm', extension: '.webm' },
  { mimeType: 'audio/ogg;codecs=opus', baseMime: 'audio/ogg', extension: '.ogg' },
  { mimeType: 'audio/ogg', baseMime: 'audio/ogg', extension: '.ogg' },
  { mimeType: 'audio/mp4', baseMime: 'audio/mp4', extension: '.m4a' },
];

function selectSupportedRecorderFormat(): RecorderFormat {
  if (typeof MediaRecorder === 'undefined') {
    return { baseMime: 'audio/webm', extension: '.webm' };
  }
  if (typeof MediaRecorder.isTypeSupported !== 'function') {
    return { baseMime: 'audio/webm', extension: '.webm' };
  }
  for (const format of PREFERRED_RECORDER_FORMATS) {
    if (format.mimeType && MediaRecorder.isTypeSupported(format.mimeType)) {
      return format;
    }
  }
  return { baseMime: 'audio/webm', extension: '.webm' };
}

function resolveOutputFormat(
  recorderMimeType: string | undefined,
  fallback: RecorderFormat
): { baseMime: string; extension: string } {
  const normalized = (recorderMimeType || '').split(';')[0].trim().toLowerCase();
  if (normalized === 'audio/ogg' || normalized === 'application/ogg') {
    return { baseMime: 'audio/ogg', extension: '.ogg' };
  }
  if (normalized === 'audio/mp4' || normalized === 'audio/x-m4a' || normalized === 'audio/m4a') {
    return { baseMime: 'audio/mp4', extension: '.m4a' };
  }
  if (normalized === 'audio/wav' || normalized === 'audio/x-wav' || normalized === 'audio/wave') {
    return { baseMime: 'audio/wav', extension: '.wav' };
  }
  if (normalized === 'audio/webm' || normalized === 'video/webm') {
    return { baseMime: 'audio/webm', extension: '.webm' };
  }
  return { baseMime: fallback.baseMime, extension: fallback.extension };
}

function getMicrophoneErrorMessage(err: unknown): string {
  if (err instanceof DOMException) {
    switch (err.name) {
      case 'NotAllowedError':
      case 'PermissionDeniedError':
        return 'Microphone permission was denied. Please allow microphone access in your browser settings and try again.';
      case 'NotFoundError':
      case 'DevicesNotFoundError':
        return 'No microphone was found. Please connect a microphone or upload an audio file instead.';
      case 'NotReadableError':
      case 'TrackStartError':
        return 'Your microphone is currently in use by another application or could not be accessed.';
      case 'SecurityError':
        return 'Microphone access requires a secure (HTTPS or localhost) connection.';
      default:
        return err.message || 'Could not access the microphone.';
    }
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return 'Could not start microphone recording.';
}

export function isMediaRecordingSupported(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof navigator !== 'undefined' &&
    Boolean(navigator.mediaDevices?.getUserMedia) &&
    typeof MediaRecorder !== 'undefined'
  );
}

export interface UseAudioRecorderResult {
  isSupported: boolean;
  status: RecordingStatus;
  durationSeconds: number;
  recordedFile: File | null;
  previewUrl: string | null;
  error: string | null;
  startRecording: () => Promise<void>;
  pauseRecording: () => void;
  resumeRecording: () => void;
  stopRecording: () => void;
  discardRecording: () => void;
  resetRecorder: () => void;
}

export function useAudioRecorder(): UseAudioRecorderResult {
  const [status, setStatus] = useState<RecordingStatus>('idle');
  const [durationSeconds, setDurationSeconds] = useState(0);
  const [recordedFile, setRecordedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const previewUrlRef = useRef<string | null>(null);
  const isDiscardingRef = useRef(false);

  const isSupported = isMediaRecordingSupported();

  const clearTimer = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const startTimer = useCallback(() => {
    clearTimer();
    timerRef.current = window.setInterval(() => {
      setDurationSeconds((prev) => prev + 1);
    }, 1000);
  }, [clearTimer]);

  const stopStreamTracks = useCallback(() => {
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }
  }, []);

  const revokePreview = useCallback(() => {
    if (previewUrlRef.current) {
      URL.revokeObjectURL(previewUrlRef.current);
      previewUrlRef.current = null;
    }
    setPreviewUrl(null);
  }, []);

  const cleanupRecorderResources = useCallback(() => {
    clearTimer();
    const recorder = mediaRecorderRef.current;
    if (recorder) {
      recorder.ondataavailable = null;
      recorder.onstop = null;
      recorder.onerror = null;
      if (recorder.state !== 'inactive') {
        try {
          recorder.stop();
        } catch {
          // Ignore errors when stopping an already-closing recorder
        }
      }
      mediaRecorderRef.current = null;
    }
    stopStreamTracks();
    chunksRef.current = [];
  }, [clearTimer, stopStreamTracks]);

  const resetRecorder = useCallback(() => {
    isDiscardingRef.current = true;
    cleanupRecorderResources();
    revokePreview();
    setRecordedFile(null);
    setDurationSeconds(0);
    setError(null);
    setStatus('idle');
  }, [cleanupRecorderResources, revokePreview]);

  useEffect(() => {
    return () => {
      isDiscardingRef.current = true;
      cleanupRecorderResources();
      revokePreview();
    };
  }, [cleanupRecorderResources, revokePreview]);

  const startRecording = useCallback(async () => {
    if (!isSupported) {
      setError(
        'In-browser microphone recording is not supported in this browser. Please upload an audio or video file instead.'
      );
      return;
    }

    isDiscardingRef.current = false;
    cleanupRecorderResources();
    revokePreview();
    setRecordedFile(null);
    setDurationSeconds(0);
    setError(null);

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;

      const selectedFormat = selectSupportedRecorderFormat();
      const recorder = selectedFormat.mimeType
        ? new MediaRecorder(stream, { mimeType: selectedFormat.mimeType })
        : new MediaRecorder(stream);

      mediaRecorderRef.current = recorder;
      chunksRef.current = [];

      recorder.ondataavailable = (event: BlobEvent) => {
        if (event.data && event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      recorder.onerror = () => {
        clearTimer();
        stopStreamTracks();
        mediaRecorderRef.current = null;
        chunksRef.current = [];
        setStatus('idle');
        setError('An error occurred while recording audio. Please try again.');
      };

      recorder.onstop = () => {
        clearTimer();
        stopStreamTracks();
        mediaRecorderRef.current = null;

        if (isDiscardingRef.current) {
          chunksRef.current = [];
          return;
        }

        const { baseMime, extension } = resolveOutputFormat(
          recorder.mimeType || selectedFormat.mimeType,
          selectedFormat
        );
        const blob = new Blob(chunksRef.current, { type: baseMime });
        chunksRef.current = [];

        if (blob.size === 0) {
          setStatus('idle');
          setError('Recorded audio was empty. Please check your microphone and try again.');
          return;
        }

        const timestamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
        const file = new File([blob], `meeting-recording-${timestamp}${extension}`, {
          type: baseMime,
        });
        const objectUrl = URL.createObjectURL(blob);
        previewUrlRef.current = objectUrl;
        setPreviewUrl(objectUrl);
        setRecordedFile(file);
        setStatus('recorded');
      };

      recorder.start(1000);
      setStatus('recording');
      startTimer();
    } catch (err) {
      cleanupRecorderResources();
      setStatus('idle');
      setError(getMicrophoneErrorMessage(err));
    }
  }, [
    cleanupRecorderResources,
    clearTimer,
    isSupported,
    revokePreview,
    startTimer,
    stopStreamTracks,
  ]);

  const pauseRecording = useCallback(() => {
    const recorder = mediaRecorderRef.current;
    if (!recorder || recorder.state !== 'recording') {
      return;
    }
    recorder.pause();
    clearTimer();
    setStatus('paused');
  }, [clearTimer]);

  const resumeRecording = useCallback(() => {
    const recorder = mediaRecorderRef.current;
    if (!recorder || recorder.state !== 'paused') {
      return;
    }
    recorder.resume();
    startTimer();
    setStatus('recording');
  }, [startTimer]);

  const stopRecording = useCallback(() => {
    const recorder = mediaRecorderRef.current;
    if (!recorder || recorder.state === 'inactive') {
      return;
    }
    clearTimer();
    recorder.stop();
  }, [clearTimer]);

  const discardRecording = useCallback(() => {
    resetRecorder();
  }, [resetRecorder]);

  return {
    isSupported,
    status,
    durationSeconds,
    recordedFile,
    previewUrl,
    error,
    startRecording,
    pauseRecording,
    resumeRecording,
    stopRecording,
    discardRecording,
    resetRecorder,
  };
}
