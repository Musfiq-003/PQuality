import type { UIMessage } from "ai";

export type ChatThread = {
  id: string;
  title: string;
  updatedAt: number;
  messages: UIMessage[];
};

const KEY = "quality-suite.chat.threads.v1";

function safeRead(): ChatThread[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as ChatThread[];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function safeWrite(threads: ChatThread[]) {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(KEY, JSON.stringify(threads));
  } catch {
    /* quota — ignore */
  }
}

export const threadStore = {
  list(): ChatThread[] {
    return safeRead().sort((a, b) => b.updatedAt - a.updatedAt);
  },
  get(id: string): ChatThread | undefined {
    return safeRead().find((t) => t.id === id);
  },
  upsert(thread: ChatThread) {
    const all = safeRead().filter((t) => t.id !== thread.id);
    all.push(thread);
    safeWrite(all);
  },
  saveMessages(id: string, messages: UIMessage[]) {
    const all = safeRead();
    const idx = all.findIndex((t) => t.id === id);
    const title = deriveTitle(messages);
    if (idx === -1) {
      all.push({ id, title, updatedAt: Date.now(), messages });
    } else {
      all[idx] = { ...all[idx], messages, updatedAt: Date.now(), title: all[idx].title === "New chat" ? title : all[idx].title };
    }
    safeWrite(all);
  },
  rename(id: string, title: string) {
    const all = safeRead();
    const idx = all.findIndex((t) => t.id === id);
    if (idx !== -1) {
      all[idx] = { ...all[idx], title, updatedAt: Date.now() };
      safeWrite(all);
    }
  },
  remove(id: string) {
    safeWrite(safeRead().filter((t) => t.id !== id));
  },
  createId(): string {
    return typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : Math.random().toString(36).slice(2) + Date.now().toString(36);
  },
};

function deriveTitle(messages: UIMessage[]): string {
  const first = messages.find((m) => m.role === "user");
  if (!first) return "New chat";
  const text = first.parts
    .map((p) => (p.type === "text" ? p.text : ""))
    .join(" ")
    .trim();
  return text ? text.slice(0, 48) : "New chat";
}
