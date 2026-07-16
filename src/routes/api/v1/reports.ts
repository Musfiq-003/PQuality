import { createFileRoute } from "@tanstack/react-router";
import { json, reports } from "./demo-data";

export const Route = createFileRoute("/api/v1/reports")({
  server: { handlers: { GET: async () => json(reports) } },
});
