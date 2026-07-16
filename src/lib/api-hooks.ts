/**
 * React-Query hooks + WebSocket hook wrapping the FastAPI backend.
 */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { api, jobsWebSocketUrl, type JobRead } from "@/lib/api";

const REFETCH_MS = 15_000;

export const useProjects = () =>
  useQuery({ queryKey: ["projects"], queryFn: api.listProjects, refetchInterval: REFETCH_MS });

export const useOverview = () =>
  useQuery({ queryKey: ["overview"], queryFn: api.overview, refetchInterval: REFETCH_MS });

export const useTestsStats = () =>
  useQuery({ queryKey: ["tests"], queryFn: api.tests, refetchInterval: REFETCH_MS });

export const useCoverageStats = () =>
  useQuery({ queryKey: ["coverage"], queryFn: api.coverage, refetchInterval: REFETCH_MS });

export const useSecurityStats = () =>
  useQuery({ queryKey: ["security"], queryFn: api.security, refetchInterval: REFETCH_MS });

export const usePerformanceStats = () =>
  useQuery({ queryKey: ["performance"], queryFn: api.performance, refetchInterval: REFETCH_MS });

export const useReports = () =>
  useQuery({ queryKey: ["reports"], queryFn: api.reports, refetchInterval: REFETCH_MS });

export const useJobs = (limit = 20) =>
  useQuery({ queryKey: ["jobs", limit], queryFn: () => api.listJobs(limit), refetchInterval: 5_000 });

export const useJob = (id: string | undefined) =>
  useQuery({
    queryKey: ["job", id],
    queryFn: () => api.getJob(id as string),
    enabled: !!id,
    refetchInterval: 3_000,
  });

/**
 * Subscribe to live job progress via WebSocket.
 * Falls back to react-query polling on connection failure.
 * Returns a map of job_id → latest progress payload.
 */
export interface JobProgress {
  job_id: string;
  project: string;
  status: string;
  progress: number;
  error: string | null;
  updated_at: string | null;
}

export function useJobProgress(jobId?: string) {
  const [progress, setProgress] = useState<Record<string, JobProgress>>({});
  const [connected, setConnected] = useState(false);
  const qc = useQueryClient();
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    // Only try WS when explicitly enabled (real FastAPI backend). Otherwise
    // React Query polling in the sibling hooks keeps the UI fresh.
    const wsEnabled =
      typeof import.meta !== "undefined" &&
      import.meta.env?.VITE_ENABLE_WS === "true";
    if (!wsEnabled) return;
    let stopped = false;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;

    const connect = () => {
      if (stopped) return;
      let ws: WebSocket;
      try {
        ws = new WebSocket(jobsWebSocketUrl(jobId));
      } catch {
        retryTimer = setTimeout(connect, 5_000);
        return;
      }
      wsRef.current = ws;

      ws.onopen = () => setConnected(true);
      ws.onclose = () => {
        setConnected(false);
        if (!stopped) retryTimer = setTimeout(connect, 5_000);
      };
      ws.onerror = () => {
        try { ws.close(); } catch {}
      };
      ws.onmessage = (ev) => {
        try {
          const data = JSON.parse(ev.data) as JobProgress;
          setProgress((prev) => ({ ...prev, [data.job_id]: data }));
          qc.invalidateQueries({ queryKey: ["jobs"] });
          qc.invalidateQueries({ queryKey: ["job", data.job_id] });
          if (data.status === "succeeded" || data.status === "failed") {
            qc.invalidateQueries({ queryKey: ["overview"] });
          }
        } catch {}
      };
    };

    connect();
    return () => {
      stopped = true;
      if (retryTimer) clearTimeout(retryTimer);
      try { wsRef.current?.close(); } catch {}
    };
  }, [jobId, qc]);

  return { progress, connected };
}

// helpers
export function relativeTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso).getTime();
  const diff = Math.max(0, Date.now() - d) / 1000;
  if (diff < 60) return `${Math.floor(diff)}s`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h`;
  return `${Math.floor(diff / 86400)}d`;
}

export function jobStatusVariant(status: string): "default" | "secondary" | "destructive" | "outline" {
  switch (status) {
    case "succeeded":
    case "passed": return "secondary";
    case "failed": return "destructive";
    case "running":
    case "queued": return "default";
    default: return "outline";
  }
}
