/**
 * Shared demo/empty payloads for the in-app API mirror.
 *
 * The real analytics data comes from the FastAPI backend under
 * `backend/`. When that backend is not reachable (e.g. in the Lovable
 * preview), these routes serve well-formed empty payloads so the
 * dashboard renders proper empty states instead of error states.
 */

export const overview = {
  total_tests: 0,
  passing: 0,
  failing: 0,
  coverage: null,
  open_findings: 0,
  severity: { critical: 0, high: 0, medium: 0, low: 0 },
  p95_ms: null,
  jobs_analyzed: 0,
};

export const tests = { total: 0, passing: 0, failing: 0, runs: [] };
export const coverage = {
  line_coverage: null,
  branch_coverage: null,
  uncovered_lines: 0,
  packages: [],
  files: [],
};
export const security = {
  total: 0,
  severity: { critical: 0, high: 0, medium: 0, low: 0 },
  findings: [],
};
export const performance = { p50_ms: null, p95_ms: null, p99_ms: null, benchmarks: [] };
export const reports: unknown[] = [];
export const projects: unknown[] = [];
export const jobs = { items: [], total: 0 };

export const json = (data: unknown, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json" },
  });
