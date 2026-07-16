import { createFileRoute } from "@tanstack/react-router";
import { AlertOctagon, Package, PackageCheck, RefreshCw } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { StatCard } from "@/components/stat-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

export const Route = createFileRoute("/dependencies")({
  head: () => ({ meta: [{ title: "Dependencies — Quality Suite" }] }),
  component: DependenciesPage,
});

const deps = [
  { name: "fastapi", current: "0.115.0", latest: "0.115.4", status: "outdated", cves: 0 },
  { name: "sqlalchemy", current: "2.0.30", latest: "2.0.36", status: "outdated", cves: 0 },
  { name: "aiohttp", current: "3.9.0", latest: "3.10.10", status: "vulnerable", cves: 2 },
  { name: "pydantic", current: "2.9.2", latest: "2.9.2", status: "ok", cves: 0 },
  { name: "httpx", current: "0.27.0", latest: "0.28.1", status: "outdated", cves: 0 },
  { name: "requests", current: "2.31.0", latest: "2.32.3", status: "vulnerable", cves: 1 },
  { name: "pytest", current: "8.3.3", latest: "8.3.3", status: "ok", cves: 0 },
];

const statusBadge: Record<string, "secondary" | "outline" | "destructive"> = {
  ok: "secondary",
  outdated: "outline",
  vulnerable: "destructive",
};

function DependenciesPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Dependencies"
        description="Package versions, updates and known vulnerabilities."
        actions={
          <Button variant="outline">
            <RefreshCw className="h-4 w-4" /> Refresh
          </Button>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Total packages" value="142" icon={Package} />
        <StatCard label="Up to date" value="118" icon={PackageCheck} />
        <StatCard label="Outdated" value="21" icon={RefreshCw} delta="+3" trend="up" />
        <StatCard label="Vulnerable" value="3" icon={AlertOctagon} delta="-1" trend="down" />
      </div>

      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Package</TableHead>
                <TableHead>Current</TableHead>
                <TableHead className="hidden sm:table-cell">Latest</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">CVEs</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {deps.map((d) => (
                <TableRow key={d.name}>
                  <TableCell className="font-medium">{d.name}</TableCell>
                  <TableCell className="font-mono text-xs">{d.current}</TableCell>
                  <TableCell className="hidden font-mono text-xs sm:table-cell">
                    {d.latest}
                  </TableCell>
                  <TableCell>
                    <Badge variant={statusBadge[d.status]} className="capitalize">
                      {d.status}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{d.cves}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
