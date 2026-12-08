import api from './api';

const PREFS_STORAGE_KEY = 'meetmind_local_preferences';

export const DEFAULT_LOCAL_PREFERENCES = {
  display_timezone: 'system',
  default_chat_mode: 'general',
  auto_refresh_meetings: true,
};

export async function fetchSystemSettings() {
  const response = await api.get('/api/v1/settings');
  return response.data;
}

export function loadLocalPreferences() {
  try {
    const raw = localStorage.getItem(PREFS_STORAGE_KEY);
    if (!raw) return DEFAULT_LOCAL_PREFERENCES;
    const parsed = JSON.parse(raw);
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

export function saveLocalPreferences(prefs) {
  localStorage.setItem(PREFS_STORAGE_KEY, JSON.stringify(prefs));
}
