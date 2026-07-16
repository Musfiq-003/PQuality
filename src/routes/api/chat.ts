import { createFileRoute } from "@tanstack/react-router";
import { convertToModelMessages, streamText, type UIMessage } from "ai";
import { createLovableAiGatewayProvider } from "@/lib/ai-gateway.server";

const SYSTEM_PROMPT = `You are Quality Suite's AI coding assistant. You help engineers:
- Explain code clearly, step by step.
- Generate unit tests (pytest for Python, vitest/jest for JS/TS) with edge cases.
- Review code for correctness, readability, security, and performance.
- Find bugs and explain the root cause plus a suggested fix.
- Refactor code while preserving behavior.
- Generate documentation (docstrings, README sections, API docs).

Always respond in GitHub-flavored Markdown. Wrap code in fenced code blocks with the correct language tag (e.g. \`\`\`python, \`\`\`ts). Be concise but complete.`;

type ChatBody = { messages?: unknown };

export const Route = createFileRoute("/api/chat")({
  server: {
    handlers: {
      POST: async ({ request }) => {
        const { messages } = (await request.json()) as ChatBody;
        if (!Array.isArray(messages)) {
          return new Response("messages required", { status: 400 });
        }

        const key = process.env.LOVABLE_API_KEY;
        if (!key) return new Response("Missing LOVABLE_API_KEY", { status: 500 });

        const gateway = createLovableAiGatewayProvider(key);
        const result = streamText({
          model: gateway("google/gemini-3-flash-preview"),
          system: SYSTEM_PROMPT,
          messages: await convertToModelMessages(messages as UIMessage[]),
        });

        return result.toUIMessageStreamResponse({
          originalMessages: messages as UIMessage[],
          onError: (error) => {
            console.error("chat stream error", error);
            const msg = error instanceof Error ? error.message : String(error);
            if (msg.includes("429")) return "Rate limit reached. Please try again in a moment.";
            if (msg.includes("402")) return "AI credits exhausted. Add credits in workspace settings.";
            return "The assistant hit an unexpected error.";
          },
        });
      },
    },
  },
});
