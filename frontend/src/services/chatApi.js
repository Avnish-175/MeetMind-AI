import axios from 'axios';
import api from './api';

export async function fetchConversations() {
  const response = await api.get('/api/v1/chat/conversations');
  return response.data;
}

export async function fetchConversationById(id) {
  const response = await api.get(`/api/v1/chat/conversations/${id}`);
  return response.data;
}

export async function createConversation(payload) {
  const response = await api.post('/api/v1/chat/conversations', payload ?? {});
  return response.data;
}

export async function updateConversationTitle(id, payload) {
  const response = await api.patch(`/api/v1/chat/conversations/${id}`, payload);
  return response.data;
}

export async function deleteConversation(id) {
  await api.delete(`/api/v1/chat/conversations/${id}`);
}

export async function sendChatMessage(
  conversationId,
  content,
  mode = 'general',
  meetingId = null
) {
  const response = await api.post(
    `/api/v1/chat/conversations/${conversationId}/messages`,
    {
      content,
      mode,
      meeting_id: mode === 'meeting' ? meetingId : null,
    },
    { timeout: 120000 }
  );
  return response.data;
}

export function extractChatErrorMessage(error, fallback) {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === 'string') {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      return (
        detail
          .map((d) => d.msg || '')
          .filter(Boolean)
          .join(', ') || fallback
      );
    }
  }
  return fallback;
}
