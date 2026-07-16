import { createFileRoute } from "@tanstack/react-router";
import { CheckCircle2, TimerReset, XCircle } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { StatCard } from "@/components/stat-card";
import { EmptyState, ErrorState, LiveBadge, LoadingState } from "@/components/data-state";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  useJobProgress,
  useTestsStats,
  jobStatusVariant,
  relativeTime,
} from "@/lib/api-hooks";

export const Route = createFileRoute("/tests")({
  head: () => ({ meta: [{ title: "Tests — Quality Suite" }] }),
  component: TestsPage,
});

function TestsPage() {
  const q = useTestsStats();
  const { connected } = useJobProgress();
  const data = q.data;
  const avgMs =
    data && data.runs.length
      ? Math.round(
          data.runs.reduce((s, r) => s + (r.duration_ms ?? 0), 0) / data.runs.length,
        )
      : null;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Tests"
        description="Test runs, failures, and durations from the testing engine."
        actions={<LiveBadge connected={connected} />}
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Total tests" value={String(data?.total ?? 0)} icon={CheckCircle2} />
        <StatCard label="Passing" value={String(data?.passing ?? 0)} icon={CheckCircle2} />
        <StatCard label="Failing" value={String(data?.failing ?? 0)} icon={XCircle} />
        <StatCard label="Avg duration" value={avgMs != null ? `${avgMs}ms` : "—"} icon={TimerReset} />
      </div>

      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState error={q.error} retry={() => q.refetch()} />
      ) : !data || data.runs.length === 0 ? (
        <EmptyState
          title="No test runs yet"
          description="Trigger a job with the testing or testing_agent engine to populate this view."
        />
      ) : (
        <Card>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Job</TableHead>
                  <TableHead>Project</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="hidden text-right sm:table-cell">Passed</TableHead>
                  <TableHead className="text-right">Failed</TableHead>
                  <TableHead className="hidden text-right md:table-cell">Duration</TableHead>
                  <TableHead className="text-right">Ago</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.runs.map((r) => (
                  <TableRow key={r.job_id}>
                    <TableCell className="font-mono text-xs">{r.job_id.slice(0, 8)}</TableCell>
                    <TableCell>{r.project}</TableCell>
                    <TableCell>
                      <Badge variant={jobStatusVariant(r.status)} className="capitalize">
                        {r.status}
                      </Badge>
                    </TableCell>
                    <TableCell className="hidden text-right tabular-nums sm:table-cell">
                      {r.passed}
                    </TableCell>
                    <TableCell className="text-right tabular-nums">{r.failed}</TableCell>
                    <TableCell className="hidden text-right md:table-cell">
                      {r.duration_ms != null ? `${Math.round(r.duration_ms)}ms` : "—"}
                    </TableCell>
                    <TableCell className="text-right text-muted-foreground">
                      {relativeTime(r.created_at)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
