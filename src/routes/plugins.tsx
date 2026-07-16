import { createFileRoute } from "@tanstack/react-router";
import { Puzzle } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";

export const Route = createFileRoute("/plugins")({
  head: () => ({ meta: [{ title: "Plugins — Quality Suite" }] }),
  component: PluginsPage,
});

const plugins = [
  { name: "python", version: "1.4.2", description: "AST parser, coverage, linting and formatting for Python.", enabled: true, category: "language" },
  { name: "bandit", version: "1.7.9", description: "Static security scanner for Python source code.", enabled: true, category: "security" },
  { name: "semgrep", version: "1.86.0", description: "Pattern-based static analysis across languages.", enabled: true, category: "security" },
  { name: "pip-audit", version: "2.7.3", description: "Scans dependencies against the OSV database.", enabled: true, category: "supply chain" },
  { name: "mutmut", version: "3.2.0", description: "Mutation testing for Python.", enabled: false, category: "testing" },
  { name: "ruff", version: "0.7.4", description: "Fast Python linter and formatter.", enabled: true, category: "quality" },
];

function PluginsPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Plugins"
        description="Enable, configure and update the analysis engines."
        actions={<Button variant="outline">Browse marketplace</Button>}
      />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {plugins.map((p) => (
          <Card key={p.name}>
            <CardContent className="p-5">
              <div className="flex items-start justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  <div className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-muted">
                    <Puzzle className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <p className="truncate font-semibold">{p.name}</p>
                    <p className="text-xs text-muted-foreground">v{p.version}</p>
                  </div>
                </div>
                <Switch defaultChecked={p.enabled} />
              </div>
              <p className="mt-3 line-clamp-2 text-sm text-muted-foreground">
                {p.description}
              </p>
              <div className="mt-4">
                <Badge variant="outline" className="capitalize">
                  {p.category}
                </Badge>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
