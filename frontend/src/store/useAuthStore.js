import { create } from 'zustand';
import {
  extractAuthErrorMessage,
  fetchCurrentUser,
  loginUser,
  registerUser,
  updateCurrentUser,
} from '../services/authApi';
import {
  clearAccessToken,
  getAccessToken,
  setAccessToken,
} from '../services/tokenStorage';
import { useMeetingStore } from './useMeetingStore';

export const useAuthStore = create((set) => ({
  user: null,
  accessToken: getAccessToken(),
  isAuthenticated: false,
  isLoading: false,
  isInitializing: true,
  error: null,

  initializeAuth: async () => {
    const token = getAccessToken();
    if (!token) {
      set({
        user: null,
        accessToken: null,
        isAuthenticated: false,
        isInitializing: false,
      });
      return;
    }

    set({ isInitializing: true, accessToken: token });
    try {
      const user = await fetchCurrentUser();
      set({
        user,
        accessToken: token,
        isAuthenticated: true,
        isInitializing: false,
        error: null,
      });
    } catch {
      clearAccessToken();
      set({
        user: null,
        accessToken: null,
        isAuthenticated: false,
        isInitializing: false,
      });
    }
  },

  login: async (payload) => {
    set({ isLoading: true, error: null });
    try {
      const tokenData = await loginUser(payload);
      setAccessToken(tokenData.access_token);
      const user = await fetchCurrentUser();
      set({
        user,
        accessToken: tokenData.access_token,
        isAuthenticated: true,
        isLoading: false,
        error: null,
      });
    } catch (err) {
      clearAccessToken();
      const message = extractAuthErrorMessage(err);
      set({
        user: null,
        accessToken: null,
        isAuthenticated: false,
        isLoading: false,
        error: message,
      });
      throw new Error(message);
    }
  },

  register: async (payload) => {
    set({ isLoading: true, error: null });
    try {
      await registerUser(payload);
      const tokenData = await loginUser({
        email: payload.email,
        password: payload.password,
      });
      setAccessToken(tokenData.access_token);
      const user = await fetchCurrentUser();
      set({
        user,
        accessToken: tokenData.access_token,
        isAuthenticated: true,
        isLoading: false,
        error: null,
      });
    } catch (err) {
      clearAccessToken();
      const message = extractAuthErrorMessage(err);
      set({
        user: null,
        accessToken: null,
        isAuthenticated: false,
        isLoading: false,
        error: message,
      });
      throw new Error(message);
    }
  },

  logout: () => {
    clearAccessToken();
    useMeetingStore.getState().clearMeetings();
    set({
      user: null,
      accessToken: null,
      isAuthenticated: false,
      isLoading: false,
      error: null,
    });
  },

  updateProfile: async (fullName) => {
    const updatedUser = await updateCurrentUser(fullName);
    set({ user: updatedUser });
    return updatedUser;
  },

  clearError: () => set({ error: null }),
}));
