import { createFileRoute } from "@tanstack/react-router";
import { json, security } from "./demo-data";

export const Route = createFileRoute("/api/v1/stats/security")({
  server: { handlers: { GET: async () => json(security) } },
});
