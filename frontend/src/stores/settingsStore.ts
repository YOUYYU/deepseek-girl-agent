import { create } from "zustand";
import { parseStoredVolume } from "../settingsStorage";
import type { AccountSettings } from "../types";

const readBoolean = (key: string, fallback: boolean) => {
  const stored = window.localStorage.getItem(key);
  return stored === null ? fallback : stored === "true";
};

const readVolume = () => {
  return parseStoredVolume(window.localStorage.getItem("whale-volume"));
};

type SettingsState = {
  account: AccountSettings | null;
  muted: boolean;
  volume: number;
  reducedMotion: boolean;
  setAccount: (account: AccountSettings | null) => void;
  setMuted: (muted: boolean) => void;
  setVolume: (volume: number) => void;
  setReducedMotion: (reduced: boolean) => void;
};

export const useSettingsStore = create<SettingsState>((set) => ({
  account: null,
  muted: readBoolean("whale-muted", false),
  volume: readVolume(),
  reducedMotion: readBoolean("whale-reduced-motion", false),
  setAccount: (account) => set({ account }),
  setMuted: (muted) => {
    window.localStorage.setItem("whale-muted", String(muted));
    set({ muted });
  },
  setVolume: (volume) => {
    const bounded = Math.min(1, Math.max(0, volume));
    window.localStorage.setItem("whale-volume", String(bounded));
    set({ volume: bounded });
  },
  setReducedMotion: (reducedMotion) => {
    window.localStorage.setItem("whale-reduced-motion", String(reducedMotion));
    set({ reducedMotion });
  },
}));
