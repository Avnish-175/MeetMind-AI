import api from './api';

export async function createLiveSession(payload) {
  const response = await api.post('/api/v1/live-sessions', {
    title: payload.title.trim(),
    description: payload.description?.trim() || undefined,
    capture_mode: payload.capture_mode,
  });
  return response.data;
}

export async function getLiveSessionStatus(sessionId) {
  const response = await api.get(`/api/v1/live-sessions/${sessionId}`);
  return response.data;
}

export async function finalizeLiveSession(sessionId) {
  const response = await api.post(
    `/api/v1/live-sessions/${sessionId}/finalize`,
    undefined,
    { timeout: 120000 }
  );
  return response.data;
}

export async function cancelLiveSession(sessionId) {
  const response = await api.post(`/api/v1/live-sessions/${sessionId}/cancel`);
  return response.data;
}

export function buildLiveSessionWsUrl(sessionId, ticket) {
  const rawBase = (api.defaults.baseURL || 'http://127.0.0.1:8000').replace(/\/+$/, '');
  const wsBase = rawBase.replace(/^http:/i, 'ws:').replace(/^https:/i, 'wss:');
  return `${wsBase}/api/v1/live-sessions/${sessionId}/ws?ticket=${encodeURIComponent(ticket)}`;
}
