import { createFileRoute } from "@tanstack/react-router";
import { AlertTriangle, Bug, KeyRound, ShieldCheck } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { StatCard } from "@/components/stat-card";
import { EmptyState, ErrorState, LoadingState } from "@/components/data-state";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useSecurityStats } from "@/lib/api-hooks";

export const Route = createFileRoute("/security")({
  head: () => ({ meta: [{ title: "Security — Quality Suite" }] }),
  component: SecurityPage,
});

const sevBadge: Record<string, "destructive" | "outline" | "secondary"> = {
  critical: "destructive",
  high: "destructive",
  medium: "outline",
  low: "secondary",
  info: "secondary",
};

function SecurityPage() {
  const q = useSecurityStats();
  const data = q.data;
  const sev = data?.severity ?? {};

  return (
    <div className="space-y-6">
      <PageHeader
        title="Security"
        description="Findings aggregated from all recent security scans."
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="High" value={String((sev.high ?? 0) + (sev.critical ?? 0))} icon={AlertTriangle} />
        <StatCard label="Medium" value={String(sev.medium ?? 0)} icon={ShieldCheck} />
        <StatCard label="Low" value={String(sev.low ?? 0)} icon={Bug} />
        <StatCard label="Total" value={String(data?.total ?? 0)} icon={KeyRound} />
      </div>

      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState error={q.error} retry={() => q.refetch()} />
      ) : !data || data.findings.length === 0 ? (
        <EmptyState
          title="No security findings"
          description="Trigger a security engine job to populate this view."
        />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Findings</CardTitle>
            <CardDescription>Prioritised by severity across all recent scans.</CardDescription>
          </CardHeader>
          <CardContent className="divide-y">
            {data.findings.map((f, i) => (
              <div
                key={`${f.rule}-${f.file}-${i}`}
                className="grid grid-cols-[minmax(0,1fr)_auto] items-start gap-3 py-4 first:pt-0 last:pb-0 sm:grid-cols-[auto_minmax(0,1fr)]"
              >
                <Badge
                  variant={sevBadge[f.severity] ?? "outline"}
                  className="capitalize sm:w-16 sm:justify-center"
                >
                  {f.severity}
                </Badge>
                <div className="col-span-2 min-w-0 sm:col-span-1">
                  <p className="truncate text-sm font-medium">
                    {f.title ?? f.rule ?? "Finding"}
                  </p>
                  <p className="mt-0.5 truncate font-mono text-xs text-muted-foreground">
                    {f.project} · {f.file}
                    {f.line ? `:${f.line}` : ""}
                    {f.scanner ? ` · ${f.scanner}` : ""}
                    {f.rule ? ` · ${f.rule}` : ""}
                  </p>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
