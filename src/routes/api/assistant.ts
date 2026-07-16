/**
 * AI Software Engineer Assistant endpoint.
 *
 * Enriches the streaming chat with:
 *   - project-scoped RAG hits from Qdrant (via the FastAPI backend)
 *   - the latest analysis snapshot (findings, coverage, tests)
 *   - an optional "current file" pinned by the user
 *
 * Streams tokens through the Lovable AI Gateway.
 */
import { createFileRoute } from "@tanstack/react-router";
import { convertToModelMessages, streamText, type UIMessage } from "ai";

import { createLovableAiGatewayProvider } from "@/lib/ai-gateway.server";

const BACKEND_BASE =
  process.env.API_BASE_URL ||
  process.env.VITE_API_BASE_URL ||
  "http://localhost:8000/api/v1";

type Capability =
  | "explain"
  | "review"
  | "generate_tests"
  | "vulnerabilities"
  | "refactor"
  | "analyze_reports"
  | "general";

interface AssistantContext {
  project?: string;
  file_path?: string;
  file_content?: string;
  include_analysis?: boolean;
  capability?: Capability;
}

interface AssistantBody {
  messages?: UIMessage[];
  context?: AssistantContext;
}

const CAPABILITY_HINTS: Record<Capability, string> = {
  explain:
    "Focus on EXPLAINING code clearly, step by step. Highlight non-obvious behavior, invariants, and side effects.",
  review:
    "Perform a CODE REVIEW covering correctness, readability, security, performance, and maintainability. Group findings by severity.",
  generate_tests:
    "GENERATE UNIT TESTS. Use pytest for Python and vitest/jest for TS/JS. Cover happy paths, edge cases, and error paths. Emit runnable code.",
  vulnerabilities:
    "EXPLAIN VULNERABILITIES: for each finding, describe the root cause, the exploit path, the blast radius, and a concrete fix.",
  refactor:
    "SUGGEST REFACTORING while preserving behavior. Prefer small, isolated changes. Show before/after diffs where useful.",
  analyze_reports:
    "ANALYZE the provided analysis reports (tests, coverage, security, performance). Summarize the health of the project and the top 3 things to fix next.",
  general:
    "Be a helpful senior software engineer. Choose the format that best fits the question.",
};

const SYSTEM_BASE = `You are Quality Suite's AI Software Engineer Assistant.
Capabilities: explain code, review files, generate tests, explain vulnerabilities,
suggest refactoring, and analyze analysis reports.

You have access to project-specific context (retrieved code, current file, and
the latest analysis results). Cite files with backtick paths like \`src/foo.ts\`.
When you quote retrieved snippets, mention their source path.

Always respond in GitHub-flavored Markdown. Wrap code in fenced blocks with the
correct language tag.`;

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T | null> {
  try {
    const res = await fetch(`${BACKEND_BASE}${path}`, {
      headers: { "content-type": "application/json", ...(init?.headers ?? {}) },
      ...init,
    });
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

interface RagHit {
  id: string;
  source: string;
  score: number;
  text: string;
}

interface ProjectContext {
  latest_job: { id: string; status: string; engines: string[]; created_at: string } | null;
  findings: Array<{ rule: string; severity: string; file: string; line: number | null; title: string; scanner: string }>;
  coverage: Record<string, unknown> | null;
  tests: Record<string, unknown> | null;
}

async function buildContextPrompt(
  context: AssistantContext,
  lastUserText: string,
): Promise<{ system: string; sources: RagHit[] }> {
  const parts: string[] = [SYSTEM_BASE];
  const cap = context.capability ?? "general";
  parts.push(`\n## Task\n${CAPABILITY_HINTS[cap]}`);

  const sources: RagHit[] = [];

  if (context.project) {
    parts.push(`\n## Project\n\`${context.project}\``);

    // RAG search
    const rag = await fetchJson<{ hits: RagHit[] }>("/assistant/search", {
      method: "POST",
      body: JSON.stringify({
        project: context.project,
        query: lastUserText.slice(0, 2000),
        top_k: 6,
        file_hint: context.file_path,
      }),
    });
    if (rag && rag.hits.length > 0) {
      sources.push(...rag.hits);
      parts.push(`\n## Retrieved code (top ${rag.hits.length})`);
      rag.hits.forEach((h, i) => {
        parts.push(
          `\n[${i + 1}] \`${h.source}\` (score ${h.score.toFixed(2)}):\n\`\`\`\n${truncate(h.text, 1200)}\n\`\`\``,
        );
      });
    }

    if (context.include_analysis) {
      const ctx = await fetchJson<ProjectContext>(
        `/assistant/context/${encodeURIComponent(context.project)}`,
      );
      if (ctx && ctx.latest_job) {
        parts.push(
          `\n## Latest analysis\nJob \`${ctx.latest_job.id.slice(0, 8)}\` — status ${ctx.latest_job.status}, engines: ${ctx.latest_job.engines.join(", ")}`,
        );
        if (ctx.tests) parts.push(`\n### Tests\n\`\`\`json\n${JSON.stringify(ctx.tests, null, 2).slice(0, 1500)}\n\`\`\``);
        if (ctx.coverage) parts.push(`\n### Coverage\n\`\`\`json\n${JSON.stringify(ctx.coverage, null, 2).slice(0, 1500)}\n\`\`\``);
        if (ctx.findings.length > 0) {
          parts.push(`\n### Security findings (${ctx.findings.length})`);
          ctx.findings.slice(0, 10).forEach((f) => {
            parts.push(
              `- **${f.severity.toUpperCase()}** \`${f.file ?? "?"}${f.line ? `:${f.line}` : ""}\` — ${f.title ?? f.rule} (${f.scanner ?? "?"})`,
            );
          });
        }
      }
    }
  }

  if (context.file_path && context.file_content) {
    parts.push(
      `\n## Current file: \`${context.file_path}\`\n\`\`\`\n${truncate(context.file_content, 8000)}\n\`\`\``,
    );
  }

  return { system: parts.join("\n"), sources };
}

function truncate(s: string, max: number): string {
  return s.length > max ? `${s.slice(0, max)}\n… (truncated)` : s;
}

function extractLastUserText(messages: UIMessage[]): string {
  for (let i = messages.length - 1; i >= 0; i--) {
    const m = messages[i];
    if (m.role === "user") {
      return m.parts.map((p) => (p.type === "text" ? p.text : "")).join(" ").trim();
    }
  }
  return "";
}

export const Route = createFileRoute("/api/assistant")({
  server: {
    handlers: {
      POST: async ({ request }) => {
        const { messages, context = {} } = (await request.json()) as AssistantBody;
        if (!Array.isArray(messages)) {
          return new Response("messages required", { status: 400 });
        }

        const apiKey = process.env.LOVABLE_API_KEY;
        if (!apiKey) return new Response("Missing LOVABLE_API_KEY", { status: 500 });

        const lastUser = extractLastUserText(messages);
        const { system } = await buildContextPrompt(context, lastUser);

        const gateway = createLovableAiGatewayProvider(apiKey);
        const result = streamText({
          model: gateway("google/gemini-3-flash-preview"),
          system,
          messages: await convertToModelMessages(messages),
        });

        return result.toUIMessageStreamResponse({
          originalMessages: messages,
          onError: (error) => {
            console.error("assistant stream error", error);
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
