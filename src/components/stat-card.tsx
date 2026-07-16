import type { LucideIcon } from "lucide-react";
import { ArrowDownRight, ArrowUpRight } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

export interface StatCardProps {
  label: string;
  value: string;
  icon: LucideIcon;
  delta?: string;
  trend?: "up" | "down" | "flat";
  hint?: string;
}

export function StatCard({ label, value, icon: Icon, delta, trend = "flat", hint }: StatCardProps) {
  const trendClass =
    trend === "up"
      ? "text-emerald-600 dark:text-emerald-400"
      : trend === "down"
        ? "text-rose-600 dark:text-rose-400"
        : "text-muted-foreground";
  const TrendIcon = trend === "down" ? ArrowDownRight : ArrowUpRight;

  return (
    <Card>
      <CardContent className="p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="truncate text-xs font-medium uppercase tracking-wide text-muted-foreground">
              {label}
            </p>
            <p className="mt-2 text-2xl font-semibold tracking-tight">{value}</p>
            {hint && <p className="mt-1 text-xs text-muted-foreground">{hint}</p>}
          </div>
          <div className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-muted text-foreground">
            <Icon className="h-4 w-4" />
          </div>
        </div>
        {delta && (
          <div className={cn("mt-3 flex items-center gap-1 text-xs font-medium", trendClass)}>
            {trend !== "flat" && <TrendIcon className="h-3.5 w-3.5" />}
            <span>{delta}</span>
            <span className="text-muted-foreground">vs. last week</span>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
