import { createFileRoute } from "@tanstack/react-router";
import { json, tests } from "./demo-data";

export const Route = createFileRoute("/api/v1/stats/tests")({
  server: { handlers: { GET: async () => json(tests) } },
});
