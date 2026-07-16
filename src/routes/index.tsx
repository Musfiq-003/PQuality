import { createFileRoute } from "@tanstack/react-router";
import {
  Activity,
  CheckCircle2,
  FlaskConical,
  Gauge,
  ShieldAlert,
  Zap,
} from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { StatCard } from "@/components/stat-card";
import { EmptyState, ErrorState, LiveBadge, LoadingState } from "@/components/data-state";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import {
  useJobProgress,
  useJobs,
  useOverview,
  jobStatusVariant,
  relativeTime,
} from "@/lib/api-hooks";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Dashboard — Quality Suite" },
      { name: "description", content: "Live overview of analysis jobs, tests, coverage, and security findings." },
    ],
  }),
  component: Dashboard,
});

function Dashboard() {
  const overview = useOverview();
  const jobs = useJobs(10);
  const { connected } = useJobProgress();

  return (
    <div className="space-y-6">
      <PageHeader
        title="Dashboard"
        description="Overview of quality, security and performance across your projects."
        actions={<LiveBadge connected={connected} />}
      />

      {overview.isLoading ? (
        <LoadingState label="Loading metrics…" />
      ) : overview.isError ? (
        <ErrorState error={overview.error} retry={() => overview.refetch()} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            label="Tests passing"
            value={
              overview.data
                ? `${overview.data.passing} / ${overview.data.total_tests || 0}`
                : "—"
            }
            icon={FlaskConical}
          />
          <StatCard
            label="Coverage"
            value={overview.data?.coverage != null ? `${overview.data.coverage}%` : "—"}
            icon={Gauge}
          />
          <StatCard
            label="Open findings"
            value={String(overview.data?.open_findings ?? 0)}
            icon={ShieldAlert}
            hint={
              overview.data
                ? Object.entries(overview.data.severity)
                    .map(([k, v]) => `${v} ${k}`)
                    .join(", ") || undefined
                : undefined
            }
          />
          <StatCard
            label="Median p95"
            value={overview.data?.p95_ms != null ? `${overview.data.p95_ms} ms` : "—"}
            icon={Zap}
          />
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Recent activity</CardTitle>
          <CardDescription>Latest analysis jobs across all engines.</CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          {jobs.isLoading ? (
            <LoadingState label="Loading jobs…" />
          ) : jobs.isError ? (
            <ErrorState error={jobs.error} retry={() => jobs.refetch()} />
          ) : !jobs.data || jobs.data.items.length === 0 ? (
            <EmptyState
              title="No analysis jobs yet"
              description="Create a job via the CLI or API to see live updates here."
            />
          ) : (
            <div className="divide-y">
              {jobs.data.items.map((j) => (
                <div key={j.id} className="flex items-center gap-3 px-4 py-3">
                  <div className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-muted">
                    {j.status === "succeeded" ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    ) : j.status === "failed" ? (
                      <Activity className="h-4 w-4 text-rose-600" />
                    ) : (
                      <ShieldAlert className="h-4 w-4 text-amber-600" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">
                      {j.project} · {j.engines.join(", ")}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {relativeTime(j.created_at)} ago
                    </p>
                  </div>
                  {j.status === "running" && (
                    <div className="hidden w-40 sm:block">
                      <Progress value={j.progress * 100} />
                    </div>
                  )}
                  <Badge variant={jobStatusVariant(j.status)} className="capitalize">
                    {j.status}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
