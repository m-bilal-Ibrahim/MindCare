import { useCallback, useEffect, useRef } from 'react';

/**
 * Runs `tick` on mount, every `ms`, and when the tab comes back into view.
 * Hidden tabs don't poll. A tick that resolves to 429 makes the next cycle a no-op.
 * Returns a function that runs it now.
 */
export function usePolling(tick: () => Promise<number | undefined>, ms: number) {
  const tickRef = useRef(tick);
  tickRef.current = tick;
  const busy = useRef(false);
  const skip = useRef(false);

  const run = useCallback(async () => {
    if (busy.current) return;
    busy.current = true;
    try {
      skip.current = (await tickRef.current()) === 429;
    } finally {
      busy.current = false;
    }
  }, []);

  useEffect(() => {
    run();
    const poll = () => {
      if (document.hidden) return;
      if (skip.current) skip.current = false;
      else run();
    };
    const timer = window.setInterval(poll, ms);
    window.addEventListener('focus', poll);
    document.addEventListener('visibilitychange', poll);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('focus', poll);
      document.removeEventListener('visibilitychange', poll);
    };
  }, [run, ms]);

  return run;
}
