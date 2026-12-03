export interface ToolExecutionTrace {
  tool_name: string;
  arguments: Record<string, unknown>;
  status: 'success' | 'error';
  summary: string;
  result?: unknown;
}

export interface PendingAgentAction {
  id: number;
  user_id: number;
  conversation_id: number | null;
  tool_name: string;
  action_summary: string;
  arguments: Record<string, unknown>;
  approval_status: 'pending' | 'approved' | 'rejected' | 'expired';
  execution_status: 'not_executed' | 'executed' | 'failed';
  execution_result?: Record<string, unknown> | null;
  error_message?: string | null;
  expires_at: string;
  approved_at?: string | null;
  executed_at?: string | null;
  created_at: string;
}

export interface AgentChatResponse {
  conversation_id: number;
  answer: string;
  tool_executions: ToolExecutionTrace[];
  pending_actions: PendingAgentAction[];
  needs_clarification: boolean;
}

export interface AgentActionDecisionResponse {
  action: PendingAgentAction;
  message: string;
}
