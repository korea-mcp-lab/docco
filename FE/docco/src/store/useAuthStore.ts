import { create } from 'zustand';
import { getUserInfo, type UserInfo } from '../api/auth';

interface AuthState {
  user: UserInfo | null;
  isLoading: boolean;
  isInitialized: boolean;
  fetchUser: () => Promise<void>;
  setInitialized: () => void;
  clearUser: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isLoading: false,
  isInitialized: false,

  fetchUser: async () => {
    set({ isLoading: true });
    try {
      const userInfo = await getUserInfo();
      set({ user: userInfo, isLoading: false, isInitialized: true });
    } catch (error) {
      console.error('사용자 정보 가져오기 실패:', error);
      set({ user: null, isLoading: false, isInitialized: true });
    }
  },

  setInitialized: () => {
    set({ isInitialized: true });
  },

  clearUser: () => {
    set({ user: null, isLoading: false, isInitialized: false });
  },
}));
