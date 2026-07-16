/**
 * API client for the FastAPI backend.
 *
 * Base URL comes from `VITE_API_BASE_URL` (build-time env), defaulting to
 * `http://localhost:8000/api/v1` for local dev. All endpoints are typed
 * loosely on purpose — the dashboard is tolerant of missing fields so a
 * fresh backend with no data renders empty states instead of crashing.
 */

const RAW_BASE =
  (typeof import.meta !== "undefined" && import.meta.env?.VITE_API_BASE_URL) ||
  "/api/v1";

export const API_BASE = RAW_BASE.replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "content-type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      msg = body?.detail ?? body?.message ?? msg;
    } catch {}
    throw new ApiError(res.status, msg);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

// ---------- Types (loose) ------------------------------------------------

export interface JobRead {
  id: string;
  project: string;
  target_path: string;
  engines: string[];
  status: string;
  progress: number;
  error: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface EngineExecutionRead {
  id: string;
  engine: string;
  status: string;
  attempts: number;
  duration_ms: number | null;
  started_at: string | null;
  finished_at: string | null;
  error: string | null;
  metrics: Record<string, unknown>;
}

export interface AnalysisResultRead {
  id: string;
  engine: string;
  summary: string;
  findings_count: number;
  severity_counts: Record<string, number>;
  data: Record<string, unknown>;
  report_id: string | null;
}

export type JobDetail = JobRead & {
  executions: EngineExecutionRead[];
  results: AnalysisResultRead[];
};

export interface ProjectSummary {
  name: string;
  job_count: number;
  updated_at: string | null;
  coverage: number | null;
  tests: number | null;
  findings: number | null;
  language: string;
  latest_job_id: string | null;
  latest_status: string | null;
}

export interface OverviewStats {
  total_tests: number;
  passing: number;
  failing: number;
  coverage: number | null;
  open_findings: number;
  severity: Record<string, number>;
  p95_ms: number | null;
  jobs_analyzed: number;
}

export interface TestsStats {
  total: number;
  passing: number;
  failing: number;
  runs: {
    job_id: string;
    project: string;
    status: string;
    passed: number;
    failed: number;
    duration_ms: number | null;
    created_at: string;
  }[];
}

export interface CoverageStats {
  line_coverage: number | null;
  branch_coverage: number | null;
  uncovered_lines: number;
  packages: { name: string; lines: number; branches: number }[];
  files: { file: string; coverage: number }[];
}

export interface SecurityStats {
  total: number;
  severity: Record<string, number>;
  findings: {
    project: string;
    rule: string;
    scanner: string;
    file: string;
    line: number | null;
    severity: string;
    title: string;
  }[];
}

export interface PerformanceStats {
  p50_ms: number | null;
  p95_ms: number | null;
  p99_ms: number | null;
  benchmarks: {
    project: string;
    name: string;
    p50_ms: number | null;
    p95_ms: number | null;
    created_at: string;
  }[];
}

export interface ReportItem {
  job_id: string;
  project: string;
  report_id: string | null;
  status: string;
  created_at: string;
  artifacts: unknown[];
}

// ---------- API surface --------------------------------------------------

export interface CreateProjectResult {
  project: ProjectSummary & { source: "zip" | "git" | "path"; source_ref: string };
  job: JobRead;
}

export const api = {
  listProjects: () => request<ProjectSummary[]>("/projects"),
  overview: () => request<OverviewStats>("/stats/overview"),
  tests: () => request<TestsStats>("/stats/tests"),
  coverage: () => request<CoverageStats>("/stats/coverage"),
  security: () => request<SecurityStats>("/stats/security"),
  performance: () => request<PerformanceStats>("/stats/performance"),
  reports: () => request<ReportItem[]>("/reports"),

  listJobs: (limit = 20) =>
    request<{ items: JobRead[]; total: number }>(`/jobs?limit=${limit}`),
  getJob: (id: string) => request<JobDetail>(`/jobs/${id}`),
  createJob: (payload: {
    project: string;
    target_path: string;
    engines?: string[];
    options?: Record<string, unknown>;
  }) =>
    request<JobRead>("/jobs", { method: "POST", body: JSON.stringify(payload) }),
  cancelJob: (id: string) =>
    request<JobRead>(`/jobs/${id}/cancel`, { method: "POST" }),

  createProjectFromGit: (payload: { git_url: string; name?: string }) =>
    request<CreateProjectResult>("/projects", { method: "POST", body: JSON.stringify(payload) }),
  createProjectFromPath: (payload: { local_path: string; name?: string }) =>
    request<CreateProjectResult>("/projects", { method: "POST", body: JSON.stringify(payload) }),
  uploadProjectFile: async (file: File, name?: string): Promise<CreateProjectResult> => {
    const fd = new FormData();
    fd.append("file", file);
    if (name) fd.append("name", name);
    const res = await fetch(`${API_BASE}/projects`, { method: "POST", body: fd });
    if (!res.ok) {
      let msg = `${res.status} ${res.statusText}`;
      try { const b = await res.json(); msg = b?.detail ?? msg; } catch {}
      throw new ApiError(res.status, msg);
    }
    return (await res.json()) as CreateProjectResult;
  },
};

/** Build the ws://... URL for the /ws/jobs endpoint from API_BASE. */
export function jobsWebSocketUrl(jobId?: string): string {
  const httpUrl = new URL(`${API_BASE}/ws/jobs`, window.location.origin);
  httpUrl.protocol = httpUrl.protocol === "https:" ? "wss:" : "ws:";
  if (jobId) httpUrl.searchParams.set("job_id", jobId);
  return httpUrl.toString();
}
