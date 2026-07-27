import { useCallback, useEffect, useRef } from "react";

const MAX_QUEUE = 500;
const RESUME_QUEUE = 390;
const PUNCTUATION = /^[，。！？、；：,.!?;:…—]$/u;

const splitGraphemes = (text: string): string[] => {
  if (typeof Intl.Segmenter !== "undefined") {
    const segmenter = new Intl.Segmenter(undefined, {
      granularity: "grapheme",
    });
    return Array.from(segmenter.segment(text), (part) => part.segment);
  }
  return Array.from(text);
};

type TypewriterOptions = {
  onCharacter: (requestId: string, character: string) => void;
};

type QueueItem = { requestId: string; character: string };

export function useTypewriter({ onCharacter }: TypewriterOptions) {
  const queueRef = useRef<QueueItem[]>([]);
  const callbackRef = useRef(onCharacter);
  const frameRef = useRef<number | null>(null);
  const nextAtRef = useRef(0);
  const spaceWaitersRef = useRef<Array<() => void>>([]);
  const drainWaitersRef = useRef<Array<() => void>>([]);

  useEffect(() => {
    callbackRef.current = onCharacter;
  }, [onCharacter]);

  const releaseWaiters = useCallback(() => {
    if (queueRef.current.length < RESUME_QUEUE) {
      const waiters = spaceWaitersRef.current.splice(0);
      for (const resolve of waiters) resolve();
    }
    if (queueRef.current.length === 0) {
      const waiters = drainWaitersRef.current.splice(0);
      for (const resolve of waiters) resolve();
    }
  }, []);

  const tick = useCallback(
    (now: number) => {
      if (now >= nextAtRef.current) {
        const item = queueRef.current.shift();
        if (item) {
          callbackRef.current(item.requestId, item.character);
          const accelerated = queueRef.current.length > MAX_QUEUE * 0.8;
          const baseDelay = accelerated ? 20 : 44;
          nextAtRef.current =
            now + baseDelay + (PUNCTUATION.test(item.character) ? 180 : 0);
        }
        releaseWaiters();
      }
      if (queueRef.current.length > 0) {
        frameRef.current = window.requestAnimationFrame(tick);
      } else {
        frameRef.current = null;
      }
    },
    [releaseWaiters],
  );

  const start = useCallback(() => {
    if (frameRef.current !== null) return;
    nextAtRef.current = performance.now();
    frameRef.current = window.requestAnimationFrame(tick);
  }, [tick]);

  const enqueue = useCallback(
    async (requestId: string, text: string) => {
      const characters = splitGraphemes(text);
      for (const character of characters) {
        if (queueRef.current.length >= MAX_QUEUE) {
          await new Promise<void>((resolve) => {
            spaceWaitersRef.current.push(resolve);
          });
        }
        queueRef.current.push({ requestId, character });
        start();
      }
    },
    [start],
  );

  const flush = useCallback(async () => {
    if (queueRef.current.length === 0) return;
    await new Promise<void>((resolve) => {
      drainWaitersRef.current.push(resolve);
    });
  }, []);

  const clear = useCallback(() => {
    queueRef.current = [];
    if (frameRef.current !== null) {
      window.cancelAnimationFrame(frameRef.current);
      frameRef.current = null;
    }
    releaseWaiters();
  }, [releaseWaiters]);

  useEffect(() => clear, [clear]);

  return { enqueue, flush, clear };
}
