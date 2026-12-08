import axios from 'axios';
import api from './api';

export function extractAgentErrorMessage(err, fallback = 'Agent request failed.') {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
  }
  return fallback;
}

export async function sendAgentMessage(message, conversationId) {
  const response = await api.post(
    '/api/v1/agent/chat',
    {
      message,
      conversation_id: conversationId ?? null,
    },
    { timeout: 120000 }
  );
  return response.data;
}

export async function fetchPendingActions() {
  const response = await api.get('/api/v1/agent/actions/pending');
  return response.data;
}

export async function approveAgentAction(actionId) {
  const response = await api.post(`/api/v1/agent/actions/${actionId}/approve`);
  return response.data;
}

export async function rejectAgentAction(actionId) {
  const response = await api.post(`/api/v1/agent/actions/${actionId}/reject`);
  return response.data;
}
