/**
 * API Service Layer — QueryMind
 * All backend calls are centralised here.
 * Base URL reads from REACT_APP_API_URL env var (fallback to /api).
 */

const BASE_URL = process.env.REACT_APP_API_URL || "/api";

/* ─── helpers ─────────────────────────────────────────── */

async function request(path, body) {
  const res = await fetch(`${BASE_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  const data = await res.json().catch(() => ({}));

  if (!res.ok) {
    const message =
      data?.error ||
      data?.message ||
      `Request failed with status ${res.status}`;
    throw new Error(message);
  }

  return data;
}

/* ─── endpoints ───────────────────────────────────────── */

/**
 * Run a SQL query.
 * @returns {{ columns: string[], rows: any[][], rowCount: number, executionTime: string, executionPlan?: object }}
 */
export async function runQuery(sql) {
  return request("/query", { query: sql });
}

/**
 * Debug a SQL query — returns error analysis and suggested fixes.
 * @returns {{ hasError: boolean, errorMessage?: string, errorDetail?: string, errorLine?: number, fix?: string, warnings: object[] }}
 */
export async function debugQuery(sql) {
  return request("/debug-query", { sql });
}

/**
 * Optimise a SQL query — returns performance analysis and rewritten query.
 * @returns {{ summary: string, metrics: object[], suggestions: object[], optimizedQuery: string }}
 */
export async function optimizeQuery(sql) {
  return request("/optimize-query", { sql });
}