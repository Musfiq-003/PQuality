import { createFileRoute } from "@tanstack/react-router";
import { Timer, Zap } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { StatCard } from "@/components/stat-card";
import { EmptyState, ErrorState, LoadingState } from "@/components/data-state";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { usePerformanceStats, relativeTime } from "@/lib/api-hooks";

export const Route = createFileRoute("/performance")({
  head: () => ({ meta: [{ title: "Performance — Quality Suite" }] }),
  component: PerformancePage,
});

function PerformancePage() {
  const q = usePerformanceStats();
  const data = q.data;

  return (
    <div className="space-y-6">
      <PageHeader title="Performance" description="Latency percentiles from benchmark runs." />

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="p50" value={data?.p50_ms != null ? `${data.p50_ms} ms` : "—"} icon={Timer} />
        <StatCard label="p95" value={data?.p95_ms != null ? `${data.p95_ms} ms` : "—"} icon={Zap} />
        <StatCard label="p99" value={data?.p99_ms != null ? `${data.p99_ms} ms` : "—"} icon={Timer} />
      </div>

      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState error={q.error} retry={() => q.refetch()} />
      ) : !data || data.benchmarks.length === 0 ? (
        <EmptyState
          title="No benchmarks yet"
          description="Run a job with the performance engine to see latency metrics here."
        />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Benchmark runs</CardTitle>
            <CardDescription>Latency percentiles per benchmark, latest first.</CardDescription>
          </CardHeader>
          <CardContent className="divide-y">
            {data.benchmarks.map((b, i) => (
              <div key={`${b.name}-${i}`} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                <div className="min-w-0">
                  <p className="truncate font-mono text-xs">{b.name ?? "benchmark"}</p>
                  <p className="text-xs text-muted-foreground">
                    {b.project} · {relativeTime(b.created_at)} ago
                  </p>
                </div>
                <div className="flex shrink-0 gap-4 text-sm tabular-nums">
                  <span>p50 {b.p50_ms ?? "—"}ms</span>
                  <span className="font-semibold">p95 {b.p95_ms ?? "—"}ms</span>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
