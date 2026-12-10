import type { AnalysisResponse, AskResponse } from "./types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

/** Error carrying the backend's user-facing code/message when available. */
export class AnalysisApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.name = "AnalysisApiError";
    this.code = code;
    this.status = status;
  }
}

interface ApiErrorBody {
  code?: string;
  message?: string;
  detail?: unknown;
}

/**
 * Submit a public GitHub repository URL for structural analysis.
 * Throws AnalysisApiError with a display-ready message on any failure.
 */
export async function analyzeRepository(
  url: string,
  signal?: AbortSignal,
): Promise<AnalysisResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/api/v1/repos/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new AnalysisApiError(
      "network_error",
      "Could not reach the CodeMind API. Make sure the backend is running on port 8000, then try again.",
      0,
    );
  }

  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
    throw new AnalysisApiError(
      body?.code ?? "request_failed",
      body?.message ??
        "The analysis request failed. Check the URL and try again.",
      response.status,
    );
  }

  return (await response.json()) as AnalysisResponse;
}

/**
 * Ask a natural-language question about the analysed repository.
 * Evidence-only by default; the backend may optionally phrase with an LLM.
 * Throws AnalysisApiError with a display-ready message on failure.
 */
export async function askRepository(
  url: string,
  question: string,
  signal?: AbortSignal,
): Promise<AskResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/api/v1/repos/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, question }),
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new AnalysisApiError(
      "network_error",
      "Could not reach the CodeMind API. Make sure the backend is running on port 8000, then try again.",
      0,
    );
  }

  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
    throw new AnalysisApiError(
      body?.code ?? "request_failed",
      body?.message ??
        "The answer request failed. Check the URL and try again.",
      response.status,
    );
  }

  return (await response.json()) as AskResponse;
}
