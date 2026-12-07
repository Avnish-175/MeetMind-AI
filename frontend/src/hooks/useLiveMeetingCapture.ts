import { useCallback, useEffect, useRef, useState } from 'react';
import {
  buildLiveSessionWsUrl,
  cancelLiveSession,
  createLiveSession,
  finalizeLiveSession,
} from '../services/liveSessionApi';
import { extractMeetingErrorMessage } from '../services/meetingApi';
import type {
  LiveCaptureMode,
  LiveSessionFinalizeResponse,
  LiveWsServerMessage,
} from '../types/liveSession';
import type { TranscriptSegment } from '../types/meeting';

const TARGET_SAMPLE_RATE = 16000;

export type LiveSessionState =
  | 'idle'
  | 'connecting'
  | 'live'
  | 'paused'
  | 'disconnected'
  | 'finalizing'
  | 'completed';

export function isLiveAudioCaptureSupported(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof navigator !== 'undefined' &&
    Boolean(navigator.mediaDevices?.getUserMedia) &&
    typeof WebSocket !== 'undefined' &&
    (typeof AudioContext !== 'undefined' ||
      typeof (window as unknown as { webkitAudioContext?: typeof AudioContext })
        .webkitAudioContext !== 'undefined')
  );
}

export function isTabAudioCaptureSupported(): boolean {
  return (
    isLiveAudioCaptureSupported() &&
    Boolean(navigator.mediaDevices?.getDisplayMedia)
  );
}

function downsampleToInt16Pcm(
  inputBuffer: Float32Array,
  inputSampleRate: number,
  outputSampleRate: number
): ArrayBuffer {
  if (inputSampleRate === outputSampleRate) {
    const pcm = new Int16Array(inputBuffer.length);
    for (let i = 0; i < inputBuffer.length; i += 1) {
      const clamped = Math.max(-1, Math.min(1, inputBuffer[i]));
      pcm[i] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
    }
    return pcm.buffer;
  }

  const ratio = inputSampleRate / outputSampleRate;
  const outputLength = Math.max(1, Math.floor(inputBuffer.length / ratio));
  const pcm = new Int16Array(outputLength);

  let offsetResult = 0;
  let offsetBuffer = 0;
  while (offsetResult < outputLength) {
    const nextOffsetBuffer = Math.min(
      inputBuffer.length,
      Math.round((offsetResult + 1) * ratio)
    );
    let accum = 0;
    let count = 0;
    for (let i = offsetBuffer; i < nextOffsetBuffer; i += 1) {
      accum += inputBuffer[i];
      count += 1;
    }
    const sample = count > 0 ? accum / count : 0;
    const clamped = Math.max(-1, Math.min(1, sample));
    pcm[offsetResult] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
    offsetResult += 1;
    offsetBuffer = nextOffsetBuffer;
  }

  return pcm.buffer;
}

function formatCaptureError(err: unknown, mode: LiveCaptureMode): string {
  if (err instanceof DOMException) {
    switch (err.name) {
      case 'NotAllowedError':
      case 'PermissionDeniedError':
        return mode === 'tab_audio'
          ? 'Tab sharing or audio permission was canceled. Click "Share Meeting Tab" and select a browser tab with audio enabled.'
          : 'Microphone permission was denied. Please allow microphone access in your browser settings.';
      case 'NotFoundError':
      case 'DevicesNotFoundError':
        return 'No microphone device was found. Please connect a microphone and try again.';
      case 'NotReadableError':
      case 'TrackStartError':
        return 'The audio device is busy or could not be accessed by the browser.';
      case 'AbortError':
        return 'Capture setup was canceled before starting.';
      default:
        return err.message || 'Could not access browser audio capture.';
    }
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return extractMeetingErrorMessage(err, 'Failed to start live meeting capture.');
}

export interface StartLiveSessionParams {
  title: string;
  description?: string;
  captureMode: LiveCaptureMode;
}

export interface UseLiveMeetingCaptureResult {
  isSupported: boolean;
  isTabSupported: boolean;
  state: LiveSessionState;
  sessionId: string | null;
  captureMode: LiveCaptureMode;
  durationSeconds: number;
  segments: TranscriptSegment[];
  fullText: string;
  language: string | null;
  error: string | null;
  notice: string | null;
  finalizedResult: LiveSessionFinalizeResponse | null;
  startSession: (params: StartLiveSessionParams) => Promise<void>;
  pauseSession: () => void;
  resumeSession: () => void;
  stopAndFinalize: () => Promise<LiveSessionFinalizeResponse | null>;
  cancelSession: () => Promise<void>;
  resetSession: () => void;
}

export function useLiveMeetingCapture(): UseLiveMeetingCaptureResult {
  const [state, setState] = useState<LiveSessionState>('idle');
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [captureMode, setCaptureMode] = useState<LiveCaptureMode>('microphone');
  const [durationSeconds, setDurationSeconds] = useState(0);
  const [segments, setSegments] = useState<TranscriptSegment[]>([]);
  const [fullText, setFullText] = useState('');
  const [language, setLanguage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [finalizedResult, setFinalizedResult] =
    useState<LiveSessionFinalizeResponse | null>(null);

  const sessionIdRef = useRef<string | null>(null);
  const stateRef = useRef<LiveSessionState>('idle');
  const isPausedRef = useRef(false);
  const wsRef = useRef<WebSocket | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const displayStreamRef = useRef<MediaStream | null>(null);
  const timerRef = useRef<number | null>(null);
  const intentionalCloseRef = useRef(false);

  const isSupported = isLiveAudioCaptureSupported();
  const isTabSupported = isTabAudioCaptureSupported();

  const updateState = useCallback((next: LiveSessionState) => {
    stateRef.current = next;
    setState(next);
  }, []);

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

  const stopMediaStreams = useCallback(() => {
    if (micStreamRef.current) {
      micStreamRef.current.getTracks().forEach((track) => {
        track.onended = null;
        track.stop();
      });
      micStreamRef.current = null;
    }
    if (displayStreamRef.current) {
      displayStreamRef.current.getTracks().forEach((track) => {
        track.onended = null;
        track.stop();
      });
      displayStreamRef.current = null;
    }
  }, []);

  const teardownAudioGraph = useCallback(() => {
    clearTimer();
    if (processorRef.current) {
      processorRef.current.onaudioprocess = null;
      try {
        processorRef.current.disconnect();
      } catch {
        // Ignore disconnect errors
      }
      processorRef.current = null;
    }
    if (audioContextRef.current) {
      const ctx = audioContextRef.current;
      audioContextRef.current = null;
      if (ctx.state !== 'closed') {
        void ctx.close().catch(() => {});
      }
    }
    stopMediaStreams();
  }, [clearTimer, stopMediaStreams]);

  const closeWebSocket = useCallback(() => {
    const ws = wsRef.current;
    if (ws) {
      intentionalCloseRef.current = true;
      ws.onopen = null;
      ws.onmessage = null;
      ws.onerror = null;
      ws.onclose = null;
      if (
        ws.readyState === WebSocket.OPEN ||
        ws.readyState === WebSocket.CONNECTING
      ) {
        ws.close();
      }
      wsRef.current = null;
    }
  }, []);

  const resetSession = useCallback(() => {
    closeWebSocket();
    teardownAudioGraph();
    isPausedRef.current = false;
    sessionIdRef.current = null;
    setSessionId(null);
    setDurationSeconds(0);
    setSegments([]);
    setFullText('');
    setLanguage(null);
    setError(null);
    setNotice(null);
    setFinalizedResult(null);
    updateState('idle');
  }, [closeWebSocket, teardownAudioGraph, updateState]);

  useEffect(() => {
    const handleBeforeUnload = () => {
      teardownAudioGraph();
      closeWebSocket();
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => {
      window.removeEventListener('beforeunload', handleBeforeUnload);
      teardownAudioGraph();
      closeWebSocket();
      const activeId = sessionIdRef.current;
      if (
        activeId &&
        (stateRef.current === 'live' ||
          stateRef.current === 'paused' ||
          stateRef.current === 'connecting')
      ) {
        void cancelLiveSession(activeId).catch(() => {});
      }
    };
  }, [closeWebSocket, teardownAudioGraph]);

  const startSession = useCallback(
    async ({ title, description, captureMode: requestedMode }: StartLiveSessionParams) => {
      if (!isSupported) {
        setError(
          'Live audio capture is not supported in this browser. Please use Chrome or Edge on localhost/HTTPS.'
        );
        return;
      }

      if (requestedMode === 'tab_audio' && !isTabSupported) {
        setError(
          'Browser tab audio sharing is not supported in this browser. Please use Chrome or Edge, or switch to Microphone mode.'
        );
        return;
      }

      resetSession();
      setCaptureMode(requestedMode);
      updateState('connecting');

      let acquiredMicStream: MediaStream | null = null;
      let acquiredDisplayStream: MediaStream | null = null;

      try {
        if (requestedMode === 'microphone') {
          acquiredMicStream = await navigator.mediaDevices.getUserMedia({
            audio: {
              echoCancellation: true,
              noiseSuppression: true,
              autoGainControl: true,
            },
          });
          micStreamRef.current = acquiredMicStream;
        } else {
          acquiredDisplayStream = await navigator.mediaDevices.getDisplayMedia({
            video: true,
            audio: true,
          });
          // Stop video tracks immediately; only tab audio is needed
          acquiredDisplayStream.getVideoTracks().forEach((vt) => vt.stop());

          if (acquiredDisplayStream.getAudioTracks().length === 0) {
            acquiredDisplayStream.getTracks().forEach((t) => t.stop());
            throw new Error(
              'No audio track was shared. Please choose a browser tab and enable "Share tab audio".'
            );
          }
          displayStreamRef.current = acquiredDisplayStream;

          // Capture microphone separately when permitted and mix with tab audio
          try {
            acquiredMicStream = await navigator.mediaDevices.getUserMedia({
              audio: {
                echoCancellation: true,
                noiseSuppression: true,
                autoGainControl: true,
              },
            });
            micStreamRef.current = acquiredMicStream;
          } catch {
            setNotice(
              'Microphone permission was not granted; capturing shared meeting tab audio only.'
            );
          }
        }

        const created = await createLiveSession({
          title,
          description,
          capture_mode: requestedMode,
        });
        sessionIdRef.current = created.session_id;
        setSessionId(created.session_id);

        const wsUrl = buildLiveSessionWsUrl(created.session_id, created.ws_ticket);
        intentionalCloseRef.current = false;
        const ws = new WebSocket(wsUrl);
        ws.binaryType = 'arraybuffer';
        wsRef.current = ws;

        const AudioCtx =
          window.AudioContext ||
          (window as unknown as { webkitAudioContext: typeof AudioContext })
            .webkitAudioContext;
        const audioContext = new AudioCtx({ sampleRate: TARGET_SAMPLE_RATE });
        audioContextRef.current = audioContext;
        if (audioContext.state === 'suspended') {
          await audioContext.resume();
        }

        const mixBus = audioContext.createGain();
        mixBus.gain.value = 1.0;

        if (acquiredDisplayStream) {
          const displaySource = audioContext.createMediaStreamSource(acquiredDisplayStream);
          displaySource.connect(mixBus);

          const tabAudioTrack = acquiredDisplayStream.getAudioTracks()[0];
          if (tabAudioTrack) {
            tabAudioTrack.onended = () => {
              if (stateRef.current === 'live' || stateRef.current === 'paused') {
                isPausedRef.current = true;
                clearTimer();
                if (wsRef.current?.readyState === WebSocket.OPEN) {
                  wsRef.current.send(JSON.stringify({ type: 'pause' }));
                }
                updateState('paused');
                setNotice(
                  'Tab sharing was stopped from the browser toolbar. Click "Stop & Finalize" to save your meeting.'
                );
              }
            };
          }
        }

        if (acquiredMicStream) {
          const micSource = audioContext.createMediaStreamSource(acquiredMicStream);
          micSource.connect(mixBus);

          const micTrack = acquiredMicStream.getAudioTracks()[0];
          if (micTrack) {
            micTrack.onended = () => {
              if (
                requestedMode === 'microphone' &&
                (stateRef.current === 'live' || stateRef.current === 'paused')
              ) {
                isPausedRef.current = true;
                clearTimer();
                if (wsRef.current?.readyState === WebSocket.OPEN) {
                  wsRef.current.send(JSON.stringify({ type: 'pause' }));
                }
                updateState('paused');
                setNotice(
                  'Microphone was disconnected. Click "Stop & Finalize" to save your captured audio.'
                );
              } else if (requestedMode === 'tab_audio') {
                setNotice('Microphone disconnected; continuing with shared tab audio.');
              }
            };
          }
        }

        const processor = audioContext.createScriptProcessor(4096, 1, 1);
        processorRef.current = processor;

        const silentSink = audioContext.createGain();
        silentSink.gain.value = 0;

        mixBus.connect(processor);
        processor.connect(silentSink);
        silentSink.connect(audioContext.destination);

        processor.onaudioprocess = (event: AudioProcessingEvent) => {
          if (
            isPausedRef.current ||
            !wsRef.current ||
            wsRef.current.readyState !== WebSocket.OPEN
          ) {
            return;
          }
          const inputChannel = event.inputBuffer.getChannelData(0);
          const pcmBuffer = downsampleToInt16Pcm(
            inputChannel,
            audioContext.sampleRate,
            TARGET_SAMPLE_RATE
          );
          wsRef.current.send(pcmBuffer);
        };

        ws.onopen = () => {
          isPausedRef.current = false;
          updateState('live');
          startTimer();
        };

        ws.onmessage = (event: MessageEvent) => {
          if (typeof event.data !== 'string') {
            return;
          }
          try {
            const msg = JSON.parse(event.data) as LiveWsServerMessage;
            if (msg.type === 'transcript_segments') {
              setSegments((prev) => [...prev, ...msg.segments]);
              setFullText(msg.full_text);
              if (msg.language) {
                setLanguage(msg.language);
              }
            } else if (msg.type === 'error') {
              if (msg.recoverable) {
                setNotice(msg.message);
              } else {
                setError(msg.message);
                teardownAudioGraph();
                updateState('disconnected');
              }
            }
          } catch {
            // Ignore malformed JSON frames
          }
        };

        ws.onerror = () => {
          if (!intentionalCloseRef.current && stateRef.current !== 'finalizing') {
            setError(
              'WebSocket connection error. You can still click "Stop & Finalize" to save already-streamed audio.'
            );
          }
        };

        ws.onclose = () => {
          if (
            !intentionalCloseRef.current &&
            (stateRef.current === 'live' ||
              stateRef.current === 'paused' ||
              stateRef.current === 'connecting')
          ) {
            teardownAudioGraph();
            updateState('disconnected');
            setNotice(
              'Live stream connection closed. Click "Stop & Finalize" to save the captured meeting.'
            );
          }
        };
      } catch (err) {
        teardownAudioGraph();
        closeWebSocket();
        if (sessionIdRef.current) {
          void cancelLiveSession(sessionIdRef.current).catch(() => {});
          sessionIdRef.current = null;
          setSessionId(null);
        }
        updateState('idle');
        setError(formatCaptureError(err, requestedMode));
      }
    },
    [
      clearTimer,
      closeWebSocket,
      isSupported,
      isTabSupported,
      resetSession,
      startTimer,
      teardownAudioGraph,
      updateState,
    ]
  );

  const pauseSession = useCallback(() => {
    if (stateRef.current !== 'live') {
      return;
    }
    isPausedRef.current = true;
    clearTimer();
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'pause' }));
    }
    updateState('paused');
  }, [clearTimer, updateState]);

  const resumeSession = useCallback(() => {
    if (stateRef.current !== 'paused') {
      return;
    }
    isPausedRef.current = false;
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'resume' }));
    }
    startTimer();
    updateState('live');
  }, [startTimer, updateState]);

  const stopAndFinalize = useCallback(async (): Promise<LiveSessionFinalizeResponse | null> => {
    const activeId = sessionIdRef.current;
    if (!activeId) {
      return null;
    }

    updateState('finalizing');
    setError(null);
    teardownAudioGraph();
    closeWebSocket();

    try {
      const result = await finalizeLiveSession(activeId);
      setFinalizedResult(result);
      if (result.transcript) {
        setSegments(result.transcript.segments);
        setFullText(result.transcript.full_text);
        setLanguage(result.transcript.language);
      }
      sessionIdRef.current = null;
      setSessionId(null);
      updateState('completed');
      return result;
    } catch (err) {
      const message = extractMeetingErrorMessage(
        err,
        'Failed to finalize live meeting session.'
      );
      setError(message);
      updateState('disconnected');
      return null;
    }
  }, [closeWebSocket, teardownAudioGraph, updateState]);

  const cancelSession = useCallback(async () => {
    const activeId = sessionIdRef.current;
    closeWebSocket();
    teardownAudioGraph();
    if (activeId) {
      try {
        await cancelLiveSession(activeId);
      } catch {
        // Ignore cleanup errors on cancel
      }
    }
    resetSession();
  }, [closeWebSocket, resetSession, teardownAudioGraph]);

  return {
    isSupported,
    isTabSupported,
    state,
    sessionId,
    captureMode,
    durationSeconds,
    segments,
    fullText,
    language,
    error,
    notice,
    finalizedResult,
    startSession,
    pauseSession,
    resumeSession,
    stopAndFinalize,
    cancelSession,
    resetSession,
  };
}
