import { createFileRoute } from "@tanstack/react-router";
import { GitBranch } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { EmptyState, ErrorState, LoadingState } from "@/components/data-state";
import { NewProjectPanel } from "@/components/new-project-panel";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useProjects, relativeTime, jobStatusVariant } from "@/lib/api-hooks";

export const Route = createFileRoute("/projects")({
  head: () => ({ meta: [{ title: "Projects — Quality Suite" }] }),
  component: ProjectsPage,
});

function ProjectsPage() {
  const q = useProjects();

  return (
    <div className="space-y-6">
      <PageHeader
        title="Projects"
        description="All repositories analyzed by the quality platform."
      />

      <NewProjectPanel />



      {q.isLoading ? (
        <LoadingState />
      ) : q.isError ? (
        <ErrorState error={q.error} retry={() => q.refetch()} />
      ) : !q.data || q.data.length === 0 ? (
        <EmptyState
          title="No projects analyzed yet"
          description="Run an analysis job to see projects appear here."
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {q.data.map((p) => (
            <Card key={p.name}>
              <CardContent className="p-5">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="truncate font-semibold">{p.name}</p>
                    <p className="mt-0.5 flex items-center gap-1 text-xs text-muted-foreground">
                      <GitBranch className="h-3 w-3" />
                      {p.job_count} job{p.job_count === 1 ? "" : "s"} ·{" "}
                      {relativeTime(p.updated_at)} ago
                    </p>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <Badge variant="outline">{p.language}</Badge>
                    {p.latest_status && (
                      <Badge variant={jobStatusVariant(p.latest_status)} className="capitalize">
                        {p.latest_status}
                      </Badge>
                    )}
                  </div>
                </div>
                {p.coverage != null && (
                  <div className="mt-4 space-y-2">
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-muted-foreground">Coverage</span>
                      <span className="font-medium">{p.coverage}%</span>
                    </div>
                    <Progress value={p.coverage} />
                  </div>
                )}
                <div className="mt-4 grid grid-cols-2 gap-2 text-xs">
                  <div className="rounded-md bg-muted px-2 py-1.5">
                    <p className="text-muted-foreground">Tests</p>
                    <p className="text-sm font-semibold">{p.tests ?? "—"}</p>
                  </div>
                  <div className="rounded-md bg-muted px-2 py-1.5">
                    <p className="text-muted-foreground">Findings</p>
                    <p className="text-sm font-semibold">{p.findings ?? "—"}</p>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
