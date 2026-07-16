import { createFileRoute } from "@tanstack/react-router";
import { json } from "./demo-data";
import {
  inferLanguage,
  newId,
  nowIso,
  repoNameFromGit,
  store,
  tickAll,
  type ProjectSource,
  type StoredJob,
  type StoredProject,
} from "./_store";

const NAME_RE = /^[a-zA-Z0-9._-]{1,80}$/;
const GIT_RE = /^(https?:\/\/|git@)[\w.@:\/~-]+?(\.git)?$/i;

export const Route = createFileRoute("/api/v1/projects")({
  server: {
    handlers: {
      GET: async () => {
        tickAll();
        const items = Array.from(store.projects.values()).sort((a, b) =>
          b.updated_at.localeCompare(a.updated_at),
        );
        return json(items);
      },
      POST: async ({ request }) => {
        const ct = request.headers.get("content-type") || "";
        let name = "";
        let source: ProjectSource = "zip";
        let source_ref = "";
        let size = 0;
        let files = 0;
        let language = "Mixed";

        try {
          if (ct.includes("multipart/form-data")) {
            const fd = await request.formData();
            const file = fd.get("file") as File | null;
            if (!file || typeof file === "string") {
              return json({ detail: "A file upload is required." }, 400);
            }
            const MAX = 25 * 1024 * 1024; // 25 MB preview limit
            if (file.size > MAX) {
              return json({ detail: `File is ${(file.size / 1_048_576).toFixed(1)} MB — preview upload limit is 25 MB.` }, 413);
            }
            const rawName = String(fd.get("name") || "").trim()
              || file.name.replace(/\.(zip|tar|tgz|tar\.gz)$/i, "");
            name = rawName;
            size = file.size;
            source = "zip";
            source_ref = file.name;
            files = Math.max(1, Math.round(size / 4096));
            language = inferLanguage(file.name);
          } else {
            const body = (await request.json().catch(() => ({}))) as {
              git_url?: string; local_path?: string; name?: string;
            };
            if (body.git_url) {
              if (!GIT_RE.test(body.git_url.trim())) {
                return json({ detail: "Not a valid Git URL. Use https://github.com/org/repo or git@host:org/repo.git." }, 400);
              }
              source = "git";
              source_ref = body.git_url.trim();
              name = (body.name || repoNameFromGit(source_ref)).trim();
              language = inferLanguage(source_ref);
              files = 0;
              size = 0;
            } else if (body.local_path) {
              const p = body.local_path.trim();
              if (p.length < 2 || p.length > 400) {
                return json({ detail: "Local path length must be between 2 and 400 characters." }, 400);
              }
              source = "path";
              source_ref = p;
              name = (body.name || p.split("/").filter(Boolean).pop() || "project").trim();
              language = inferLanguage(p);
              files = 0;
              size = 0;
            } else {
              return json({ detail: "Provide a file upload, git_url, or local_path." }, 400);
            }
          }
        } catch (e) {
          return json({ detail: `Failed to read upload: ${(e as Error).message}` }, 400);
        }

        name = name.replace(/[^a-zA-Z0-9._-]/g, "-").slice(0, 80);
        if (!NAME_RE.test(name)) {
          return json({ detail: "Project name must be 1–80 chars of letters, digits, . _ or -." }, 400);
        }
        if (store.projects.has(name)) name = `${name}-${Date.now().toString(36).slice(-4)}`;

        const jobId = newId();
        const project: StoredProject = {
          name,
          source,
          source_ref,
          size_bytes: size,
          files,
          language,
          created_at: nowIso(),
          updated_at: nowIso(),
          latest_job_id: jobId,
          latest_status: "queued",
          coverage: null,
          tests: null,
          findings: null,
          job_count: 1,
        };
        store.projects.set(name, project);

        const job: StoredJob = {
          id: jobId,
          project: name,
          target_path: source === "path" ? source_ref : `/workspace/${name}`,
          engines: ["scanner", "testing", "coverage", "security", "performance", "report"],
          status: "queued",
          progress: 0,
          phase: "Queued",
          error: null,
          started_at: nowIso(),
          finished_at: null,
          created_at: nowIso(),
          updated_at: nowIso(),
          log: [
            { at: nowIso(), msg: `Project “${name}” received via ${source}` },
            { at: nowIso(), msg: `Indexing → embeddings → analysis pipeline queued` },
          ],
        };
        store.jobs.set(jobId, job);

        return json({ project, job }, 201);
      },
    },
  },
});
