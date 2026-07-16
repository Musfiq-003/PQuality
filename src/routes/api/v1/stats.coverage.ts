import { createFileRoute } from "@tanstack/react-router";
import { coverage, json } from "./demo-data";

export const Route = createFileRoute("/api/v1/stats/coverage")({
  server: { handlers: { GET: async () => json(coverage) } },
});
