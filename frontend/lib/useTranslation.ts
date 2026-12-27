import { useCallback, useLayoutEffect, useRef, useState } from "react";
import { translateStream } from "./api";
import type { ApiKeys } from "./types";

export interface TranslationRequest {
  text: string;
  source: string;
  target: string;
  engine: string;
  keys: ApiKeys;
}

type Phase = "idle" | "waiting" | "loading" | "done" | "stopped" | "error";
type Result = { phase: Phase; output: string; error?: string };
const EMPTY: Result = { phase: "idle", output: "" };
const CACHE_SIZE = 32;

/** Each pane has its own stream. The credential-scoped LRU is shared between them. */
export function useTranslation(
  request: TranslationRequest | null,
  cache: Map<string, string>,
  delay: number,
) {
  const [result, setResult] = useState<Result>(EMPTY);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const active = useRef<AbortController | null>(null);

  const cancel = useCallback(() => {
    clearTimeout(timer.current);
    active.current?.abort();
    active.current = null;
  }, []);

  const run = useCallback((wait = 0) => {
    cancel();
    if (!request) {
      setResult(EMPTY);
      return;
    }
    const { text, source, target, engine, keys } = request;
    const key = JSON.stringify([text, source, target, engine]);
    const cached = cache.get(key);
    if (cached !== undefined || source === target) {
      if (cached !== undefined) {
        cache.delete(key);
        cache.set(key, cached);
      }
      setResult({ phase: "done", output: cached ?? text });
      return;
    }
    setResult({ phase: wait ? "waiting" : "loading", output: "" });
    // Defer even immediate requests by one tick so Strict Mode's effect
    // replay cannot bill a cloud translation twice.
    timer.current = setTimeout(async () => {
      const controller = new AbortController();
      active.current = controller;
      const { signal } = controller;
      setResult({ phase: "loading", output: "" });
      let partial = "";
      try {
        const res = await translateStream(text, source, target, engine, keys, (delta) => {
          if (signal.aborted) return;
          partial += delta;
          setResult({ phase: "loading", output: partial });
        }, signal);
        if (signal.aborted) return;
        cache.set(key, res.translation);
        if (cache.size > CACHE_SIZE) cache.delete(cache.keys().next().value!);
        setResult({ phase: "done", output: res.translation });
      } catch (error) {
        if (!signal.aborted) {
          setResult({ phase: "error", output: partial, error: (error as Error).message });
        }
      } finally {
        if (active.current === controller) active.current = null;
      }
    }, wait);
  }, [request, cache, cancel]);

  useLayoutEffect(() => {
    run(delay);
    return cancel;
  }, [run, delay, cancel]);

  function stop() {
    cancel();
    setResult((previous) => ({ phase: "stopped", output: previous.output }));
  }

  return { ...result, stop, start: () => run() };
}
