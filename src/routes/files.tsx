import { createFileRoute } from "@tanstack/react-router";
import { File, Folder, Search } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Card, CardContent } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

export const Route = createFileRoute("/files")({
  head: () => ({ meta: [{ title: "Files — Quality Suite" }] }),
  component: FilesPage,
});

const files = [
  { path: "agents/testing/agent.py", type: "python", loc: 214, mi: 82, findings: 0 },
  { path: "agents/security/scanners.py", type: "python", loc: 342, mi: 71, findings: 3 },
  { path: "engines/mutation/mutator.py", type: "python", loc: 268, mi: 74, findings: 1 },
  { path: "engines/rag/pipeline.py", type: "python", loc: 189, mi: 78, findings: 0 },
  { path: "engines/scanner/walker.py", type: "python", loc: 156, mi: 85, findings: 0 },
  { path: "plugins/python/coverage.py", type: "python", loc: 132, mi: 88, findings: 0 },
  { path: "workers/worker.py", type: "python", loc: 98, mi: 91, findings: 0 },
  { path: "frontend/src/App.tsx", type: "typescript", loc: 41, mi: 94, findings: 0 },
];

function FilesPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Files"
        description="Every source file the scanner has indexed."
      />
      <Card>
        <CardContent className="p-4">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input placeholder="Filter by path…" className="h-9 pl-8" />
          </div>
        </CardContent>
      </Card>
      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Path</TableHead>
                <TableHead className="hidden sm:table-cell">Type</TableHead>
                <TableHead className="text-right">LOC</TableHead>
                <TableHead className="hidden text-right md:table-cell">MI</TableHead>
                <TableHead className="text-right">Findings</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {files.map((f) => (
                <TableRow key={f.path}>
                  <TableCell className="font-mono text-xs">
                    <span className="flex items-center gap-2">
                      {f.path.includes("/") ? (
                        <Folder className="h-3.5 w-3.5 text-muted-foreground" />
                      ) : (
                        <File className="h-3.5 w-3.5 text-muted-foreground" />
                      )}
                      <span className="truncate">{f.path}</span>
                    </span>
                  </TableCell>
                  <TableCell className="hidden sm:table-cell">
                    <Badge variant="outline" className="capitalize">
                      {f.type}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{f.loc}</TableCell>
                  <TableCell className="hidden text-right tabular-nums md:table-cell">
                    {f.mi}
                  </TableCell>
                  <TableCell className="text-right">
                    {f.findings > 0 ? (
                      <Badge variant="destructive">{f.findings}</Badge>
                    ) : (
                      <Badge variant="secondary">0</Badge>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
