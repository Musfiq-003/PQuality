import { createFileRoute, Link, Outlet, useNavigate, useParams, useRouterState } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { MessageSquarePlus, Trash2, MessageSquare } from "lucide-react";
import { Button } from "@/components/ui/button";
import { threadStore, type ChatThread } from "@/lib/chat-threads";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/chat")({
  component: ChatLayout,
});

function ChatLayout() {
  const navigate = useNavigate();
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const [threads, setThreads] = useState<ChatThread[]>([]);
  const [hydrated, setHydrated] = useState(false);

  // Idempotent bootstrap: load threads (and create one if empty) on the client only.
  useEffect(() => {
    const existing = threadStore.list();
    if (existing.length === 0) {
      const id = threadStore.createId();
      const thread: ChatThread = { id, title: "New chat", updatedAt: Date.now(), messages: [] };
      threadStore.upsert(thread);
      setThreads([thread]);
      if (pathname === "/chat") navigate({ to: "/chat/$threadId", params: { threadId: id } });
    } else {
      setThreads(existing);
      if (pathname === "/chat") {
        navigate({ to: "/chat/$threadId", params: { threadId: existing[0].id } });
      }
    }
    setHydrated(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Re-sync sidebar as messages get saved elsewhere
  useEffect(() => {
    const t = setInterval(() => setThreads(threadStore.list()), 1500);
    return () => clearInterval(t);
  }, []);

  const activeId = pathname.startsWith("/chat/") ? pathname.split("/")[2] : undefined;

  const newThread = () => {
    const id = threadStore.createId();
    const thread: ChatThread = { id, title: "New chat", updatedAt: Date.now(), messages: [] };
    threadStore.upsert(thread);
    setThreads(threadStore.list());
    navigate({ to: "/chat/$threadId", params: { threadId: id } });
  };

  const deleteThread = (id: string) => {
    threadStore.remove(id);
    const remaining = threadStore.list();
    setThreads(remaining);
    if (activeId === id) {
      if (remaining.length > 0) navigate({ to: "/chat/$threadId", params: { threadId: remaining[0].id } });
      else newThread();
    }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[260px_1fr]">
      <aside className="rounded-xl border bg-card p-3">
        <Button className="w-full justify-start gap-2" onClick={newThread}>
          <MessageSquarePlus className="h-4 w-4" /> New chat
        </Button>
        <div className="mt-3 space-y-1">
          {!hydrated ? (
            <p className="px-2 py-4 text-xs text-muted-foreground">Loading…</p>
          ) : threads.length === 0 ? (
            <p className="px-2 py-4 text-xs text-muted-foreground">No conversations yet.</p>
          ) : (
            threads.map((t) => (
              <div
                key={t.id}
                className={cn(
                  "group flex items-center gap-1 rounded-md px-2 py-1.5 text-sm hover:bg-accent",
                  activeId === t.id && "bg-accent",
                )}
              >
                <Link
                  to="/chat/$threadId"
                  params={{ threadId: t.id }}
                  className="flex min-w-0 flex-1 items-center gap-2"
                >
                  <MessageSquare className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                  <span className="truncate">{t.title || "New chat"}</span>
                </Link>
                <button
                  onClick={() => deleteThread(t.id)}
                  aria-label="Delete conversation"
                  className="opacity-0 transition-opacity group-hover:opacity-100"
                >
                  <Trash2 className="h-3.5 w-3.5 text-muted-foreground hover:text-destructive" />
                </button>
              </div>
            ))
          )}
        </div>
      </aside>
      <section className="min-w-0">
        <Outlet />
      </section>
    </div>
  );
}
