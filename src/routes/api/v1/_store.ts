/**
 * In-memory project + job store for the preview API mirror.
 *
 * The real backend persists to Postgres and streams progress via the
 * WebSocket in `backend/app/api/v1/endpoints/ws.py`. In the Lovable
 * preview (Cloudflare Worker runtime with no filesystem) we simulate
 * the same shapes here so uploads and progress work end-to-end.
 *
 * State lives on `globalThis` so it survives HMR / module re-eval
 * inside a single isolate.
 */

export type ProjectSource = "zip" | "git" | "path";

export interface StoredProject {
  name: string;
  source: ProjectSource;
  source_ref: string;
  size_bytes: number;
  files: number;
  language: string;
  created_at: string;
  updated_at: string;
  latest_job_id: string | null;
  latest_status: string | null;
  coverage: number | null;
  tests: number | null;
  findings: number | null;
  job_count: number;
}

export interface StoredJob {
  id: string;
  project: string;
  target_path: string;
  engines: string[];
  status: "queued" | "indexing" | "running" | "succeeded" | "failed";
  progress: number;
  phase: string;
  error: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
  updated_at: string;
  log: { at: string; msg: string }[];
}

interface StoreShape {
  projects: Map<string, StoredProject>;
  jobs: Map<string, StoredJob>;
}

const g = globalThis as unknown as { __qs_store?: StoreShape };
if (!g.__qs_store) g.__qs_store = { projects: new Map(), jobs: new Map() };
export const store: StoreShape = g.__qs_store;

export const nowIso = () => new Date().toISOString();
export const newId = () =>
  (globalThis.crypto?.randomUUID?.() ?? `id-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`);

/** Advance a job's simulated progress based on wall-clock time. */
export function tickJob(job: StoredJob): StoredJob {
  if (job.status === "succeeded" || job.status === "failed") return job;
  const startedMs = new Date(job.started_at ?? job.created_at).getTime();
  const elapsed = (Date.now() - startedMs) / 1000;
  const total = 14; // seconds until "complete"
  const p = Math.min(100, Math.max(1, Math.round((elapsed / total) * 100)));

  let phase = "Extracting archive";
  let status: StoredJob["status"] = "indexing";
  if (p < 15) { phase = "Extracting archive"; status = "indexing"; }
  else if (p < 35) { phase = "Chunking & embedding for RAG"; status = "indexing"; }
  else if (p < 55) { phase = "Running tests & coverage"; status = "running"; }
  else if (p < 75) { phase = "Security scan"; status = "running"; }
  else if (p < 95) { phase = "Performance analysis & report"; status = "running"; }
  else { phase = "Complete"; status = "succeeded"; }

  const wasPhase = job.phase;
  job.progress = p;
  job.phase = phase;
  job.status = status;
  job.updated_at = nowIso();
  if (wasPhase !== phase) job.log.push({ at: nowIso(), msg: phase });

  const proj = store.projects.get(job.project);
  if (proj) {
    proj.latest_status = status;
    proj.updated_at = nowIso();
    if (status === "succeeded") {
      job.finished_at = job.finished_at ?? nowIso();
      proj.coverage ??= 55 + Math.floor(Math.random() * 40);
      proj.tests ??= 20 + Math.floor(Math.random() * 60);
      proj.findings ??= Math.floor(Math.random() * 12);
    }
  }
  return job;
}

export function tickAll() {
  for (const j of store.jobs.values()) tickJob(j);
}

const LANG_EXT: Record<string, string> = {
  ".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript",
  ".jsx": "JavaScript", ".go": "Go", ".rs": "Rust", ".java": "Java", ".rb": "Ruby",
  ".php": "PHP", ".cs": "C#", ".cpp": "C++", ".c": "C", ".swift": "Swift", ".kt": "Kotlin",
};
export function inferLanguage(hint: string): string {
  const lower = hint.toLowerCase();
  for (const [ext, lang] of Object.entries(LANG_EXT)) {
    const re = new RegExp(`\\${ext}(?:$|[/?#\\s])`);
    if (re.test(lower)) return lang;
  }
  return "Mixed";
}

export function repoNameFromGit(url: string): string {
  const cleaned = url.trim().replace(/\.git$/i, "").replace(/\/+$/g, "");
  const last = cleaned.split("/").pop() || "repo";
  return last.replace(/[^a-zA-Z0-9._-]/g, "-").slice(0, 60) || "repo";
}
