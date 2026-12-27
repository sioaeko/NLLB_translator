"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { missingNumbers } from "@/lib/translation";
import { useTranslation, type TranslationRequest } from "@/lib/useTranslation";
import type { Engine } from "@/lib/types";
import EngineIcon from "./EngineIcon";

const action =
  "inline-flex min-h-9 shrink-0 items-center gap-1.5 rounded-lg px-2.5 text-[13px] font-medium text-slate-700 transition-colors hover:bg-slate-900/[0.05] dark:text-slate-300 dark:hover:bg-white/[0.06]";

function Elapsed() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const start = performance.now();
    const id = setInterval(() => setSeconds(Math.floor((performance.now() - start) / 1000)), 1000);
    return () => clearInterval(id);
  }, []);
  return <span className="tabular-nums" aria-hidden="true">{seconds ? ` · ${seconds}s` : ""}</span>;
}

function NumberCheck({ text, output }: { text: string; output: string }) {
  const missing = useMemo(() => missingNumbers(text, output), [text, output]);
  if (!missing.length) return null;
  return (
    <details className="mx-4 mt-3 rounded-lg bg-amber-50 px-3 py-2 text-[13px] text-amber-900 sm:mx-5 dark:bg-amber-400/10 dark:text-amber-200">
      <summary className="cursor-pointer font-medium [overflow-wrap:anywhere]">
        Check source numbers · <bdi>{missing.slice(0, 4).join(", ")}{missing.length > 4 && "…"}</bdi>
      </summary>
      <p className="mt-1 leading-relaxed [overflow-wrap:anywhere]">
        Some digits are missing or appear fewer times. They may be written as words or formatted differently.
        {missing.length > 4 && <bdi className="mt-1 block">{missing.join(", ")}</bdi>}
      </p>
    </details>
  );
}

function CopyButton({ output }: { output: string }) {
  const [feedback, setFeedback] = useState("");
  const reset = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(reset.current), []);
  async function copy() {
    try {
      await navigator.clipboard.writeText(output);
      setFeedback("Copied");
      clearTimeout(reset.current);
      reset.current = setTimeout(() => setFeedback(""), 1600);
    } catch {
      setFeedback("Select text to copy");
    }
  }
  return (
    <button type="button" onClick={copy} className={action}>
      <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        {feedback === "Copied" ? <path d="M4.5 12.75l6 6 9-13.5" /> : (
          <>
            <rect x="8" y="8" width="12" height="12" rx="2" />
            <path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2" />
          </>
        )}
      </svg>
      <span aria-live="polite">{feedback || "Copy"}</span>
    </button>
  );
}

type ResultProps = {
  job: ReturnType<typeof useTranslation>;
  engine: Engine;
  text: string;
  lang: string;
  children?: React.ReactNode;
};

export default function TranslationResult({ job, engine, text, lang, children }: ResultProps) {
  const { phase, output, error } = job;
  const loading = phase === "loading";
  const complete = phase === "done";
  const stopped = phase === "stopped";
  const interrupted = phase === "error" || stopped;
  return (
    <>
      <div className="scroll-thin max-h-[55vh] flex-1 overflow-y-auto px-4 pt-4 text-[17px] leading-relaxed [overflow-wrap:anywhere] sm:px-5 md:text-lg"
           aria-live="polite" aria-busy={loading}>
        {output ? (
          <p lang={lang} dir="auto" className="whitespace-pre-wrap [text-wrap:wrap]">{output}</p>
        ) : loading ? (
          <div className="space-y-3 pt-1.5" aria-hidden="true">
            <div className="skeleton h-3.5 w-11/12 rounded-full" />
            <div className="skeleton h-3.5 w-3/4 rounded-full" />
            <div className="skeleton h-3.5 w-2/5 rounded-full" />
          </div>
        ) : !interrupted && (
          <p className="text-slate-600 dark:text-slate-400">Translation</p>
        )}
      </div>
      {complete && <NumberCheck text={text} output={output} />}
      {error && <p role="alert" className="px-4 pt-2 text-sm text-red-700 [overflow-wrap:anywhere] sm:px-5 dark:text-red-300">{error}</p>}
      <div className="flex min-h-12 flex-wrap items-center justify-end gap-x-0.5 px-2 py-1.5 sm:px-3">
        <span className="me-auto flex min-w-0 items-center gap-1.5 px-2 text-xs text-slate-600 dark:text-slate-400">
          {complete && <><EngineIcon id={engine.id} size={13} />{engine.name}</>}
          <span role="status">
            {loading && <>Translating…<Elapsed /></>}
            {stopped && (output ? "Stopped · partial translation" : "Translation stopped")}
            {phase === "error" && output && "Partial translation"}
          </span>
        </span>
        {loading && (
          <button type="button" onClick={job.stop} className={action}>
            <span className="h-2.5 w-2.5 rounded-[2px] bg-current" aria-hidden="true" /> Stop
          </button>
        )}
        {interrupted && <button type="button" onClick={job.start} className={action}>Try again</button>}
        {complete && output && (
          <div className="flex max-w-full flex-wrap items-center justify-end">
            {children}
            <CopyButton output={output} />
          </div>
        )}
      </div>
    </>
  );
}

type ComparisonProps = {
  engines: Engine[];
  request: TranslationRequest;
  cache: Map<string, string>;
  lang: string;
  onClose: () => void;
};

/** Mounted only after an explicit click. Never picks a cloud engine. */
export function Comparison({ engines, request, cache, lang, onClose }: ComparisonProps) {
  const [selection, setSelection] = useState(engines[0].id);
  const selector = useRef<HTMLSelectElement>(null);
  useEffect(() => {
    selector.current?.focus({ preventScroll: true });
    selector.current?.closest("section")?.scrollIntoView({ block: "nearest" });
  }, []);
  const engine = engines.find((item) => item.id === selection) ?? engines[0];
  const other = useMemo(() => ({ ...request, keys: {}, engine: engine.id }), [request, engine.id]);
  const job = useTranslation(other, cache, 0);
  return (
    <section aria-label="Compare translations" id="comparison" onKeyDown={(event) => {
      if (event.key === "Escape" && job.phase === "loading") job.stop();
      else if (event.key === "Escape") onClose();
    }} className="flex min-h-40 flex-col border-t border-slate-900/[0.08] dark:border-white/10">
      <div className="flex flex-wrap items-center justify-between gap-1 px-3 pt-2 sm:px-5">
        <label className="flex min-w-0 flex-1 flex-wrap items-center gap-x-2 text-sm text-slate-600 dark:text-slate-300">
          Compare with
          <select
            ref={selector}
            className="min-h-9 min-w-0 max-w-full rounded-lg bg-slate-900/[0.05] px-2 text-base font-medium text-slate-900 sm:text-sm dark:bg-surface-raised dark:text-white"
            value={engine.id}
            onChange={(event) => setSelection(event.target.value)}
          >
            {engines.map((option) => <option key={option.id} value={option.id}>{option.name}</option>)}
          </select>
        </label>
        <button type="button" className={action} onClick={onClose} aria-label="Close comparison">
          <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
            <path d="M6 18 18 6M6 6l12 12" />
          </svg>
        </button>
      </div>
      <TranslationResult key={engine.id} job={job} engine={engine} text={request.text} lang={lang} />
    </section>
  );
}
