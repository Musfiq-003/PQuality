import { createFileRoute } from "@tanstack/react-router";

import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";

export const Route = createFileRoute("/settings")({
  head: () => ({ meta: [{ title: "Settings — Quality Suite" }] }),
  component: SettingsPage,
});

function SettingsPage() {
  return (
    <div className="space-y-6">
      <PageHeader title="Settings" description="Workspace, notifications and integrations." />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Workspace</CardTitle>
            <CardDescription>Basic details about your organisation.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="org">Organisation</Label>
              <Input id="org" defaultValue="Acme Engineering" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="slug">Slug</Label>
              <Input id="slug" defaultValue="acme-eng" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="email">Notification email</Label>
              <Input id="email" type="email" defaultValue="ops@acme.dev" />
            </div>
            <div className="pt-2">
              <Button>Save changes</Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Notifications</CardTitle>
            <CardDescription>Choose which events reach your team.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {[
              { id: "test", label: "Test failures", hint: "When any pytest run fails" },
              { id: "sec", label: "High severity security findings", hint: "Bandit, Semgrep, pip-audit" },
              { id: "perf", label: "Performance regressions", hint: "Above the p95 budget" },
              { id: "cov", label: "Coverage drops", hint: "More than 2% week-over-week" },
            ].map((n, i, arr) => (
              <div key={n.id}>
                <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-4">
                  <div className="min-w-0">
                    <Label htmlFor={n.id} className="cursor-pointer">
                      {n.label}
                    </Label>
                    <p className="text-xs text-muted-foreground">{n.hint}</p>
                  </div>
                  <Switch id={n.id} defaultChecked />
                </div>
                {i < arr.length - 1 && <Separator className="mt-4" />}
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
