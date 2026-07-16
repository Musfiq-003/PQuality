import { createFileRoute } from "@tanstack/react-router";
import { json } from "./demo-data";
import { store, tickJob } from "./_store";

export const Route = createFileRoute("/api/v1/jobs/$id")({
  server: {
    handlers: {
      GET: async ({ params }) => {
        const j = store.jobs.get(params.id);
        if (!j) return json({ detail: "Job not found" }, 404);
        tickJob(j);
        return json({ ...j, executions: [], results: [] });
      },
    },
  },
});
