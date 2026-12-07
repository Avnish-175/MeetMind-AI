import api from './api';
import type {
  LiveSessionCancelResponse,
  LiveSessionCreatePayload,
  LiveSessionCreateResponse,
  LiveSessionFinalizeResponse,
  LiveSessionStatusResponse,
} from '../types/liveSession';

export async function createLiveSession(
  payload: LiveSessionCreatePayload
): Promise<LiveSessionCreateResponse> {
  const response = await api.post<LiveSessionCreateResponse>('/api/v1/live-sessions', {
    title: payload.title.trim(),
    description: payload.description?.trim() || undefined,
    capture_mode: payload.capture_mode,
  });
  return response.data;
}

export async function getLiveSessionStatus(
  sessionId: string
): Promise<LiveSessionStatusResponse> {
  const response = await api.get<LiveSessionStatusResponse>(
    `/api/v1/live-sessions/${sessionId}`
  );
  return response.data;
}

export async function finalizeLiveSession(
  sessionId: string
): Promise<LiveSessionFinalizeResponse> {
  const response = await api.post<LiveSessionFinalizeResponse>(
    `/api/v1/live-sessions/${sessionId}/finalize`,
    undefined,
    { timeout: 120000 }
  );
  return response.data;
}

export async function cancelLiveSession(
  sessionId: string
): Promise<LiveSessionCancelResponse> {
  const response = await api.post<LiveSessionCancelResponse>(
    `/api/v1/live-sessions/${sessionId}/cancel`
  );
  return response.data;
}

export function buildLiveSessionWsUrl(sessionId: string, ticket: string): string {
  const rawBase = (api.defaults.baseURL || 'http://127.0.0.1:8000').replace(/\/+$/, '');
  const wsBase = rawBase.replace(/^http:/i, 'ws:').replace(/^https:/i, 'wss:');
  return `${wsBase}/api/v1/live-sessions/${sessionId}/ws?ticket=${encodeURIComponent(ticket)}`;
}
