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
import { loadLocalPreferences } from '../services/settingsApi';

const omitKey = (record, key) => {
  if (!record || !(key in record)) return record;
  const next = { ...record };
  delete next[key];
  return next;
};

export const useChatStore = create((set, get) => ({
  conversations: [],
  activeConversationId: null,
  currentConversation: null,
  conversationCache: {},
  _selectRequestSeq: 0,
  chatMode: loadLocalPreferences().default_chat_mode,
  selectedMeetingId: null,
  isLoadingConversations: false,
  isLoadingMessages: false,
  sendingMessages: {},
  isCreatingConversation: false,
  deletingConversationId: null,
  error: null,
  conversationErrors: {},
  toolExecutionsByConversation: {},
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

  selectConversation: async (id) => {
    const state = get();
    if (state.activeConversationId === id && state.currentConversation?.id === id) {
      return;
    }

    const requestSeq = state._selectRequestSeq + 1;
    const cached = state.conversationCache[id] ?? null;

    set({
      activeConversationId: id,
      currentConversation: cached,
      _selectRequestSeq: requestSeq,
      isLoadingMessages: !cached,
      error: null,
    });

    try {
      const detail = await fetchConversationById(id);
      set((curr) => {
        const nextCache = { ...curr.conversationCache, [id]: detail };
        if (curr._selectRequestSeq !== requestSeq || curr.activeConversationId !== id) {
          return { conversationCache: nextCache };
        }
        return {
          conversationCache: nextCache,
          currentConversation: detail,
          isLoadingMessages: false,
        };
      });
    } catch (err) {
      set((curr) => {
        if (curr._selectRequestSeq !== requestSeq || curr.activeConversationId !== id) {
          return {};
        }
        return {
          isLoadingMessages: false,
          conversationErrors: {
            ...curr.conversationErrors,
            [id]: extractChatErrorMessage(err, 'Failed to load conversation messages.'),
          },
        };
      });
    }
  },

  startNewConversation: async (title) => {
    set({ isCreatingConversation: true, error: null });
    try {
      const newConv = await createConversation({ title });
      const detail = {
        ...newConv,
        messages: [],
      };
      set((state) => ({
        conversations: [newConv, ...state.conversations],
        conversationCache: { ...state.conversationCache, [newConv.id]: detail },
        activeConversationId: newConv.id,
        currentConversation: detail,
        _selectRequestSeq: state._selectRequestSeq + 1,
        isLoadingMessages: false,
        isCreatingConversation: false,
      }));
      return newConv;
    } catch (err) {
      set({
        isCreatingConversation: false,
        error: extractChatErrorMessage(err, 'Failed to create a new conversation.'),
      });
      return null;
    }
  },

  setChatMode: (mode) => {
    set({ chatMode: mode });
  },

  setSelectedMeetingId: (meetingId) => {
    set({ selectedMeetingId: meetingId });
  },

  sendMessage: async (content, conversationIdOverride = null) => {
    const trimmed = content.trim();
    if (!trimmed) return;

    const initialState = get();
    const requestChatMode = initialState.chatMode;
    const resolvedMeetingId =
      requestChatMode === 'meeting' ? initialState.selectedMeetingId : null;

    let targetId = conversationIdOverride ?? initialState.activeConversationId;

    // If no active conversation, create one automatically
    if (!targetId) {
      const created = await get().startNewConversation();
      if (!created) {
        return;
      }
      targetId = created.id;
    }

    // Guard against concurrent duplicate submission within the exact same conversation
    if (get().sendingMessages[targetId]) {
      return;
    }

    // Optimistically add user message to the target conversation's cache and active UI if visible
    const tempUserMsg = {
      id: -Date.now(),
      conversation_id: targetId,
      role: 'user',
      content: trimmed,
      mode: requestChatMode,
      meeting_id: resolvedMeetingId,
      created_at: new Date().toISOString(),
    };

    set((state) => {
      const existingDetail =
        state.conversationCache[targetId] ??
        (state.currentConversation?.id === targetId ? state.currentConversation : null);

      const updatedDetail = existingDetail
        ? {
            ...existingDetail,
            messages: [...existingDetail.messages, tempUserMsg],
          }
        : null;

      return {
        conversationCache: updatedDetail
          ? { ...state.conversationCache, [targetId]: updatedDetail }
          : state.conversationCache,
        currentConversation:
          state.activeConversationId === targetId && updatedDetail
            ? updatedDetail
            : state.currentConversation,
        sendingMessages: { ...state.sendingMessages, [targetId]: true },
        conversationErrors: { ...state.conversationErrors, [targetId]: null },
        error: null,
      };
    });

    try {
      if (requestChatMode === 'agent') {
        const agentRes = await sendAgentMessage(trimmed, targetId);
        set((state) => ({
          toolExecutionsByConversation: {
            ...state.toolExecutionsByConversation,
            [targetId]: agentRes.tool_executions,
          },
          pendingActions: [
            ...agentRes.pending_actions,
            ...state.pendingActions.filter(
              (existing) =>
                !agentRes.pending_actions.some((p) => p.id === existing.id)
            ),
          ],
        }));
      } else {
        await sendChatMessage(targetId, trimmed, requestChatMode, resolvedMeetingId);
      }

      // Re-fetch target conversation details to get synced messages from database
      const updatedDetail = await fetchConversationById(targetId);
      set((state) => {
        const nextSending = omitKey(state.sendingMessages, targetId);
        const isStillActive = state.activeConversationId === targetId;
        return {
          conversationCache: { ...state.conversationCache, [targetId]: updatedDetail },
          currentConversation: isStillActive ? updatedDetail : state.currentConversation,
          _selectRequestSeq: isStillActive
            ? state._selectRequestSeq + 1
            : state._selectRequestSeq,
          sendingMessages: nextSending,
        };
      });

      // Update conversation list to reflect new updated_at and possible title change
      try {
        const convList = await fetchConversations();
        set({ conversations: convList.items });
      } catch {
        // Ignore background list refresh failure
      }
    } catch (err) {
      // Refresh target conversation from DB so user message remains visible even if assistant failed
      let synced = null;
      try {
        synced = await fetchConversationById(targetId);
      } catch {
        // Fallback: keep cached/current messages
      }

      const errorMessage = extractChatErrorMessage(
        err,
        'Failed to generate assistant response.'
      );

      set((state) => {
        const isStillActive = state.activeConversationId === targetId;
        return {
          conversationCache: synced
            ? { ...state.conversationCache, [targetId]: synced }
            : state.conversationCache,
          currentConversation:
            synced && isStillActive ? synced : state.currentConversation,
          _selectRequestSeq:
            synced && isStillActive
              ? state._selectRequestSeq + 1
              : state._selectRequestSeq,
          sendingMessages: omitKey(state.sendingMessages, targetId),
          conversationErrors: {
            ...state.conversationErrors,
            [targetId]: errorMessage,
          },
        };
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

  updateTitle: async (id, title) => {
    try {
      const updated = await updateConversationTitle(id, { title });
      set((state) => ({
        conversations: state.conversations.map((c) => (c.id === id ? updated : c)),
        conversationCache: state.conversationCache[id]
          ? {
              ...state.conversationCache,
              [id]: { ...state.conversationCache[id], title: updated.title },
            }
          : state.conversationCache,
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

  removeConversation: async (id) => {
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
          conversationCache: omitKey(state.conversationCache, id),
          sendingMessages: omitKey(state.sendingMessages, id),
          conversationErrors: omitKey(state.conversationErrors, id),
          toolExecutionsByConversation: omitKey(state.toolExecutionsByConversation, id),
          pendingActions: state.pendingActions.filter((a) => a.conversation_id !== id),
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

  approveAction: async (actionId) => {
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
      const status = err?.response?.status;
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

  rejectAction: async (actionId) => {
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
      const status = err?.response?.status;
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

  clearError: (conversationId = null) => {
    set((state) => {
      const targetConvId = conversationId ?? state.activeConversationId;
      return {
        error: null,
        conversationErrors: targetConvId
          ? omitKey(state.conversationErrors, targetConvId)
          : state.conversationErrors,
      };
    });
  },
}));
