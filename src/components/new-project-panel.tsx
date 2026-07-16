import { useCallback, useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2, FileArchive, GitBranch, HardDrive, Loader2, Terminal,
  UploadCloud, XCircle,
} from "lucide-react";

import { api, ApiError, type CreateProjectResult } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";

const GIT_RE = /^(https?:\/\/|git@)[\w.@:/~-]+?(\.git)?$/i;

export function NewProjectPanel() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<"upload" | "git" | "path">("upload");
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [gitUrl, setGitUrl] = useState("");
  const [localPath, setLocalPath] = useState("");
  const [dragOver, setDragOver] = useState(false);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const mutation = useMutation<CreateProjectResult, Error>({
    mutationFn: async () => {
      if (tab === "upload") {
        if (!file) throw new Error("Choose a .zip archive first.");
        return api.uploadProjectFile(file, name || undefined);
      }
      if (tab === "git") {
        if (!GIT_RE.test(gitUrl.trim())) {
          throw new Error("Not a valid Git URL. Use https://github.com/org/repo or git@host:org/repo.git.");
        }
        return api.createProjectFromGit({ git_url: gitUrl.trim(), name: name || undefined });
      }
      if (!localPath.trim()) throw new Error("Enter an absolute path on the analysis server.");
      return api.createProjectFromPath({ local_path: localPath.trim(), name: name || undefined });
    },
    onSuccess: (data) => {
      setActiveJobId(data.job.id);
      setFile(null);
      setName("");
      qc.invalidateQueries({ queryKey: ["projects"] });
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
  });

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const f = e.dataTransfer.files?.[0];
    if (f) {
      setFile(f);
      if (!name) setName(f.name.replace(/\.(zip|tar|tgz|tar\.gz)$/i, ""));
    }
  }, [name]);

  const submitDisabled =
    mutation.isPending ||
    (tab === "upload" && !file) ||
    (tab === "git" && !gitUrl.trim()) ||
    (tab === "path" && !localPath.trim());

  return (
    <Card>
      <CardContent className="p-5">
        <div className="mb-4 flex items-start justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold">New project</h2>
            <p className="text-xs text-muted-foreground">
              Upload a codebase, point at a Git repo, or reference a path on the analysis server.
              A full pipeline (indexing → tests → coverage → security → performance → report) starts immediately.
            </p>
          </div>
        </div>

        <Tabs value={tab} onValueChange={(v) => setTab(v as typeof tab)}>
          <TabsList className="grid w-full grid-cols-3">
            <TabsTrigger value="upload" className="gap-2">
              <FileArchive className="h-3.5 w-3.5" /> Upload
            </TabsTrigger>
            <TabsTrigger value="git" className="gap-2">
              <GitBranch className="h-3.5 w-3.5" /> Git URL
            </TabsTrigger>
            <TabsTrigger value="path" className="gap-2">
              <HardDrive className="h-3.5 w-3.5" /> Local path
            </TabsTrigger>
          </TabsList>

          <TabsContent value="upload" className="mt-4">
            <div
              onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
              onDragLeave={() => setDragOver(false)}
              onDrop={onDrop}
              onClick={() => inputRef.current?.click()}
              className={cn(
                "flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed px-6 py-10 text-center transition",
                dragOver ? "border-primary/60 bg-accent/40" : "border-muted-foreground/25 hover:border-primary/40",
              )}
            >
              <UploadCloud className="h-6 w-6 text-muted-foreground" />
              {file ? (
                <>
                  <p className="text-sm font-medium">{file.name}</p>
                  <p className="text-xs text-muted-foreground">
                    {(file.size / 1_048_576).toFixed(2)} MB · click or drop to replace
                  </p>
                </>
              ) : (
                <>
                  <p className="text-sm font-medium">Drop a .zip archive here</p>
                  <p className="text-xs text-muted-foreground">
                    Preview limit 25 MB · self-hosted backend accepts larger archives
                  </p>
                </>
              )}
              <input
                ref={inputRef}
                type="file"
                accept=".zip,.tar,.tgz,.tar.gz,application/zip,application/x-tar,application/gzip"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0] ?? null;
                  setFile(f);
                  if (f && !name) setName(f.name.replace(/\.(zip|tar|tgz|tar\.gz)$/i, ""));
                }}
              />
            </div>
          </TabsContent>

          <TabsContent value="git" className="mt-4 space-y-1.5">
            <Label className="text-xs">Repository URL</Label>
            <Input
              value={gitUrl}
              onChange={(e) => setGitUrl(e.target.value)}
              placeholder="https://github.com/acme/api.git"
              maxLength={400}
            />
            <p className="text-[11px] text-muted-foreground">
              Server will <code>git clone --depth=1</code> into the workspace, then index &amp; analyze.
              Requires backend network access; private repos need a token secret on the backend.
            </p>
          </TabsContent>

          <TabsContent value="path" className="mt-4 space-y-1.5">
            <Label className="text-xs">Absolute path on analysis server</Label>
            <Input
              value={localPath}
              onChange={(e) => setLocalPath(e.target.value)}
              placeholder="/workspace/repos/my-service"
              maxLength={400}
            />
            <p className="text-[11px] text-muted-foreground">
              Only works when the backend can read the path (self-hosted or mounted volume).
              The server will validate the path exists before starting analysis.
            </p>
          </TabsContent>
        </Tabs>

        <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_auto]">
          <div>
            <Label className="text-xs">Project name (optional)</Label>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value.replace(/[^a-zA-Z0-9._-]/g, "-").slice(0, 80))}
              placeholder="Auto-derived from source"
              className="mt-1.5"
            />
          </div>
          <div className="flex items-end">
            <Button
              disabled={submitDisabled}
              onClick={() => mutation.mutate()}
              className="w-full sm:w-auto"
            >
              {mutation.isPending ? (
                <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Uploading…</>
              ) : (
                <>Create &amp; analyze</>
              )}
            </Button>
          </div>
        </div>

        {mutation.isError && (
          <div className="mt-3 flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
            <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{(mutation.error as ApiError | Error).message}</span>
          </div>
        )}

        {activeJobId && <JobProgress jobId={activeJobId} onDone={() => qc.invalidateQueries({ queryKey: ["projects"] })} />}
      </CardContent>
    </Card>
  );
}

function JobProgress({ jobId, onDone }: { jobId: string; onDone: () => void }) {
  const q = useQuery({
    queryKey: ["job", jobId],
    queryFn: () => api.getJob(jobId),
    refetchInterval: (query) => {
      const s = query.state.data?.status;
      return s === "succeeded" || s === "failed" ? false : 1000;
    },
  });
  const notified = useRef(false);
  const status = q.data?.status;
  useEffect(() => {
    if ((status === "succeeded" || status === "failed") && !notified.current) {
      notified.current = true;
      onDone();
    }
  }, [status, onDone]);

  if (!q.data) return null;
  const j = q.data as unknown as {
    status: string; progress: number; project: string; phase?: string; error: string | null;
    log?: { at: string; msg: string }[];
  };
  const done = j.status === "succeeded";
  const failed = j.status === "failed";

  return (
    <div className="mt-4 rounded-lg border bg-muted/40 p-3">
      <div className="mb-2 flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm font-medium">
          {done ? <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            : failed ? <XCircle className="h-4 w-4 text-destructive" />
            : <Loader2 className="h-4 w-4 animate-spin text-primary" />}
          {j.project}
          <span className="ml-1 rounded bg-background px-1.5 py-0.5 text-[10px] font-normal uppercase tracking-wide text-muted-foreground">
            {j.status}
          </span>
        </div>
        <span className="text-xs text-muted-foreground">{j.progress}%</span>
      </div>
      <Progress value={j.progress} className={cn(failed && "[&>*]:bg-destructive")} />
      <p className="mt-2 text-xs text-muted-foreground">{j.phase || "Working…"}</p>
      {j.error && <p className="mt-1 text-xs text-destructive">{j.error}</p>}
      {j.log && j.log.length > 0 && (
        <details className="mt-2">
          <summary className="cursor-pointer text-[11px] text-muted-foreground hover:text-foreground">
            <Terminal className="mr-1 inline h-3 w-3" /> Log ({j.log.length})
          </summary>
          <ol className="mt-1.5 space-y-0.5 pl-4 text-[11px] text-muted-foreground">
            {j.log.map((l, i) => (
              <li key={i} className="font-mono">
                {new Date(l.at).toLocaleTimeString()} — {l.msg}
              </li>
            ))}
          </ol>
        </details>
      )}
    </div>
  );
}
