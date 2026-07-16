import { createFileRoute } from "@tanstack/react-router";
import { json } from "./demo-data";
import { store, tickAll } from "./_store";

export const Route = createFileRoute("/api/v1/jobs")({
  server: {
    handlers: {
      GET: async () => {
        tickAll();
        const items = Array.from(store.jobs.values()).sort((a, b) =>
          b.created_at.localeCompare(a.created_at),
        );
        return json({ items, total: items.length });
      },
    },
  },
});
