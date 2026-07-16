import { AlertCircle, Inbox, Loader2 } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <Card>
      <CardContent className="flex items-center justify-center gap-2 py-10 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin" />
        {label}
      </CardContent>
    </Card>
  );
}

export function ErrorState({ error, retry }: { error: unknown; retry?: () => void }) {
  const msg = error instanceof Error ? error.message : String(error);
  return (
    <Card>
      <CardContent className="flex flex-col items-center gap-2 py-10 text-center">
        <AlertCircle className="h-6 w-6 text-destructive" />
        <p className="text-sm font-medium">Failed to load data</p>
        <p className="max-w-md text-xs text-muted-foreground">{msg}</p>
        {retry && (
          <button
            onClick={retry}
            className="mt-2 rounded-md border px-3 py-1.5 text-xs hover:bg-muted"
          >
            Retry
          </button>
        )}
      </CardContent>
    </Card>
  );
}

export function EmptyState({ title, description }: { title: string; description?: string }) {
  return (
    <Card>
      <CardContent className="flex flex-col items-center gap-2 py-10 text-center">
        <Inbox className="h-6 w-6 text-muted-foreground" />
        <p className="text-sm font-medium">{title}</p>
        {description && <p className="max-w-md text-xs text-muted-foreground">{description}</p>}
      </CardContent>
    </Card>
  );
}

export function LiveBadge({ connected }: { connected: boolean }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs">
      <span
        className={`inline-block h-1.5 w-1.5 rounded-full ${
          connected ? "bg-emerald-500 animate-pulse" : "bg-muted-foreground/40"
        }`}
      />
      {connected ? "Live" : "Reconnecting"}
    </span>
  );
}
