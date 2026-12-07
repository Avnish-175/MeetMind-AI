import type { Meeting, MeetingTranscript, TranscriptSegment } from './meeting';

export type LiveCaptureMode = 'microphone' | 'tab_audio';

export interface LiveSessionCreatePayload {
  title: string;
  description?: string;
  capture_mode: LiveCaptureMode;
}

export interface LiveSessionCreateResponse {
  session_id: string;
  ws_ticket: string;
  expires_in_seconds: number;
  capture_mode: LiveCaptureMode;
  status: string;
  sample_rate: number;
}

export interface LiveSessionStatusResponse {
  session_id: string;
  title: string;
  description: string | null;
  capture_mode: LiveCaptureMode;
  status: string;
  duration_seconds: number;
  language: string | NoneOrString;
  segments: TranscriptSegment[];
  full_text: string;
}

type NoneOrString = string | null;

export interface LiveSessionFinalizeResponse {
  meeting: Meeting;
  transcript: MeetingTranscript | null;
  analysis_started: boolean;
  indexing_started: boolean;
  message: string;
}

export interface LiveSessionCancelResponse {
  session_id: string;
  status: string;
  message: string;
}

export type LiveWsServerMessage =
  | { type: 'ready'; session_id: string; sample_rate: number; status: string }
  | { type: 'status'; status: 'active' | 'paused' }
  | {
      type: 'transcript_segments';
      segments: TranscriptSegment[];
      full_text: string;
      duration_seconds: number;
      language: string | null;
    }
  | { type: 'progress'; duration_seconds: number; segments_count: number }
  | { type: 'error'; message: string; recoverable: boolean }
  | { type: 'pong' };
