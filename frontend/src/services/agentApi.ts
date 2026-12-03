import axios from 'axios';
import api from './api';
import type {
  AgentActionDecisionResponse,
  AgentChatResponse,
  PendingAgentAction,
} from '../types/agent';

export function extractAgentErrorMessage(
  err: unknown,
  fallback = 'Agent request failed.'
): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
  }
  return fallback;
}

export async function sendAgentMessage(
  message: string,
  conversationId?: number | null
): Promise<AgentChatResponse> {
  const response = await api.post<AgentChatResponse>(
    '/api/v1/agent/chat',
    {
      message,
      conversation_id: conversationId ?? null,
    },
    { timeout: 120000 }
  );
  return response.data;
}

export async function fetchPendingActions(): Promise<PendingAgentAction[]> {
  const response = await api.get<PendingAgentAction[]>(
    '/api/v1/agent/actions/pending'
  );
  return response.data;
}

export async function approveAgentAction(
  actionId: number
): Promise<AgentActionDecisionResponse> {
  const response = await api.post<AgentActionDecisionResponse>(
    `/api/v1/agent/actions/${actionId}/approve`
  );
  return response.data;
}

export async function rejectAgentAction(
  actionId: number
): Promise<AgentActionDecisionResponse> {
  const response = await api.post<AgentActionDecisionResponse>(
    `/api/v1/agent/actions/${actionId}/reject`
  );
  return response.data;
}
