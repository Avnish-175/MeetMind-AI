import { create } from 'zustand';
import {
  createConversation,
  deleteConversation,
  extractChatErrorMessage,
  fetchConversationById,
  fetchConversations,
  sendChatMessage,
  updateConversationTitle,
} from '../services/chatApi';
import {
  approveAgentAction,
  extractAgentErrorMessage,
  fetchPendingActions,
  rejectAgentAction,
  sendAgentMessage,
} from '../services/agentApi';
import type { PendingAgentAction, ToolExecutionTrace } from '../types/agent';
import { loadLocalPreferences } from '../services/settingsApi';
import type {
  ChatMessage,
  ChatMode,
  Conversation,
  ConversationDetail,
} from '../types/chat';

interface ChatState {
  conversations: Conversation[];
  activeConversationId: number | null;
  currentConversation: ConversationDetail | null;
  chatMode: ChatMode;
  selectedMeetingId: number | null;
  isLoadingConversations: boolean;
  isLoadingMessages: boolean;
  isSendingMessage: boolean;
  isCreatingConversation: boolean;
  deletingConversationId: number | null;
  error: string | null;
  toolExecutions: ToolExecutionTrace[];
  pendingActions: PendingAgentAction[];
  decidingActionId: number | null;

  loadConversations: () => Promise<void>;
  selectConversation: (id: number) => Promise<void>;
  startNewConversation: (title?: string) => Promise<Conversation | null>;
  setChatMode: (mode: ChatMode) => void;
  setSelectedMeetingId: (meetingId: number | null) => void;
  sendMessage: (content: string) => Promise<void>;
  loadPendingActions: () => Promise<void>;
  approveAction: (actionId: number) => Promise<void>;
  rejectAction: (actionId: number) => Promise<void>;
  updateTitle: (id: number, title: string) => Promise<void>;
  removeConversation: (id: number) => Promise<void>;
  clearActiveConversation: () => void;
  clearError: () => void;
}

export const useChatStore = create<ChatState>((set, get) => ({
  conversations: [],
  activeConversationId: null,
  currentConversation: null,
  chatMode: loadLocalPreferences().default_chat_mode,
  selectedMeetingId: null,
  isLoadingConversations: false,
  isLoadingMessages: false,
  isSendingMessage: false,
  isCreatingConversation: false,
  deletingConversationId: null,
  error: null,
  toolExecutions: [],
  pendingActions: [],
  decidingActionId: null,

  loadConversations: async () => {
    set({ isLoadingConversations: true, error: null });
    try {
      const data = await fetchConversations();
      set({
        conversations: data.items,
        isLoadingConversations: false,
      });
    } catch (err) {
      set({
        isLoadingConversations: false,
        error: extractChatErrorMessage(err, 'Failed to load conversations.'),
      });
    }
  },

  selectConversation: async (id: number) => {
    if (get().activeConversationId === id && get().currentConversation?.id === id) {
      return;
    }
    set({
      activeConversationId: id,
      isLoadingMessages: true,
      error: null,
    });
    try {
      const detail = await fetchConversationById(id);
      set({
        currentConversation: detail,
        isLoadingMessages: false,
      });
    } catch (err) {
      set({
        isLoadingMessages: false,
        error: extractChatErrorMessage(err, 'Failed to load conversation messages.'),
      });
    }
  },

  startNewConversation: async (title?: string) => {
    set({ isCreatingConversation: true, error: null });
    try {
      const newConv = await createConversation({ title });
      const currentList = get().conversations;
      const detail: ConversationDetail = {
        ...newConv,
        messages: [],
      };
      set({
        conversations: [newConv, ...currentList],
        activeConversationId: newConv.id,
        currentConversation: detail,
        isCreatingConversation: false,
      });
      return newConv;
    } catch (err) {
      set({
        isCreatingConversation: false,
        error: extractChatErrorMessage(err, 'Failed to create a new conversation.'),
      });
      return null;
    }
  },

  setChatMode: (mode: ChatMode) => {
    set({ chatMode: mode });
  },

  setSelectedMeetingId: (meetingId: number | null) => {
    set({ selectedMeetingId: meetingId });
  },

  sendMessage: async (content: string) => {
    const trimmed = content.trim();
    if (!trimmed) return;

    const { chatMode, selectedMeetingId } = get();
    const resolvedMeetingId = chatMode === 'meeting' ? selectedMeetingId : null;

    let targetId = get().activeConversationId;

    // If no active conversation, create one automatically
    if (!targetId) {
      const created = await get().startNewConversation();
      if (!created) {
        return;
      }
      targetId = created.id;
    }

    // Optimistically add user message to the UI
    const tempUserMsg: ChatMessage = {
      id: -Date.now(),
      conversation_id: targetId,
      role: 'user',
      content: trimmed,
      mode: chatMode,
      meeting_id: resolvedMeetingId,
      created_at: new Date().toISOString(),
    };

    const prevDetail = get().currentConversation;
    if (prevDetail && prevDetail.id === targetId) {
      set({
        currentConversation: {
          ...prevDetail,
          messages: [...prevDetail.messages, tempUserMsg],
        },
      });
    }

    set({ isSendingMessage: true, error: null });

    try {
      if (chatMode === 'agent') {
        const agentRes = await sendAgentMessage(trimmed, targetId);
        set((state) => ({
          toolExecutions: agentRes.tool_executions,
          pendingActions: [
            ...agentRes.pending_actions,
            ...state.pendingActions.filter(
              (existing) =>
                !agentRes.pending_actions.some((p) => p.id === existing.id)
            ),
          ],
        }));
      } else {
        await sendChatMessage(targetId, trimmed, chatMode, resolvedMeetingId);
      }

      // Re-fetch conversation details to get synced messages from database
      const updatedDetail = await fetchConversationById(targetId);
      set({
        currentConversation: updatedDetail,
        isSendingMessage: false,
      });

      // Update conversation list to reflect new updated_at and possible title change
      const convList = await fetchConversations();
      set({ conversations: convList.items });
    } catch (err) {
      // Refresh current conversation from DB to ensure user message is visible even if assistant failed
      try {
        const synced = await fetchConversationById(targetId);
        set({ currentConversation: synced });
      } catch {
        // Fallback: keep current messages
      }

      set({
        isSendingMessage: false,
        error: extractChatErrorMessage(err, 'Failed to generate assistant response.'),
      });

      // Still update conversation list so the updated_at timestamp is fresh
      try {
        const convList = await fetchConversations();
        set({ conversations: convList.items });
      } catch {
        // Ignore background list refresh failure
      }
    }
  },

  updateTitle: async (id: number, title: string) => {
    try {
      const updated = await updateConversationTitle(id, { title });
      set((state) => ({
        conversations: state.conversations.map((c) => (c.id === id ? updated : c)),
        currentConversation:
          state.currentConversation?.id === id
            ? { ...state.currentConversation, title: updated.title }
            : state.currentConversation,
      }));
    } catch (err) {
      set({
        error: extractChatErrorMessage(err, 'Failed to rename conversation.'),
      });
    }
  },

  removeConversation: async (id: number) => {
    set({ deletingConversationId: id });
    try {
      await deleteConversation(id);
      set((state) => {
        const nextConversations = state.conversations.filter((c) => c.id !== id);
        const shouldResetCurrent = state.activeConversationId === id;
        return {
          conversations: nextConversations,
          activeConversationId: shouldResetCurrent ? null : state.activeConversationId,
          currentConversation: shouldResetCurrent ? null : state.currentConversation,
          deletingConversationId: null,
        };
      });
    } catch (err) {
      set({
        deletingConversationId: null,
        error: extractChatErrorMessage(err, 'Failed to delete conversation.'),
      });
    }
  },

  clearActiveConversation: () => {
    set({
      activeConversationId: null,
      currentConversation: null,
      chatMode: loadLocalPreferences().default_chat_mode,
    });
  },

  loadPendingActions: async () => {
    try {
      const items = await fetchPendingActions();
      set({ pendingActions: items });
    } catch {
      // Ignore silent refresh failure
    }
  },

  approveAction: async (actionId: number) => {
    set({ decidingActionId: actionId, error: null });
    try {
      const res = await approveAgentAction(actionId);
      set((state) => ({
        pendingActions: state.pendingActions.map((a) =>
          a.id === actionId ? res.action : a
        ),
        decidingActionId: null,
      }));
    } catch (err) {
      const message = extractAgentErrorMessage(err, 'Failed to approve action.');
      const status = (err as { response?: { status?: number } })?.response?.status;
      set((state) => ({
        error: message,
        decidingActionId: null,
        pendingActions: state.pendingActions.map((a) => {
          if (a.id !== actionId) return a;
          if (status === 410) {
            return { ...a, approval_status: 'expired', error_message: message };
          }
          if (status === 409) {
            return { ...a, approval_status: 'approved', error_message: message };
          }
          if (status === 400) {
            return { ...a, execution_status: 'failed', error_message: message };
          }
          return a;
        }),
      }));
    }
  },

  rejectAction: async (actionId: number) => {
    set({ decidingActionId: actionId, error: null });
    try {
      const res = await rejectAgentAction(actionId);
      set((state) => ({
        pendingActions: state.pendingActions.map((a) =>
          a.id === actionId ? res.action : a
        ),
        decidingActionId: null,
      }));
    } catch (err) {
      const message = extractAgentErrorMessage(err, 'Failed to reject action.');
      const status = (err as { response?: { status?: number } })?.response?.status;
      set((state) => ({
        error: message,
        decidingActionId: null,
        pendingActions: state.pendingActions.map((a) => {
          if (a.id !== actionId) return a;
          if (status === 410) {
            return { ...a, approval_status: 'expired', error_message: message };
          }
          if (status === 409) {
            return { ...a, approval_status: 'rejected', error_message: message };
          }
          return a;
        }),
      }));
    }
  },

  clearError: () => {
    set({ error: null });
  },
}));
