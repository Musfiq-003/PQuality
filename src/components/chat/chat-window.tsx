import { useChat } from "@ai-sdk/react";
import { DefaultChatTransport, type UIMessage } from "ai";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowUp, Bot, ChevronDown, FileCode2, Loader2, Sparkles, Square, User,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils";
import { useProjects } from "@/lib/api-hooks";
import { threadStore } from "@/lib/chat-threads";
import { MarkdownMessage } from "./markdown-message";

type Capability =
  | "general" | "explain" | "review" | "generate_tests"
  | "vulnerabilities" | "refactor" | "analyze_reports";

const CAPABILITIES: { value: Capability; label: string; hint: string }[] = [
  { value: "general", label: "General", hint: "Ask anything about the project." },
  { value: "explain", label: "Explain code", hint: "Explain what code does, step by step." },
  { value: "review", label: "Review files", hint: "Correctness, security, performance, style." },
  { value: "generate_tests", label: "Generate tests", hint: "pytest / vitest with edge cases." },
  { value: "vulnerabilities", label: "Explain vulnerabilities", hint: "Root cause + fix for findings." },
  { value: "refactor", label: "Suggest refactoring", hint: "Preserve behavior, improve clarity." },
  { value: "analyze_reports", label: "Analyze reports", hint: "Summarize tests / coverage / security." },
];

const CAPABILITY_PROMPTS: Record<Capability, string> = {
  general: "",
  explain: "Explain the retrieved code from this project step by step. Highlight non-obvious behavior.",
  review: "Review the retrieved code for correctness, security, performance, and readability. Group findings by severity.",
  generate_tests: "Generate thorough unit tests (with edge cases) for the retrieved code.",
  vulnerabilities: "Walk through each security finding in the latest analysis. Explain root cause, exploit path, and a concrete fix.",
  refactor: "Suggest refactorings for the retrieved code that preserve behavior but improve clarity.",
  analyze_reports: "Analyze the latest analysis reports and summarize the top 3 things to fix next.",
};

export function ChatWindow({
  threadId,
  initialMessages,
}: {
  threadId: string;
  initialMessages: UIMessage[];
}) {
  const projects = useProjects();

  const [project, setProject] = useState<string>("");
  const [filePath, setFilePath] = useState("");
  const [fileContent, setFileContent] = useState("");
  const [includeAnalysis, setIncludeAnalysis] = useState(true);
  const [capability, setCapability] = useState<Capability>("general");
  const [showContext, setShowContext] = useState(true);

  // Auto-select first project when list arrives.
  useEffect(() => {
    if (!project && projects.data && projects.data.length > 0) {
      setProject(projects.data[0].name);
    }
  }, [projects.data, project]);

  const transport = useMemo(
    () =>
      new DefaultChatTransport({
        api: "/api/assistant",
        prepareSendMessagesRequest: ({ messages, body }) => ({
          body: {
            ...body,
            messages,
            context: {
              project: project || undefined,
              file_path: filePath || undefined,
              file_content: fileContent || undefined,
              include_analysis: includeAnalysis,
              capability,
            },
          },
        }),
      }),
    [project, filePath, fileContent, includeAnalysis, capability],
  );

  const { messages, sendMessage, status, stop, error } = useChat({
    id: threadId,
    messages: initialMessages,
    transport,
  });

  const [input, setInput] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const isLoading = status === "submitted" || status === "streaming";

  useEffect(() => {
    if (messages.length > 0) threadStore.saveMessages(threadId, messages);
  }, [messages, threadId]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, status]);

  useEffect(() => {
    textareaRef.current?.focus();
  }, [threadId, status]);

  const submit = async () => {
    const text = input.trim();
    if (!text || isLoading) return;
    setInput("");
    await sendMessage({ text });
  };

  const runCapability = async (cap: Capability) => {
    setCapability(cap);
    const seed = CAPABILITY_PROMPTS[cap];
    if (!seed || isLoading) return;
    await sendMessage({ text: seed });
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void submit();
    }
  };

  const onFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const text = await f.text();
    setFilePath(f.name);
    setFileContent(text.slice(0, 200_000));
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[280px_1fr]">
      {/* Context panel */}
      <aside className="rounded-xl border bg-card p-3">
        <button
          className="flex w-full items-center justify-between px-1 py-1 text-sm font-medium"
          onClick={() => setShowContext((v) => !v)}
        >
          <span className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-primary" /> Assistant context
          </span>
          <ChevronDown className={cn("h-4 w-4 transition", !showContext && "-rotate-90")} />
        </button>

        {showContext && (
          <div className="mt-3 space-y-3">
            <div className="space-y-1.5">
              <Label className="text-xs">Project</Label>
              <Select value={project} onValueChange={setProject}>
                <SelectTrigger><SelectValue placeholder="Select project" /></SelectTrigger>
                <SelectContent>
                  {(projects.data ?? []).map((p) => (
                    <SelectItem key={p.name} value={p.name}>{p.name}</SelectItem>
                  ))}
                  {(!projects.data || projects.data.length === 0) && (
                    <SelectItem value="__none" disabled>No projects yet</SelectItem>
                  )}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs">Current file (path)</Label>
              <Input
                value={filePath}
                onChange={(e) => setFilePath(e.target.value)}
                placeholder="src/foo.ts"
                className="h-9"
              />
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs">Upload file content</Label>
              <label className="flex cursor-pointer items-center gap-2 rounded-md border border-dashed px-2 py-2 text-xs text-muted-foreground hover:border-primary/40">
                <FileCode2 className="h-3.5 w-3.5" />
                <span className="truncate">
                  {fileContent
                    ? `${filePath || "file"} · ${fileContent.length.toLocaleString()} chars`
                    : "Choose a file"}
                </span>
                <input type="file" className="hidden" onChange={onFileUpload} />
              </label>
              {fileContent && (
                <button
                  className="text-[11px] text-muted-foreground hover:underline"
                  onClick={() => setFileContent("")}
                >Clear file</button>
              )}
            </div>

            <div className="flex items-center justify-between gap-2 rounded-md border px-2 py-2">
              <div>
                <p className="text-xs font-medium">Include analysis results</p>
                <p className="text-[11px] text-muted-foreground">
                  Feed latest tests, coverage & findings.
                </p>
              </div>
              <Switch checked={includeAnalysis} onCheckedChange={setIncludeAnalysis} />
            </div>

            <div className="space-y-1.5">
              <Label className="text-xs">Capability</Label>
              <div className="grid grid-cols-1 gap-1">
                {CAPABILITIES.map((c) => (
                  <button
                    key={c.value}
                    onClick={() => runCapability(c.value)}
                    className={cn(
                      "flex flex-col items-start rounded-md border px-2 py-1.5 text-left text-xs transition hover:border-primary/40 hover:bg-accent",
                      capability === c.value && "border-primary/60 bg-accent",
                    )}
                  >
                    <span className="font-medium">{c.label}</span>
                    <span className="text-[10.5px] text-muted-foreground">{c.hint}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}
      </aside>

      {/* Chat surface */}
      <div className="flex h-[calc(100vh-8rem)] flex-col overflow-hidden rounded-xl border bg-card">
        <div ref={scrollRef} className="flex-1 overflow-y-auto px-4 py-6 sm:px-6">
          {messages.length === 0 ? (
            <EmptyState project={project} capability={capability} />
          ) : (
            <div className="mx-auto flex max-w-3xl flex-col gap-6">
              {messages.map((m) => <MessageRow key={m.id} message={m} />)}
              {status === "submitted" && (
                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                  <Loader2 className="h-4 w-4 animate-spin" /> Thinking…
                </div>
              )}
              {error && (
                <div className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                  {error.message || "Something went wrong."}
                </div>
              )}
            </div>
          )}
        </div>

        <div className="border-t bg-background/60 p-3 sm:p-4">
          <div className="mx-auto flex max-w-3xl items-end gap-2">
            <Textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder={
                project
                  ? `Ask about ${project}${filePath ? ` · ${filePath}` : ""}…`
                  : "Pick a project on the left, then ask anything about the code…"
              }
              className="max-h-48 min-h-[52px] resize-none"
              rows={2}
            />
            {isLoading ? (
              <Button size="icon" variant="secondary" onClick={() => stop()} aria-label="Stop">
                <Square className="h-4 w-4" />
              </Button>
            ) : (
              <Button size="icon" onClick={submit} disabled={!input.trim()} aria-label="Send">
                <ArrowUp className="h-4 w-4" />
              </Button>
            )}
          </div>
          <p className="mx-auto mt-2 max-w-3xl text-center text-[11px] text-muted-foreground">
            RAG over project embeddings · streaming via Lovable AI Gateway
          </p>
        </div>
      </div>
    </div>
  );
}

function MessageRow({ message }: { message: UIMessage }) {
  const text = message.parts.map((p) => (p.type === "text" ? p.text : "")).join("");
  const isUser = message.role === "user";
  return (
    <div className={cn("flex gap-3", isUser ? "flex-row-reverse" : "flex-row")}>
      <div className={cn(
        "grid h-8 w-8 shrink-0 place-items-center rounded-full",
        isUser ? "bg-primary text-primary-foreground" : "bg-muted text-foreground",
      )}>
        {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
      </div>
      <div className={cn(
        "min-w-0 max-w-[85%] rounded-2xl px-4 py-3 text-sm",
        isUser ? "bg-primary text-primary-foreground" : "bg-muted/60",
      )}>
        {isUser ? (
          <div className="whitespace-pre-wrap">{text}</div>
        ) : (
          <MarkdownMessage content={text || "…"} />
        )}
      </div>
    </div>
  );
}

function EmptyState({ project, capability }: { project: string; capability: Capability }) {
  const cap = CAPABILITIES.find((c) => c.value === capability)!;
  return (
    <div className="mx-auto flex max-w-2xl flex-col items-center gap-6 py-10 text-center">
      <div className="grid h-14 w-14 place-items-center rounded-2xl bg-primary/10 text-primary">
        <Bot className="h-7 w-7" />
      </div>
      <div>
        <h2 className="text-xl font-semibold">AI Software Engineer</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Retrieval-augmented answers over {project ? <><code className="font-mono">{project}</code>'s code and</> : "your project's code and"} latest analysis.
        </p>
      </div>
      <div className="rounded-lg border bg-background px-4 py-3 text-left text-sm">
        <p className="font-medium">Current capability: {cap.label}</p>
        <p className="mt-1 text-xs text-muted-foreground">{cap.hint}</p>
      </div>
      <p className="text-xs text-muted-foreground">
        Pick a capability on the left to run it instantly, or type your own question below.
      </p>
    </div>
  );
}
