import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Cpu,
  Globe,
  Loader2,
  RefreshCw,
  Save,
  Server,
  User as UserIcon,
} from 'lucide-react';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import {
  fetchSystemSettings,
  loadLocalPreferences,
  saveLocalPreferences,
  type LocalPreferences,
  type SystemSettings,
} from '../../services/settingsApi';
import { useAuthStore } from '../../store/useAuthStore';
import { formatMeetingDate } from '../../utils/meetingFormat';

export function SettingsPage() {
  useDocumentTitle('Settings');
  const { user, updateProfile } = useAuthStore();

  // Profile state
  const [fullName, setFullName] = useState(user?.full_name ?? '');
  const [isSavingProfile, setIsSavingProfile] = useState(false);
  const [profileMessage, setProfileMessage] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  // Local preferences state
  const [prefs, setPrefs] = useState<LocalPreferences>(() => loadLocalPreferences());
  const [prefsSaved, setPrefsSaved] = useState(false);

  // System & Ollama status state
  const [systemSettings, setSystemSettings] = useState<SystemSettings | null>(null);
  const [isLoadingSystem, setIsLoadingSystem] = useState(true);
  const [isCheckingOllama, setIsCheckingOllama] = useState(false);
  const [systemError, setSystemError] = useState<string | null>(null);

  useEffect(() => {
    if (user?.full_name) {
      setFullName(user.full_name);
    }
  }, [user?.full_name]);

  const loadSystemStatus = useCallback(async (isRefresh = false) => {
    if (isRefresh) {
      setIsCheckingOllama(true);
    } else {
      setIsLoadingSystem(true);
    }
    setSystemError(null);
    try {
      const data = await fetchSystemSettings();
      setSystemSettings(data);
    } catch {
      setSystemError('Unable to load system configuration and Ollama status.');
    } finally {
      setIsLoadingSystem(false);
      setIsCheckingOllama(false);
    }
  }, []);

  useEffect(() => {
    void loadSystemStatus(false);
  }, [loadSystemStatus]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = fullName.trim();
    if (!trimmed) {
      setProfileMessage({ type: 'error', text: 'Full name cannot be empty.' });
      return;
    }

    setIsSavingProfile(true);
    setProfileMessage(null);
    try {
      await updateProfile(trimmed);
      setProfileMessage({ type: 'success', text: 'Profile updated successfully.' });
    } catch {
      setProfileMessage({
        type: 'error',
        text: 'Failed to update profile. Please try again.',
      });
    } finally {
      setIsSavingProfile(false);
    }
  };

  const handleSavePreferences = (e: React.FormEvent) => {
    e.preventDefault();
    saveLocalPreferences(prefs);
    setPrefsSaved(true);
    setTimeout(() => setPrefsSaved(false), 2500);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Settings</h1>
        <p className="mt-1 text-sm text-slate-600">
          Manage your profile, workspace preferences, and inspect local AI model status.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Profile Information */}
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-5 flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <UserIcon className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">Profile Information</h2>
              <p className="text-xs text-slate-500">Your authenticated MeetMind AI account</p>
            </div>
          </div>

          <form onSubmit={(e) => void handleSaveProfile(e)} className="space-y-4">
            <div>
              <label
                htmlFor="settings-full-name"
                className="block text-xs font-medium text-slate-700"
              >
                Full Name
              </label>
              <input
                id="settings-full-name"
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                placeholder="Your full name"
                required
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Email Address</label>
              <input
                type="email"
                value={user?.email ?? ''}
                disabled
                className="mt-1 w-full cursor-not-allowed rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-500"
              />
            </div>

            <div className="grid grid-cols-2 gap-3 rounded-lg bg-slate-50 p-3 text-xs">
              <div>
                <span className="text-slate-500">Account Status</span>
                <p className="mt-0.5 font-medium text-emerald-700">
                  {user?.is_active ? 'Active' : 'Inactive'}
                </p>
              </div>
              <div>
                <span className="text-slate-500">Member Since</span>
                <p className="mt-0.5 font-medium text-slate-800">
                  {user?.created_at ? formatMeetingDate(user.created_at) : '—'}
                </p>
              </div>
            </div>

            {profileMessage && (
              <div
                className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs ${
                  profileMessage.type === 'success'
                    ? 'bg-emerald-50 text-emerald-700'
                    : 'bg-rose-50 text-rose-700'
                }`}
              >
                {profileMessage.type === 'success' ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                ) : (
                  <AlertCircle className="h-4 w-4 shrink-0" />
                )}
                <span>{profileMessage.text}</span>
              </div>
            )}

            <button
              type="submit"
              disabled={isSavingProfile}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-xs transition-colors hover:bg-indigo-700 disabled:opacity-50"
            >
              {isSavingProfile ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Save className="h-4 w-4" />
              )}
              Save Profile
            </button>
          </form>
        </section>

        {/* Application Preferences */}
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-5 flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <Globe className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">Application Preferences</h2>
              <p className="text-xs text-slate-500">Timezone and workspace behavior</p>
            </div>
          </div>

          <form onSubmit={handleSavePreferences} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Server Configured Timezone
              </label>
              <input
                type="text"
                value={systemSettings?.app_timezone ?? 'Asia/Kolkata'}
                disabled
                className="mt-1 w-full cursor-not-allowed rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-500"
              />
              <p className="mt-1 text-[11px] text-slate-500">
                Configured in backend <code className="rounded bg-slate-100 px-1">APP_TIMEZONE</code>.
              </p>
            </div>

            <div>
              <label
                htmlFor="prefs-display-tz"
                className="block text-xs font-medium text-slate-700"
              >
                Display Timezone Preference
              </label>
              <select
                id="prefs-display-tz"
                value={prefs.display_timezone}
                onChange={(e) =>
                  setPrefs((prev) => ({ ...prev, display_timezone: e.target.value }))
                }
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              >
                <option value="system">Browser Local Timezone</option>
                <option value="Asia/Kolkata">Asia/Kolkata (IST)</option>
                <option value="UTC">UTC</option>
                <option value="America/New_York">America/New_York (ET)</option>
                <option value="Europe/London">Europe/London (GMT/BST)</option>
              </select>
            </div>

            <div>
              <label
                htmlFor="prefs-chat-mode"
                className="block text-xs font-medium text-slate-700"
              >
                Default AI Assistant Mode
              </label>
              <select
                id="prefs-chat-mode"
                value={prefs.default_chat_mode}
                onChange={(e) =>
                  setPrefs((prev) => ({
                    ...prev,
                    default_chat_mode: e.target.value as LocalPreferences['default_chat_mode'],
                  }))
                }
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              >
                <option value="general">General Chat</option>
                <option value="meeting">Meeting-Aware RAG</option>
                <option value="agent">Agent Mode (Tool Calling)</option>
              </select>
            </div>

            <label className="flex items-center gap-2.5 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={prefs.auto_refresh_meetings}
                onChange={(e) =>
                  setPrefs((prev) => ({ ...prev, auto_refresh_meetings: e.target.checked }))
                }
                className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              />
              <span>Auto-poll active transcription &amp; analysis jobs</span>
            </label>

            {prefsSaved && (
              <div className="flex items-center gap-2 rounded-lg bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>Preferences saved to this browser.</span>
              </div>
            )}

            <button
              type="submit"
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-xs transition-colors hover:bg-indigo-700"
            >
              <Save className="h-4 w-4" />
              Save Preferences
            </button>
          </form>
        </section>
      </div>

      {/* Local AI & Ollama Configuration */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <Cpu className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Local AI Provider &amp; Model Status
              </h2>
              <p className="text-xs text-slate-500">
                Live connectivity to your local Ollama, Faster-Whisper, and embedding stack
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => void loadSystemStatus(true)}
            disabled={isLoadingSystem || isCheckingOllama}
            className="inline-flex w-fit items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-xs hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isCheckingOllama ? 'animate-spin' : ''}`} />
            Check Connection
          </button>
        </div>

        {isLoadingSystem ? (
          <div className="flex items-center justify-center py-8 text-sm text-slate-500">
            <Loader2 className="mr-2 h-4 w-4 animate-spin text-indigo-600" />
            Checking local AI configuration...
          </div>
        ) : systemError || !systemSettings ? (
          <div className="flex items-center gap-2.5 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
            <span>{systemError ?? 'Unable to load system settings.'}</span>
          </div>
        ) : (
          <div className="space-y-5">
            {/* Ollama Connection Banner */}
            <div
              className={`flex flex-col gap-2 rounded-lg border p-4 sm:flex-row sm:items-center sm:justify-between ${
                systemSettings.ollama_status.connected
                  ? 'border-emerald-200 bg-emerald-50/70 text-emerald-900'
                  : 'border-amber-200 bg-amber-50/70 text-amber-900'
              }`}
            >
              <div className="flex items-center gap-2.5">
                <Server className="h-4 w-4 shrink-0" />
                <div>
                  <p className="text-sm font-medium">
                    {systemSettings.ollama_status.connected
                      ? 'Ollama Daemon Connected'
                      : 'Ollama Daemon Unreachable'}
                  </p>
                  <p className="text-xs opacity-80">
                    Endpoint: {systemSettings.ollama_status.base_url}
                    {systemSettings.ollama_status.error
                      ? ` • ${systemSettings.ollama_status.error}`
                      : ''}
                  </p>
                </div>
              </div>
              <span
                className={`inline-flex w-fit items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${
                  systemSettings.ollama_status.connected
                    ? 'bg-emerald-100 text-emerald-800'
                    : 'bg-amber-100 text-amber-800'
                }`}
              >
                {systemSettings.ollama_status.connected ? 'Online' : 'Offline'}
              </span>
            </div>

            {/* Configured Stack Grid */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3.5">
                <p className="text-xs font-medium text-slate-500">LLM Provider</p>
                <p className="mt-1 text-sm font-semibold text-slate-900">
                  {systemSettings.llm_provider}
                </p>
              </div>

              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3.5">
                <div className="flex items-center justify-between">
                  <p className="text-xs font-medium text-slate-500">Chat &amp; Analysis Model</p>
                  <span
                    className={`text-[11px] font-medium ${
                      systemSettings.ollama_status.chat_model_available
                        ? 'text-emerald-700'
                        : 'text-amber-700'
                    }`}
                  >
                    {systemSettings.ollama_status.chat_model_available ? 'Ready' : 'Not pulled'}
                  </span>
                </div>
                <p className="mt-1 text-sm font-semibold text-slate-900">
                  {systemSettings.ollama_model}
                </p>
              </div>

              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3.5">
                <div className="flex items-center justify-between">
                  <p className="text-xs font-medium text-slate-500">Vision Model</p>
                  <span
                    className={`text-[11px] font-medium ${
                      systemSettings.ollama_status.vision_model_available
                        ? 'text-emerald-700'
                        : 'text-amber-700'
                    }`}
                  >
                    {systemSettings.ollama_status.vision_model_available ? 'Ready' : 'Not pulled'}
                  </span>
                </div>
                <p className="mt-1 text-sm font-semibold text-slate-900">
                  {systemSettings.ollama_vision_model}
                </p>
              </div>

              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3.5">
                <p className="text-xs font-medium text-slate-500">Transcription (Faster-Whisper)</p>
                <p className="mt-1 text-sm font-semibold text-slate-900">
                  {systemSettings.whisper_model_size} ({systemSettings.whisper_device})
                </p>
              </div>

              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3.5">
                <p className="text-xs font-medium text-slate-500">Embedding Model</p>
                <p className="mt-1 truncate text-sm font-semibold text-slate-900">
                  {systemSettings.embedding_model_name}
                </p>
              </div>

              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3.5">
                <p className="text-xs font-medium text-slate-500">Max Upload Size</p>
                <p className="mt-1 text-sm font-semibold text-slate-900">
                  {systemSettings.max_upload_size_mb} MB
                </p>
              </div>
            </div>

            {/* Available Pulled Models */}
            {systemSettings.ollama_status.connected && (
              <div>
                <p className="mb-2 text-xs font-medium text-slate-600">
                  Pulled Ollama Models ({systemSettings.ollama_status.available_models.length})
                </p>
                {systemSettings.ollama_status.available_models.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    No models found in Ollama. Run{' '}
                    <code className="rounded bg-slate-100 px-1.5 py-0.5">
                      ollama pull {systemSettings.ollama_model}
                    </code>{' '}
                    to download the configured model.
                  </p>
                ) : (
                  <div className="flex flex-wrap gap-2">
                    {systemSettings.ollama_status.available_models.map((modelName) => (
                      <span
                        key={modelName}
                        className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700"
                      >
                        {modelName}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
