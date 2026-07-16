import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import type { UIMessage } from "ai";
import { ChatWindow } from "@/components/chat/chat-window";
import { threadStore } from "@/lib/chat-threads";

export const Route = createFileRoute("/chat/$threadId")({
  head: () => ({
    meta: [
      { title: "AI Chat — Quality Suite" },
      { name: "description", content: "Streaming AI assistant for explaining, testing, reviewing, refactoring, and documenting code." },
    ],
  }),
  component: ChatThreadPage,
});

function ChatThreadPage() {
  const { threadId } = Route.useParams();
  const [initial, setInitial] = useState<UIMessage[] | null>(null);

  // Load messages for this thread on the client (localStorage is browser-only).
  useEffect(() => {
    const thread = threadStore.get(threadId);
    setInitial(thread?.messages ?? []);
  }, [threadId]);

  if (initial === null) {
    return <div className="rounded-xl border bg-card p-8 text-sm text-muted-foreground">Loading conversation…</div>;
  }

  // Remount ChatWindow per thread so useChat state resets cleanly.
  return <ChatWindow key={threadId} threadId={threadId} initialMessages={initial} />;
}
