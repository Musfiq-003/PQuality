import { createFileRoute } from "@tanstack/react-router";
import { json, performance } from "./demo-data";

export const Route = createFileRoute("/api/v1/stats/performance")({
  server: { handlers: { GET: async () => json(performance) } },
});
