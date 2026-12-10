import { FileCode2, Network, SearchCode } from "lucide-react";

import { RepoAnalyzer } from "@/components/RepoAnalyzer";

const CAPABILITIES = [
  {
    icon: FileCode2,
    title: "Repository structure",
    text: "Languages, entry points, and the files that actually matter — surfaced first, noise filtered out.",
  },
  {
    icon: Network,
    title: "Dependency map",
    text: "Imports and relationships between files, so you can trace how a change ripples through the codebase.",
  },
  {
    icon: SearchCode,
    title: "Where do I change X?",
    text: "Point at the right module before you edit — grounded in the code itself, with file and line references.",
  },
] as const;

export default function Home() {
  return (
    <div className="flex min-h-full flex-1 flex-col bg-zinc-950 font-sans text-zinc-100">
      <header className="border-b border-zinc-900">
        <div className="mx-auto flex w-full max-w-5xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-7 w-7 items-center justify-center rounded-md bg-emerald-400 font-mono text-sm font-bold text-zinc-950">
              C
            </span>
            <span className="text-sm font-semibold tracking-tight">
              CodeMind
            </span>
          </div>
          <span className="rounded-full border border-zinc-800 px-2.5 py-1 font-mono text-[11px] text-zinc-500">
            milestone 1 · structural analysis
          </span>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6">
        <section className="pt-20 pb-14 sm:pt-28">
          <h1 className="max-w-2xl text-4xl leading-[1.1] font-semibold tracking-tight sm:text-5xl">
            Understand an unfamiliar codebase in minutes, not days.
          </h1>
          <p className="mt-5 max-w-xl text-base leading-relaxed text-zinc-400 sm:text-lg">
            Paste a public GitHub repository. CodeMind maps its structure and
            dependencies so you can navigate with intent — which files matter,
            how they connect, and where to make your change.
          </p>

          <div className="mt-9">
            <RepoAnalyzer />
          </div>
        </section>

        <section className="grid gap-px overflow-hidden rounded-xl border border-zinc-900 bg-zinc-900 sm:grid-cols-3">
          {CAPABILITIES.map(({ icon: Icon, title, text }) => (
            <article key={title} className="bg-zinc-950 p-6">
              <Icon className="h-5 w-5 text-emerald-400" aria-hidden />
              <h2 className="mt-4 text-sm font-semibold">{title}</h2>
              <p className="mt-2 text-sm leading-relaxed text-zinc-500">
                {text}
              </p>
            </article>
          ))}
        </section>

        <p className="py-10 text-xs text-zinc-600">
          JavaScript &amp; TypeScript first. Deterministic structural analysis
          underneath; AI explanation on top — never the other way round.
        </p>
      </main>
    </div>
  );
}
