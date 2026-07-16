import { createFileRoute } from "@tanstack/react-router";
import { Gauge, GitBranch, TestTube2 } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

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
import { Progress } from "@/components/ui/progress";
import { useCoverageStats } from "@/lib/api-hooks";

export const Route = createFileRoute("/coverage")({
  head: () => ({ meta: [{ title: "Coverage — Quality Suite" }] }),
  component: CoveragePage,
});

function CoveragePage() {
  const q = useCoverageStats();
  const data = q.data;

  return (
    <div className="space-y-6">
      <PageHeader title="Coverage" description="Line and branch coverage across every package." />

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          label="Line coverage"
          value={data?.line_coverage != null ? `${data.line_coverage}%` : "—"}
          icon={Gauge}
        />
        <StatCard
          label="Branch coverage"
          value={data?.branch_coverage != null ? `${data.branch_coverage}%` : "—"}
          icon={GitBranch}
        />
        <StatCard
          label="Uncovered lines"
          value={String(data?.uncovered_lines ?? 0)}
          icon={TestTube2}
        />
      </div>

      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState error={q.error} retry={() => q.refetch()} />
      ) : !data || (!data.packages.length && !data.files.length) ? (
        <EmptyState
          title="No coverage data"
          description="Run a job with the coverage engine to populate this view."
        />
      ) : (
        <>
          {data.packages.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Coverage by package</CardTitle>
                <CardDescription>Lines vs. branches.</CardDescription>
              </CardHeader>
              <CardContent className="h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.packages} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
                    <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="name" stroke="var(--muted-foreground)" fontSize={12} tickLine={false} axisLine={false} />
                    <YAxis stroke="var(--muted-foreground)" fontSize={12} tickLine={false} axisLine={false} width={30} />
                    <Tooltip
                      contentStyle={{
                        background: "var(--popover)",
                        border: "1px solid var(--border)",
                        borderRadius: 8,
                      }}
                    />
                    <Bar dataKey="lines" fill="var(--chart-1)" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="branches" fill="var(--chart-2)" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          )}

          {data.files.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Files needing attention</CardTitle>
                <CardDescription>Lowest coverage in the latest run.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {data.files.map((f) => (
                  <div key={f.file} className="space-y-1.5">
                    <div className="flex items-center justify-between text-sm">
                      <span className="truncate font-mono text-xs">{f.file}</span>
                      <span className="font-medium">{f.coverage}%</span>
                    </div>
                    <Progress value={f.coverage} />
                  </div>
                ))}
              </CardContent>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
