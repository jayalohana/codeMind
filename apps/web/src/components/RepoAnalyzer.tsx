"use client";

import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Box,
  Braces,
  Compass,
  ExternalLink,
  FileCode2,
  Loader2,
  MessagesSquare,
  Search,
  SquareFunction,
  Network,
  Upload,
  X,
} from "lucide-react";

import { analyzeRepository, askRepository, AnalysisApiError } from "@/lib/api";
import { searchResults } from "@/lib/search";
import type {
  AnalysisResponse,
  AskResponse,
  CitationRef,
  SymbolRef,
} from "@/lib/types";

type Status = "idle" | "loading" | "error" | "done";

const SYMBOL_KINDS: Array<SymbolRef["kind"] | "all"> = [
  "all",
  "function",
  "arrow_function",
  "function_expression",
  "class",
  "method",
];

export function RepoAnalyzer() {
  const [url, setUrl] = useState("");
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    const trimmed = url.trim();
    if (!trimmed) {
      setStatus("error");
      setError("Paste a public GitHub repository URL to continue.");
      return;
    }
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    // Clear the previous repo immediately so stale results/citations can
    // never be mistaken for the new run's (also unmounts Ask/Search state).
    setResult(null);
    setStatus("loading");
    setError(null);
    try {
      const data = await analyzeRepository(trimmed, controller.signal);
      setResult(data);
      setStatus("done");
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        setStatus("idle");
        return;
      }
      setResult(null);
      setStatus("error");
      setError(
        err instanceof AnalysisApiError
          ? err.message
          : "Something went wrong while analysing the repository.",
      );
    }
  }

  function handleCancel(): void {
    abortRef.current?.abort();
  }

  const loading = status === "loading";

  return (
    <div className="w-full">
      <form onSubmit={handleSubmit} className="flex flex-col gap-3 sm:flex-row" noValidate>
        <div className="flex-1">
          <label className="sr-only" htmlFor="repo-url">
            GitHub repository URL
          </label>
          <input
            id="repo-url"
            type="url"
            inputMode="url"
            autoComplete="off"
            spellCheck={false}
            placeholder="https://github.com/owner/repository"
            value={url}
            onChange={(event) => {
              setUrl(event.target.value);
              if (status === "error") setStatus("idle");
            }}
            disabled={loading}
            className="h-12 w-full rounded-lg border border-zinc-800 bg-zinc-950/80 px-3.5 font-mono text-sm text-zinc-100 placeholder:text-zinc-600 focus:border-emerald-400/60 focus:ring-2 focus:ring-emerald-400/20 focus:outline-none disabled:opacity-60"
          />
        </div>
        {loading ? (
          <button
            type="button"
            onClick={handleCancel}
            className="inline-flex h-12 items-center justify-center gap-2 rounded-lg border border-zinc-700 px-5 text-sm font-semibold text-zinc-200 transition-colors hover:bg-zinc-900 focus-visible:ring-2 focus-visible:ring-emerald-200 focus-visible:outline-none"
          >
            <X className="h-4 w-4" aria-hidden />
            Cancel
          </button>
        ) : (
          <button
            type="submit"
            className="inline-flex h-12 items-center justify-center gap-2 rounded-lg bg-emerald-400 px-5 text-sm font-semibold text-zinc-950 transition-colors hover:bg-emerald-300 focus-visible:ring-2 focus-visible:ring-emerald-200 focus-visible:outline-none"
          >
            Analyze Repository
            <ArrowRight className="h-4 w-4" aria-hidden />
          </button>
        )}
      </form>

      <div aria-live="polite">
        {loading && (
          <p className="mt-3 flex items-center gap-2 text-sm text-zinc-300" role="status">
            <Loader2 className="h-4 w-4 animate-spin text-emerald-400" aria-hidden />
            Cloning the repository and parsing its sources — large repositories can
            take a minute or two.
          </p>
        )}
        {status === "error" && error && (
          <p
            className="mt-3 flex items-start gap-2 rounded-lg border border-red-900/70 bg-red-950/40 px-3.5 py-2.5 text-sm text-red-200"
            role="alert"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
            {error}
          </p>
        )}
        {!loading && status !== "error" && (
          <p className="mt-3 text-xs text-zinc-600">
            Public repositories only. The repository is cloned shallowly and parsed —
            its code is never executed.
          </p>
        )}
      </div>

      {result && status === "done" && <AnalysisResults result={result} />}
    </div>
  );
}

interface OpenFileTarget {
  path: string;
  startLine?: number;
  endLine?: number;
}

function AnalysisResults({ result }: { result: AnalysisResponse }) {
  const { repository, statistics: s } = result;
  const [openTarget, setOpenTarget] = useState<OpenFileTarget | null>(null);

  const openFile = (target: OpenFileTarget) => setOpenTarget(target);

  return (
    <section className="mt-10 flex flex-col gap-8" aria-label="Analysis results">
      <div>
        <h2 className="text-xl font-semibold tracking-tight text-zinc-50">
          <a
            href={repository.url}
            target="_blank"
            rel="noreferrer"
            className="underline decoration-emerald-400/60 underline-offset-4 hover:text-emerald-300"
          >
            {repository.owner}/{repository.name}
          </a>
        </h2>
        <p className="mt-1 text-sm text-zinc-400">
          Structural analysis from the latest commit (shallow clone). All values are
          measured from the parsed source trees.
          {repository.commit_sha && (
            <>
              {" "}Analysed commit{" "}
              <code className="font-mono text-zinc-300">
                {repository.commit_sha.slice(0, 7)}
              </code>
              .
            </>
          )}
        </p>
        {result.warnings.length > 0 && (
          <div className="mt-4 rounded-lg border border-amber-900/70 bg-amber-950/30 px-4 py-3">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-amber-200">
              <AlertTriangle className="h-4 w-4" aria-hidden />
              {result.warnings.length} warning{result.warnings.length === 1 ? "" : "s"}
            </h3>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-amber-100/80">
              {result.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard label="Files analysed" value={s.total_files} />
        <StatCard label="Lines of code" value={s.lines_of_code} hint={`${s.lines_comment} comment · ${s.lines_blank} blank`} />
        <StatCard label="Functions" value={s.function_count} icon={<SquareFunction className="h-4 w-4" aria-hidden />} />
        <StatCard label="Classes" value={s.class_count} icon={<Box className="h-4 w-4" aria-hidden />} />
        <StatCard label="Methods" value={s.method_count} />
        <StatCard label="Imports" value={s.import_count} icon={<Upload className="h-4 w-4" aria-hidden />} />
        <StatCard label="Exports" value={s.export_count} />
        <StatCard label="Files skipped" value={s.skipped_files} hint="excluded or over limit" />
      </div>

      <OverviewSection result={result} onOpenFile={openFile} />
      <SearchSection result={result} onOpenFile={openFile} />
      <AnswersSection result={result} onOpenFile={openFile} />

      <LanguageDistribution javascript={s.javascript_files} typescript={s.typescript_files} />
      <LargestFiles result={result} />
      <FilesSection
        result={result}
        selectedPath={openTarget?.path ?? null}
        onSelectFile={(path) =>
          setOpenTarget((current) =>
            current?.path === path ? null : { path },
          )
        }
      />
      {openTarget && (
        <FileDetailView
          result={result}
          path={openTarget.path}
          focusStart={openTarget.startLine}
          focusEnd={openTarget.endLine}
          onSelect={(path) => openFile({ path })}
          onClose={() => setOpenTarget(null)}
        />
      )}
      <SymbolsSection result={result} />
      <ImportsExportsSection result={result} />
    </section>
  );
}

function OverviewSection({
  result,
  onOpenFile,
}: {
  result: AnalysisResponse;
  onOpenFile: (target: OpenFileTarget) => void;
}) {
  const entryPoints = result.entry_points;
  return (
    <section aria-label="Start here">
      <h3 className="flex items-center gap-2 text-base font-semibold text-zinc-100">
        <Compass className="h-4 w-4 text-emerald-400" aria-hidden />
        Start here
      </h3>
      {entryPoints.length === 0 ? (
        <p className="mt-2 text-sm text-zinc-400">
          No confident entry point found in this repository — the evidence
          is weak. Try the search below, or start from the files list.
        </p>
      ) : (
        <ul className="mt-3 space-y-2">
          {entryPoints.map((entry) => (
            <li
              key={entry.path}
              className="rounded-xl border border-zinc-800 bg-zinc-900/40 px-4 py-3"
            >
              <button
                type="button"
                onClick={() => onOpenFile({ path: entry.path })}
                className="font-mono text-sm font-medium text-emerald-300 underline decoration-emerald-700 underline-offset-4 hover:text-emerald-200 focus-visible:ring-2 focus-visible:ring-emerald-200 focus-visible:outline-none"
                aria-label={`Open ${entry.path}`}
              >
                {entry.path}
              </button>{" "}
              <span
                className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${
                  entry.confidence === "confirmed"
                    ? "bg-emerald-950 text-emerald-300"
                    : "bg-zinc-800 text-zinc-300"
                }`}
              >
                {entry.confidence === "confirmed" ? "confirmed" : "likely"}
              </span>
              <p className="mt-1 text-sm text-zinc-400">{entry.reason}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function SearchSection({
  result,
  onOpenFile,
}: {
  result: AnalysisResponse;
  onOpenFile: (target: OpenFileTarget) => void;
}) {
  const [query, setQuery] = useState("");
  const results = useMemo(
    () => searchResults(query, result.files, result.symbols),
    [query, result.files, result.symbols],
  );

  return (
    <section aria-label="Search files and symbols">
      <h3 className="flex items-center gap-2 text-base font-semibold text-zinc-100">
        <Search className="h-4 w-4 text-emerald-400" aria-hidden />
        Search files &amp; symbols
      </h3>
      <div className="mt-3">
        <label className="sr-only" htmlFor="unified-search">
          Search file paths and symbol names
        </label>
        <input
          id="unified-search"
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search a symbol (e.g. updateDocument) or file path…"
          className="h-11 w-full rounded-lg border border-zinc-800 bg-zinc-950/80 px-3.5 text-sm text-zinc-100 placeholder:text-zinc-600 focus:border-emerald-400/60 focus:ring-2 focus:ring-emerald-400/20 focus:outline-none"
        />
      </div>
      {query.trim() && (
        <ul className="mt-3 max-h-80 space-y-1.5 overflow-y-auto pr-1" aria-live="polite">
          {results.map((item, index) => (
            <li key={`${item.kind}:${item.path}:${item.startLine}:${item.title}:${index}`}>
              <button
                type="button"
                onClick={() =>
                  onOpenFile(
                    item.kind === "symbol"
                      ? {
                          path: item.path,
                          startLine: item.startLine,
                          endLine: item.endLine,
                        }
                      : { path: item.path },
                  )
                }
                className="flex w-full flex-wrap items-baseline gap-x-3 gap-y-1 rounded-lg border border-zinc-800/80 bg-zinc-900/30 px-3.5 py-2 text-left text-sm transition-colors hover:border-emerald-900 hover:bg-zinc-900/70 focus-visible:ring-2 focus-visible:ring-emerald-200 focus-visible:outline-none"
                aria-label={`Open ${item.title} in ${item.path} at line ${item.startLine}`}
              >
                <span className="font-mono font-medium text-zinc-100">{item.title}</span>
                <span className="rounded bg-zinc-800 px-1.5 py-0.5 text-[11px] text-zinc-300">
                  {item.kind}
                </span>
                <span className="ml-auto font-mono text-xs text-zinc-500">
                  {item.path}:{item.startLine}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {query.trim() && results.length === 0 && (
        <p className="mt-3 text-sm text-zinc-500">
          No files or symbols match “{query.trim()}”.
        </p>
      )}
    </section>
  );
}

function AnswersSection({
  result,
  onOpenFile,
}: {
  result: AnalysisResponse;
  onOpenFile: (target: OpenFileTarget) => void;
}) {
  const [question, setQuestion] = useState("");
  const [status, setStatus] = useState<"idle" | "loading" | "error" | "done">("idle");
  const [error, setError] = useState<string | null>(null);
  const [answer, setAnswer] = useState<AskResponse | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const requestRef = useRef(0);

  useEffect(() => {
    return () => abortRef.current?.abort();
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed) {
      setStatus("error");
      setError("Ask a question about this repository to continue.");
      return;
    }
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const requestId = ++requestRef.current;
    setStatus("loading");
    setError(null);
    try {
      const data = await askRepository(result.repository.url, trimmed, controller.signal);
      if (requestRef.current !== requestId) return; // superseded: ignore late response
      setAnswer(data);
      setStatus("done");
    } catch (err) {
      if (requestRef.current !== requestId) return;
      if (err instanceof DOMException && err.name === "AbortError") {
        setStatus("idle");
        return;
      }
      setAnswer(null);
      setStatus("error");
      setError(
        err instanceof AnalysisApiError
          ? err.message
          : "Something went wrong while answering.",
      );
    }
  }

  const loading = status === "loading";

  return (
    <section aria-label="Ask about this repository">
      <h3 className="flex items-center gap-2 text-base font-semibold text-zinc-100">
        <MessagesSquare className="h-4 w-4 text-emerald-400" aria-hidden />
        Ask where to make a change
      </h3>
      <form onSubmit={handleSubmit} className="mt-3 flex flex-col gap-3 sm:flex-row" noValidate>
        <div className="flex-1">
          <label className="sr-only" htmlFor="ask-question">
            Question about this repository
          </label>
          <input
            id="ask-question"
            type="text"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="e.g. Where do I change how documents are saved?"
            disabled={loading}
            className="h-11 w-full rounded-lg border border-zinc-800 bg-zinc-950/80 px-3.5 text-sm text-zinc-100 placeholder:text-zinc-600 focus:border-emerald-400/60 focus:ring-2 focus:ring-emerald-400/20 focus:outline-none disabled:opacity-60"
          />
        </div>
        <button
          type="submit"
          disabled={loading}
          className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-emerald-400 px-5 text-sm font-semibold text-zinc-950 transition-colors hover:bg-emerald-300 focus-visible:ring-2 focus-visible:ring-emerald-200 focus-visible:outline-none disabled:opacity-60"
        >
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
          ) : (
            <ArrowRight className="h-4 w-4" aria-hidden />
          )}
          Ask
        </button>
      </form>

      <div aria-live="polite">
        {loading && (
          <p className="mt-3 flex items-center gap-2 text-sm text-zinc-300" role="status">
            <Loader2 className="h-4 w-4 animate-spin text-emerald-400" aria-hidden />
            Searching the analysed code for evidence…
          </p>
        )}
        {status === "error" && error && (
          <p className="mt-3 flex items-start gap-2 rounded-lg border border-red-900/70 bg-red-950/40 px-3.5 py-2.5 text-sm text-red-200" role="alert">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
            {error}
          </p>
        )}
      </div>

      {answer && status === "done" && (
        <div className="mt-4 rounded-xl border border-zinc-800 bg-zinc-900/40 px-4 py-4">
          <div className="flex flex-wrap items-center gap-2">
            <h4 className="text-base font-semibold text-zinc-50">Answer</h4>
            {answer.evidence_strength === "weak" && (
              <span className="rounded bg-amber-950 px-1.5 py-0.5 text-[11px] font-medium text-amber-300">
                low confidence — best matches
              </span>
            )}
          </div>
          <p className="mt-2 text-sm whitespace-pre-line text-zinc-200">{answer.answer}</p>
          {answer.provider_status === "unavailable" && (
            <p className="mt-3 flex items-start gap-2 rounded-lg border border-amber-900/70 bg-amber-950/30 px-3 py-2 text-sm text-amber-100">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
              AI explanation is unavailable right now — showing the retrieved
              evidence directly.
            </p>
          )}
          {answer.provider_status === "not_configured" && (
            <p className="mt-3 text-xs text-zinc-500">
              Evidence-based answer (no AI key configured).
            </p>
          )}

          {answer.citations.length > 0 && (
            <div className="mt-4">
              <h5 className="text-sm font-semibold text-zinc-100">Citations</h5>
              <ul className="mt-2 space-y-1.5">
                {answer.citations.map((citation, index) => (
                  <CitationRow
                    key={`${citation.file_path}:${citation.start_line}:${index}`}
                    citation={citation}
                    onOpenFile={onOpenFile}
                  />
                ))}
              </ul>
            </div>
          )}

          {answer.matches.length > 0 && (
            <div className="mt-4">
              <h5 className="text-sm font-semibold text-zinc-100">More matches</h5>
              <ul className="mt-2 space-y-1.5">
                {answer.matches.map((citation, index) => (
                  <CitationRow
                    key={`match:${citation.file_path}:${citation.start_line}:${index}`}
                    citation={citation}
                    onOpenFile={onOpenFile}
                  />
                ))}
              </ul>
            </div>
          )}

          {answer.unverified_parts.length > 0 && (
            <div className="mt-4 rounded-lg border border-zinc-800 bg-zinc-950/40 px-3.5 py-3">
              <h5 className="text-sm font-semibold text-zinc-100">Still unverified</h5>
              <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm text-zinc-400">
                {answer.unverified_parts.map((part) => (
                  <li key={part}>{part}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

function CitationRow({
  citation,
  onOpenFile,
}: {
  citation: CitationRef;
  onOpenFile: (target: OpenFileTarget) => void;
}) {
  return (
    <li className="rounded-lg border border-zinc-800/80 bg-zinc-950/40 px-3.5 py-2 text-sm">
      <span className="flex flex-wrap items-baseline gap-x-2">
        <button
          type="button"
          onClick={() =>
            onOpenFile({
              path: citation.file_path,
              startLine: citation.start_line,
              endLine: citation.end_line,
            })
          }
          className="font-mono text-sm text-emerald-300 underline decoration-emerald-700 underline-offset-4 hover:text-emerald-200 focus-visible:ring-2 focus-visible:ring-emerald-200 focus-visible:outline-none"
          aria-label={`Open cited lines in ${citation.file_path}`}
        >
          {citation.file_path}:{citation.start_line}
        </button>
        <span className="text-zinc-400">{citation.label}</span>
        {citation.url && (
          <a
            href={citation.url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 text-xs text-zinc-400 underline decoration-zinc-700 underline-offset-4 hover:text-emerald-300"
            aria-label={`View ${citation.file_path} at the analysed commit on GitHub`}
          >
            GitHub @ analysed commit
            <ExternalLink className="h-3 w-3" aria-hidden />
          </a>
        )}
      </span>
      {citation.snippet && (
        <code className="mt-1 block font-mono text-xs whitespace-pre-wrap text-zinc-500">
          {citation.snippet}
        </code>
      )}
    </li>
  );
}

function StatCard({
  label,
  value,
  hint,
  icon,
}: {
  label: string;
  value: number;
  hint?: string;
  icon?: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 px-4 py-3">
      <p className="flex items-center gap-1.5 text-xs font-medium tracking-wide text-zinc-500 uppercase">
        {icon}
        {label}
      </p>
      <p className="mt-1 text-2xl font-semibold text-zinc-50">{value.toLocaleString()}</p>
      {hint && <p className="mt-0.5 text-xs text-zinc-500">{hint}</p>}
    </div>
  );
}

function LanguageDistribution({
  javascript,
  typescript,
}: {
  javascript: number;
  typescript: number;
}) {
  const total = javascript + typescript;
  const jsPct = total === 0 ? 0 : Math.round((javascript / total) * 100);
  const tsPct = total === 0 ? 0 : 100 - jsPct;
  return (
    <section aria-label="Language distribution">
      <h3 className="text-base font-semibold text-zinc-100">Languages</h3>
      <div className="mt-3 flex h-3 overflow-hidden rounded-full bg-zinc-800" role="img" aria-label={`JavaScript ${jsPct}%, TypeScript ${tsPct}%`}>
        <div className="bg-amber-400" style={{ width: `${jsPct}%` }} />
        <div className="bg-sky-400" style={{ width: `${tsPct}%` }} />
      </div>
      <div className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-sm text-zinc-400">
        <span>
          <span className="mr-1.5 inline-block h-2.5 w-2.5 rounded-sm bg-amber-400" aria-hidden />
          JavaScript — {javascript} file{javascript === 1 ? "" : "s"} ({jsPct}%)
        </span>
        <span>
          <span className="mr-1.5 inline-block h-2.5 w-2.5 rounded-sm bg-sky-400" aria-hidden />
          TypeScript — {typescript} file{typescript === 1 ? "" : "s"} ({tsPct}%)
        </span>
      </div>
    </section>
  );
}

function LargestFiles({ result }: { result: AnalysisResponse }) {
  const largest = result.statistics.largest_files;
  if (largest.length === 0) return null;
  return (
    <section aria-label="Largest files">
      <h3 className="flex items-center gap-2 text-base font-semibold text-zinc-100">
        <FileCode2 className="h-4 w-4 text-emerald-400" aria-hidden />
        Largest files
      </h3>
      <ol className="mt-3 space-y-1.5">
        {largest.map((file) => (
          <li
            key={file.id}
            className="flex items-baseline justify-between gap-4 rounded-lg border border-zinc-800/80 bg-zinc-900/30 px-3.5 py-2 text-sm"
          >
            <span className="truncate font-mono text-zinc-200">{file.path}</span>
            <span className="shrink-0 text-zinc-500">
              {file.lines_total.toLocaleString()} lines
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}

function FilesSection({
  result,
  selectedPath,
  onSelectFile,
}: {
  result: AnalysisResponse;
  selectedPath: string | null;
  onSelectFile: (path: string) => void;
}) {
  const [query, setQuery] = useState("");
  const files = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q
      ? result.files.filter((f) => f.path.toLowerCase().includes(q))
      : result.files;
  }, [query, result.files]);

  return (
    <section aria-label="Analysed files">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="flex items-center gap-2 text-base font-semibold text-zinc-100">
          <Braces className="h-4 w-4 text-emerald-400" aria-hidden />
          Files ({files.length})
        </h3>
        <div>
          <label className="sr-only" htmlFor="file-filter">
            Filter files by path
          </label>
          <input
            id="file-filter"
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Filter by path…"
            className="h-9 rounded-lg border border-zinc-800 bg-zinc-950/80 px-3 text-sm text-zinc-100 placeholder:text-zinc-600 focus:border-emerald-400/60 focus:ring-2 focus:ring-emerald-400/20 focus:outline-none"
          />
        </div>
      </div>
      <div className="mt-3 overflow-x-auto rounded-xl border border-zinc-800">
        <table className="w-full min-w-[640px] text-left text-sm">
          <thead className="bg-zinc-900/70 text-xs tracking-wide text-zinc-500 uppercase">
            <tr>
              <th scope="col" className="px-4 py-2.5 font-medium">Path</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Language</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Lines</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Funcs</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Classes</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Imports</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Exports</th>
            </tr>
          </thead>
          <tbody>
            {files.map((file) => (
              <tr
                key={file.id}
                className={`border-t border-zinc-800/70 ${
                  file.path === selectedPath ? "bg-emerald-950/30" : ""
                }`}
              >
                <td className="max-w-xs truncate px-4 py-2 font-mono text-zinc-200" title={file.path}>
                  <button
                    type="button"
                    onClick={() => onSelectFile(file.path)}
                    aria-label={`Open dependency details for ${file.path}`}
                    aria-expanded={file.path === selectedPath}
                    className="text-left font-mono text-zinc-100 underline decoration-zinc-600 underline-offset-4 transition-colors hover:text-emerald-300 hover:decoration-emerald-400 focus-visible:ring-2 focus-visible:ring-emerald-200 focus-visible:outline-none"
                  >
                    {file.path}
                  </button>
                  {file.has_parse_error && (
                    <span className="ml-2 rounded bg-amber-950 px-1.5 py-0.5 text-[11px] font-medium text-amber-300">
                      parse errors
                    </span>
                  )}
                </td>
                <td className="px-4 py-2 text-zinc-400">{file.language}</td>
                <td className="px-4 py-2 text-zinc-400">{file.lines_total.toLocaleString()}</td>
                <td className="px-4 py-2 text-zinc-400">{file.function_count}</td>
                <td className="px-4 py-2 text-zinc-400">{file.class_count}</td>
                <td className="px-4 py-2 text-zinc-400">{file.import_count}</td>
                <td className="px-4 py-2 text-zinc-400">{file.export_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {files.length === 0 && (
          <p className="px-4 py-6 text-center text-sm text-zinc-500">No files match.</p>
        )}
      </div>
    </section>
  );
}

function FileDetailView({
  result,
  path,
  focusStart,
  focusEnd,
  onSelect,
  onClose,
}: {
  result: AnalysisResponse;
  path: string;
  focusStart?: number;
  focusEnd?: number;
  onSelect: (path: string) => void;
  onClose: () => void;
}) {
  const file = result.files.find((f) => f.path === path);
  if (!file) return null;

  const imports = result.imports.filter((imp) => imp.file_path === path);
  const importedBy = result.imports.filter((imp) => imp.resolved_path === path);
  const focusedSymbols =
    focusStart !== undefined
      ? result.symbols.filter(
          (symbol) =>
            symbol.file_path === path &&
            symbol.start_line <= (focusEnd ?? focusStart) &&
            symbol.end_line >= focusStart,
        )
      : [];

  return (
    <div
      className="mt-4 rounded-xl border border-emerald-900/60 bg-zinc-900/50 px-4 py-4"
      aria-label={`Dependencies of ${path}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="break-all font-mono text-base font-semibold text-zinc-50">
            {file.path}
          </h3>
          <p className="mt-1 text-sm text-zinc-400">
            {file.language} · {file.lines_total.toLocaleString()} lines ·{" "}
            {file.function_count} functions · {file.class_count} classes ·{" "}
            {file.import_count} imports · {file.export_count} exports
            {file.has_parse_error && (
              <span className="ml-2 rounded bg-amber-950 px-1.5 py-0.5 text-[11px] font-medium text-amber-300">
                parse errors
              </span>
            )}
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close file details"
          className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-zinc-700 text-zinc-300 transition-colors hover:bg-zinc-800 focus-visible:ring-2 focus-visible:ring-emerald-200 focus-visible:outline-none"
        >
          <X className="h-4 w-4" aria-hidden />
        </button>
      </div>

      {focusStart !== undefined && (
        <div
          className="mt-3 rounded-lg border border-amber-900/70 bg-amber-950/30 px-3.5 py-2.5 text-sm text-amber-100"
          role="status"
        >
          Cited lines{" "}
          <span className="font-mono font-semibold">
            {focusStart}
            {focusEnd !== undefined && focusEnd !== focusStart
              ? `–${focusEnd}`
              : ""}
          </span>
          {focusedSymbols.length > 0 && (
            <span>
              {" "}
              —{" "}
              {focusedSymbols.map((symbol) => (
                <span key={symbol.id} className="mr-2 font-mono">
                  {symbol.name} ({symbol.start_line}–{symbol.end_line})
                </span>
              ))}
            </span>
          )}
        </div>
      )}

      <div className="mt-4 grid gap-6 md:grid-cols-2">
        <section aria-label={`Imports of ${path}`}>
          <h4 className="text-sm font-semibold text-zinc-100">
            Imports ({imports.length})
          </h4>
          {imports.length === 0 ? (
            <p className="mt-2 text-sm text-zinc-500">This file imports nothing.</p>
          ) : (
            <ul className="mt-2 space-y-1.5">
              {imports.map((imp, index) => (
                <li
                  key={`${imp.source}:${imp.start_line}:${index}`}
                  className="rounded-lg border border-zinc-800/80 bg-zinc-950/40 px-3 py-2 text-sm"
                >
                  <span className="font-mono text-zinc-100">{imp.source}</span>{" "}
                  <span className="text-xs text-zinc-500">
                    ({imp.kind} · line {imp.start_line})
                  </span>
                  {imp.resolved_path ? (
                    <span className="block">
                      <span className="text-zinc-600" aria-hidden>
                        →{" "}
                      </span>
                      <button
                        type="button"
                        onClick={() => onSelect(imp.resolved_path as string)}
                        className="font-mono text-sm text-emerald-300 underline decoration-emerald-600 underline-offset-4 hover:text-emerald-200 focus-visible:ring-2 focus-visible:ring-emerald-200 focus-visible:outline-none"
                        aria-label={`Open ${imp.resolved_path}`}
                      >
                        {imp.resolved_path}
                      </button>
                    </span>
                  ) : (
                    <span className="block text-xs text-zinc-600">
                      package or unresolved — not clickable
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section aria-label={`Files importing ${path}`}>
          <h4 className="text-sm font-semibold text-zinc-100">
            Imported by ({importedBy.length})
          </h4>
          {importedBy.length === 0 ? (
            <p className="mt-2 text-sm text-zinc-500">
              No analysed file imports this one.
            </p>
          ) : (
            <ul className="mt-2 space-y-1.5">
              {importedBy.map((imp, index) => (
                <li
                  key={`${imp.file_path}:${imp.start_line}:${index}`}
                  className="rounded-lg border border-zinc-800/80 bg-zinc-950/40 px-3 py-2 text-sm"
                >
                  <button
                    type="button"
                    onClick={() => onSelect(imp.file_path)}
                    className="font-mono text-sm text-emerald-300 underline decoration-emerald-600 underline-offset-4 hover:text-emerald-200 focus-visible:ring-2 focus-visible:ring-emerald-200 focus-visible:outline-none"
                    aria-label={`Open ${imp.file_path}`}
                  >
                    {imp.file_path}
                  </button>{" "}
                  <span className="text-xs text-zinc-500">
                    (line {imp.start_line} · via {imp.source})
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}

function SymbolsSection({ result }: { result: AnalysisResponse }) {
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState<(typeof SYMBOL_KINDS)[number]>("all");

  const symbols = useMemo(() => {
    const q = query.trim().toLowerCase();
    return result.symbols.filter((symbol) => {
      if (kind !== "all" && symbol.kind !== kind) return false;
      if (!q) return true;
      return (
        symbol.name.toLowerCase().includes(q) ||
        symbol.file_path.toLowerCase().includes(q)
      );
    });
  }, [kind, query, result.symbols]);

  return (
    <section aria-label="Extracted symbols">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="flex items-center gap-2 text-base font-semibold text-zinc-100">
          <Network className="h-4 w-4 text-emerald-400" aria-hidden />
          Symbols ({symbols.length} of {result.symbols.length})
        </h3>
        <div className="flex gap-2">
          <div>
            <label className="sr-only" htmlFor="symbol-filter">
              Filter symbols by name or path
            </label>
            <input
              id="symbol-filter"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Filter symbols…"
              className="h-9 rounded-lg border border-zinc-800 bg-zinc-950/80 px-3 text-sm text-zinc-100 placeholder:text-zinc-600 focus:border-emerald-400/60 focus:ring-2 focus:ring-emerald-400/20 focus:outline-none"
            />
          </div>
          <div>
            <label className="sr-only" htmlFor="symbol-kind">
              Filter symbols by kind
            </label>
            <select
              id="symbol-kind"
              value={kind}
              onChange={(event) =>
                setKind(event.target.value as (typeof SYMBOL_KINDS)[number])
              }
              className="h-9 rounded-lg border border-zinc-800 bg-zinc-950/80 px-2 text-sm text-zinc-200 focus:border-emerald-400/60 focus:ring-2 focus:ring-emerald-400/20 focus:outline-none"
            >
              {SYMBOL_KINDS.map((k) => (
                <option key={k} value={k}>
                  {k === "all" ? "All kinds" : k.replace(/_/g, " ")}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>
      <ul className="mt-3 max-h-96 space-y-1.5 overflow-y-auto pr-1">
        {symbols.map((symbol) => (
          <li
            key={symbol.id}
            className="flex flex-wrap items-baseline gap-x-3 gap-y-1 rounded-lg border border-zinc-800/80 bg-zinc-900/30 px-3.5 py-2 text-sm"
          >
            <span className="font-mono font-medium text-zinc-100">{symbol.name}</span>
            <span className="rounded bg-zinc-800 px-1.5 py-0.5 text-[11px] text-zinc-300">
              {symbol.kind.replace(/_/g, " ")}
            </span>
            {symbol.exported && (
              <span className="rounded bg-emerald-950 px-1.5 py-0.5 text-[11px] font-medium text-emerald-300">
                exported
              </span>
            )}
            {symbol.parent && (
              <span className="text-xs text-zinc-500">in {symbol.parent}</span>
            )}
            <span className="ml-auto font-mono text-xs text-zinc-500">
              {symbol.file_path}:{symbol.start_line}
              {symbol.end_line !== symbol.start_line ? `–${symbol.end_line}` : ""}
            </span>
          </li>
        ))}
      </ul>
      {symbols.length === 0 && (
        <p className="mt-3 text-sm text-zinc-500">No symbols match the current filters.</p>
      )}
    </section>
  );
}

function ImportsExportsSection({ result }: { result: AnalysisResponse }) {
  return (
    <div className="grid gap-8 md:grid-cols-2">
      <section aria-label="Imports">
        <h3 className="text-base font-semibold text-zinc-100">
          Imports ({result.imports.length})
        </h3>
        <ul className="mt-3 max-h-80 space-y-1.5 overflow-y-auto pr-1">
          {result.imports.map((imp, index) => (
            <li
              key={`${imp.file_path}:${imp.start_line}:${imp.source}:${index}`}
              className="rounded-lg border border-zinc-800/80 bg-zinc-900/30 px-3.5 py-2 text-sm"
            >
              <span className="font-mono text-zinc-100">{imp.source}</span>{" "}
              <span className="text-xs text-zinc-500">({imp.kind})</span>
              <span className="block truncate font-mono text-xs text-zinc-500" title={`${imp.file_path}:${imp.start_line}`}>
                {imp.file_path}:{imp.start_line}
              </span>
            </li>
          ))}
        </ul>
        {result.imports.length === 0 && (
          <p className="mt-3 text-sm text-zinc-500">No imports were found.</p>
        )}
      </section>
      <section aria-label="Exports">
        <h3 className="text-base font-semibold text-zinc-100">
          Exports ({result.exports.length})
        </h3>
        <ul className="mt-3 max-h-80 space-y-1.5 overflow-y-auto pr-1">
          {result.exports.map((exp, index) => (
            <li
              key={`${exp.file_path}:${exp.start_line}:${exp.name}:${index}`}
              className="rounded-lg border border-zinc-800/80 bg-zinc-900/30 px-3.5 py-2 text-sm"
            >
              <span className="font-mono text-zinc-100">{exp.name}</span>{" "}
              <span className="text-xs text-zinc-500">({exp.kind})</span>
              <span className="block truncate font-mono text-xs text-zinc-500" title={`${exp.file_path}:${exp.start_line}`}>
                {exp.file_path}:{exp.start_line}
              </span>
            </li>
          ))}
        </ul>
        {result.exports.length === 0 && (
          <p className="mt-3 text-sm text-zinc-500">No exports were found.</p>
        )}
      </section>
    </div>
  );
}
