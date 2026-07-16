import { createFileRoute } from "@tanstack/react-router";
import { FileText } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { EmptyState, ErrorState, LoadingState } from "@/components/data-state";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { useReports, relativeTime, jobStatusVariant } from "@/lib/api-hooks";

export const Route = createFileRoute("/reports")({
  head: () => ({ meta: [{ title: "Reports — Quality Suite" }] }),
  component: ReportsPage,
});

function ReportsPage() {
  const q = useReports();

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reports"
        description="Generated artifacts from every completed analysis job."
      />

      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState error={q.error} retry={() => q.refetch()} />
      ) : !q.data || q.data.length === 0 ? (
        <EmptyState
          title="No reports generated yet"
          description="Reports appear here after a job with the report engine completes."
        />
      ) : (
        <Card>
          <CardContent className="divide-y p-0">
            {q.data.map((r) => (
              <div key={r.job_id} className="flex items-center gap-3 p-4">
                <div className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-muted">
                  <FileText className="h-4 w-4" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">
                    {r.project} · {r.report_id ?? r.job_id.slice(0, 8)}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {relativeTime(r.created_at)} ago · {r.artifacts.length} artifact
                    {r.artifacts.length === 1 ? "" : "s"}
                  </p>
                </div>
                <Badge variant={jobStatusVariant(r.status)} className="capitalize">
                  {r.status}
                </Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
