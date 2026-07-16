import { createOpenAICompatible } from "@ai-sdk/openai-compatible";

/**
 * Creates a Lovable AI Gateway provider bound to the current request.
 * Server-only. Never import from browser code.
 */
export function createLovableAiGatewayProvider(lovableApiKey: string) {
  return createOpenAICompatible({
    name: "lovable",
    baseURL: "https://ai.gateway.lovable.dev/v1",
    headers: {
      "Lovable-API-Key": lovableApiKey,
      "X-Lovable-AIG-SDK": "vercel-ai-sdk",
    },
  });
}
