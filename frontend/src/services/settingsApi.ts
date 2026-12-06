import api from './api';

export interface OllamaStatus {
  connected: boolean;
  base_url: string;
  available_models: string[];
  chat_model_available: boolean;
  vision_model_available: boolean;
  error: string | null;
}

export interface SystemSettings {
  app_name: string;
  app_version: string;
  app_timezone: string;
  llm_provider: string;
  ollama_base_url: string;
  ollama_model: string;
  ollama_vision_model: string;
  whisper_model_size: string;
  whisper_device: string;
  embedding_model_name: string;
  max_upload_size_mb: number;
  ollama_status: OllamaStatus;
}

export interface LocalPreferences {
  display_timezone: string;
  default_chat_mode: 'general' | 'meeting' | 'agent';
  auto_refresh_meetings: boolean;
}

const PREFS_STORAGE_KEY = 'meetmind_local_preferences';

export const DEFAULT_LOCAL_PREFERENCES: LocalPreferences = {
  display_timezone: 'system',
  default_chat_mode: 'general',
  auto_refresh_meetings: true,
};

export async function fetchSystemSettings(): Promise<SystemSettings> {
  const response = await api.get<SystemSettings>('/api/v1/settings');
  return response.data;
}

export function loadLocalPreferences(): LocalPreferences {
  try {
    const raw = localStorage.getItem(PREFS_STORAGE_KEY);
    if (!raw) return DEFAULT_LOCAL_PREFERENCES;
    const parsed = JSON.parse(raw) as Partial<LocalPreferences>;
    return {
      display_timezone: parsed.display_timezone || 'system',
      default_chat_mode:
        parsed.default_chat_mode === 'meeting' ||
        parsed.default_chat_mode === 'agent' ||
        parsed.default_chat_mode === 'general'
          ? parsed.default_chat_mode
          : 'general',
      auto_refresh_meetings:
        typeof parsed.auto_refresh_meetings === 'boolean'
          ? parsed.auto_refresh_meetings
          : true,
    };
  } catch {
    return DEFAULT_LOCAL_PREFERENCES;
  }
}

export function saveLocalPreferences(prefs: LocalPreferences): void {
  localStorage.setItem(PREFS_STORAGE_KEY, JSON.stringify(prefs));
}
