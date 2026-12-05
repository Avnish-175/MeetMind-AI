export type ChatMode = 'general' | 'meeting' | 'agent';

export type CitationType = 'transcript' | 'visual' | 'multimodal';

export interface CitationItem {
  citation_type?: CitationType;
  meeting_id: number;
  meeting_title: string;
  chunk_index?: number | null;
  start_time: number | null;
  end_time: number | null;
  segment_ids?: number[];
  visual_observation_id?: number | null;
  source_frame_id?: number | null;
  insight_id?: number | null;
  category?: string | null;
  audio_segment_ids?: number[];
  visual_observation_ids?: number[];
  source_frame_ids?: number[];
  excerpt: string;
  similarity_score: number;
}

export interface ChatMessage {
  id: number;
  conversation_id: number;
  role: 'user' | 'assistant';
  content: string;
  mode?: ChatMode;
  meeting_id?: number | null;
  citations?: CitationItem[] | null;
  created_at: string;
}

export interface Conversation {
  id: number;
  user_id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: ChatMessage[];
}

export interface ConversationListResponse {
  items: Conversation[];
  total: number;
}

export interface CreateConversationPayload {
  title?: string;
}

export interface UpdateConversationPayload {
  title: string;
}

export interface SendMessagePayload {
  content: string;
  mode?: ChatMode;
  meeting_id?: number | null;
}
