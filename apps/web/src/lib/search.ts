import type { FileAnalysis, SymbolRef } from "./types";

export interface SearchResult {
  kind: "symbol" | "file";
  title: string;
  path: string;
  startLine: number;
  endLine: number;
  /** Lower is better: 0 = exact symbol name, 1 = exact file basename, ... */
  tier: number;
  /** Exported definitions outrank same-tier private ones (e.g. a
   *  controller definition before a same-named local handler). */
  exported?: boolean;
}

function basename(path: string): string {
  const parts = path.split("/");
  return parts[parts.length - 1] ?? path;
}

/**
 * Unified exact-first search over file paths and symbol names.
 * Tier 0: symbol name equals query (case-insensitive) — definitions first.
 * Tier 1: file basename equals query. Tier 2: symbol name starts with
 * query. Tier 3: symbol name or path contains query. Tier 4: parent/path
 * contains query. Ties break by path then line, so order is deterministic.
 */
export function searchResults(
  query: string,
  files: FileAnalysis[],
  symbols: SymbolRef[],
  limit = 25,
): SearchResult[] {
  const q = query.trim().toLowerCase();
  if (!q) return [];

  const results: SearchResult[] = [];

  for (const symbol of symbols) {
    const name = symbol.name.toLowerCase();
    let tier: number | null = null;
    if (name === q) tier = 0;
    else if (name.startsWith(q)) tier = 2;
    else if (name.includes(q)) tier = 3;
    else if (
      symbol.file_path.toLowerCase().includes(q) ||
      (symbol.parent?.toLowerCase().includes(q) ?? false)
    )
      tier = 4;
    if (tier !== null) {
      results.push({
        kind: "symbol",
        title: symbol.name,
        path: symbol.file_path,
        startLine: symbol.start_line,
        endLine: symbol.end_line,
        tier,
        exported: symbol.exported,
      });
    }
  }

  for (const file of files) {
    const base = basename(file.path).toLowerCase();
    const pathLower = file.path.toLowerCase();
    let tier: number | null = null;
    if (base === q) tier = 1;
    else if (pathLower.includes(q)) tier = 3;
    if (tier !== null) {
      results.push({
        kind: "file",
        title: file.path,
        path: file.path,
        startLine: 1,
        endLine: file.lines_total,
        tier,
      });
    }
  }

  results.sort(
    (a, b) =>
      a.tier - b.tier ||
      Number(b.exported ?? false) - Number(a.exported ?? false) ||
      a.path.localeCompare(b.path) ||
      a.startLine - b.startLine ||
      a.title.localeCompare(b.title),
  );
  return results.slice(0, limit);
}
