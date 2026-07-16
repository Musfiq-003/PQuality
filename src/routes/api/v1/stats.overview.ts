import { createFileRoute } from "@tanstack/react-router";
import { json, overview } from "./demo-data";

export const Route = createFileRoute("/api/v1/stats/overview")({
  server: { handlers: { GET: async () => json(overview) } },
});
