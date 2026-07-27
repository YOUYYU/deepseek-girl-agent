import { useCallback, useEffect, useRef } from "react";

type TextBlipOptions = {
  muted: boolean;
  volume: number;
};

let audioContext: AudioContext | null = null;
let masterGain: GainNode | null = null;

const isSilentCharacter = (character: string) =>
  /^\s$/u.test(character) || /^[，。！？、；：,.!?;:…—-]$/u.test(character);

export function useTextBlip({ muted, volume }: TextBlipOptions) {
  const settingsRef = useRef({ muted, volume });

  useEffect(() => {
    settingsRef.current = { muted, volume };
    if (masterGain && audioContext) {
      masterGain.gain.setTargetAtTime(
        muted ? 0 : volume,
        audioContext.currentTime,
        0.015,
      );
    }
  }, [muted, volume]);

  const unlock = useCallback(async () => {
    const AudioContextClass =
      window.AudioContext ||
      (window as typeof window & { webkitAudioContext?: typeof AudioContext })
        .webkitAudioContext;
    if (!AudioContextClass) return;
    if (!audioContext) {
      audioContext = new AudioContextClass();
      masterGain = audioContext.createGain();
      masterGain.connect(audioContext.destination);
    }
    masterGain?.gain.setValueAtTime(
      settingsRef.current.muted ? 0 : settingsRef.current.volume,
      audioContext.currentTime,
    );
    if (audioContext.state === "suspended") await audioContext.resume();
  }, []);

  const play = useCallback((character: string) => {
    if (
      !audioContext ||
      !masterGain ||
      settingsRef.current.muted ||
      isSilentCharacter(character)
    ) {
      return;
    }
    const now = audioContext.currentTime;
    const oscillator = audioContext.createOscillator();
    const envelope = audioContext.createGain();
    oscillator.type = "square";
    oscillator.frequency.setValueAtTime(380 + Math.random() * 120, now);
    envelope.gain.setValueAtTime(0.0001, now);
    envelope.gain.exponentialRampToValueAtTime(0.12, now + 0.006);
    envelope.gain.exponentialRampToValueAtTime(0.0001, now + 0.055);
    oscillator.connect(envelope);
    envelope.connect(masterGain);
    oscillator.start(now);
    oscillator.stop(now + 0.06);
  }, []);

  return { unlock, play };
}
