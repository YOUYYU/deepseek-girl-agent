export const DEFAULT_VOLUME = 0.42;

export function parseStoredVolume(stored: string | null): number {
  if (stored === null || stored.trim() === "") return DEFAULT_VOLUME;
  const volume = Number(stored);
  return Number.isFinite(volume)
    ? Math.min(1, Math.max(0, volume))
    : DEFAULT_VOLUME;
}
