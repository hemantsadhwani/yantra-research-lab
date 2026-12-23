import { useCallback, useEffect, useRef, useState } from "react";
import type { RecordedRun } from "@/api/types";
import { IDLE, playSaved, runLive, type RunState } from "./run";

/** The study on the page: start a live one, play a saved one, skip to its end. A new one replaces
 *  the last. */
export function useStudy() {
  const [state, setState] = useState<RunState>(IDLE);
  const [saved, setSaved] = useState(false);
  const running = useRef<AbortController | null>(null);
  const skipping = useRef<AbortController | null>(null);

  const stop = useCallback(() => {
    running.current?.abort();
    skipping.current?.abort();
  }, []);
  useEffect(() => stop, [stop]);

  const begin = useCallback(
    (isSaved: boolean) => {
      stop();
      setSaved(isSaved);
      return (running.current = new AbortController()).signal;
    },
    [stop],
  );
  const live = useCallback((idea: string, market: string) => void runLive(idea, market, setState, begin(false)), [begin]);
  const play = useCallback(
    (run: RecordedRun) => {
      const signal = begin(true);
      skipping.current = new AbortController();
      void playSaved(run, setState, signal, skipping.current.signal);
    },
    [begin],
  );
  const reset = useCallback(() => {
    stop();
    setState(IDLE);
  }, [stop]);
  return { state, saved, live, play, skip: () => skipping.current?.abort(), reset };
}
