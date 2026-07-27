import { create } from "zustand";
import type { AuthResponse, User } from "../types";

type AuthState = {
  accessToken: string | null;
  user: User | null;
  bootstrapping: boolean;
  startupError: string;
  setSession: (session: AuthResponse) => void;
  updateUser: (user: User) => void;
  clearSession: () => void;
  finishBootstrap: (error?: string) => void;
};

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: null,
  user: null,
  bootstrapping: true,
  startupError: "",
  setSession: (session) =>
    set({ accessToken: session.access_token, user: session.user }),
  updateUser: (user) => set({ user }),
  clearSession: () => set({ accessToken: null, user: null }),
  finishBootstrap: (startupError = "") =>
    set({ bootstrapping: false, startupError }),
}));
