"use client";

import { Fragment, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Bot, Send, X, Trash2, Loader2, Sparkles } from "lucide-react";
import { assistantApi, type ChatMsg } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";
import type { UserRole } from "@/types";

/** Jeevay Rana Brothers Assistant — floating chat button (bottom-right) on every signed-in
 * page. Shown only when the server has an OpenAI key. The conversation lives
 * in this browser tab only (sessionStorage) and is cleared on sign-out. */

const SUGGESTIONS: Partial<Record<UserRole, string[]>> & { default: string[] } = {
  SUPER_ADMIN: ["What needs my attention today?", "Which pay orders are unpaid?", "How many trips are on the road?"],
  CONTRACTOR: ["Where are my trips right now?", "How do I submit a new contract?", "How much do I owe Jeevay Rana Brothers?"],
  ADDA_MANAGER: ["Do I have any new offers?", "Which of my trips are waiting for payment?", "How do I assign dumpers?"],
  DUMPER_OWNER: ["Which of my pay orders are ready?", "Show my trips this week", "How is my payment calculated?"],
  DRIVER: ["Which trip am I on?", "How do I mark 'Reached site'?"],
  FUEL_PROVIDER: ["How do I enter fuel with a dispatch code?", "Which fuel bills are unpaid?"],
  MATERIAL_PROVIDER: ["How do I record a loading?", "Which material bills are unpaid?"],
  default: ["How does Jeevay Rana Brothers work?", "How do I change my password?"],
};

/** Tiny, safe formatter: **bold**, "- " bullets, and [text](/internal-link) only. */
function Rich({ text }: { text: string }) {
  const lines = text.replace(/`([^`\n]+)`/g, "$1").replace(/^#{1,6}\s+/gm, "").split("\n");
  const inline = (line: string, key: number) => {
    const parts = line.split(/(\*\*[^*]+\*\*|\[[^\]]+\]\(\/[^)\s]*\))/g);
    return parts.map((p, i) => {
      const bold = p.match(/^\*\*([^*]+)\*\*$/);
      if (bold) return <strong key={`${key}-${i}`}>{bold[1]}</strong>;
      const link = p.match(/^\[([^\]]+)\]\((\/[^)\s]*)\)$/);
      if (link && !link[2].startsWith("//")) {
        return <Link key={`${key}-${i}`} href={link[2]} className="text-brand-700 font-medium underline">{link[1]}</Link>;
      }
      return <Fragment key={`${key}-${i}`}>{p}</Fragment>;
    });
  };
  return (
    <>
      {lines.map((l, i) => {
        const bullet = l.match(/^\s*[-•*]\s+(.*)$/);
        const numbered = l.match(/^\s*(\d+)[.)]\s+(.*)$/);
        if (bullet) return <div key={i} className="flex gap-1.5 pl-1"><span>•</span><span>{inline(bullet[1], i)}</span></div>;
        if (numbered) return <div key={i} className="flex gap-1.5 pl-1"><span>{numbered[1]}.</span><span>{inline(numbered[2], i)}</span></div>;
        if (!l.trim()) return <div key={i} className="h-2" />;
        return <div key={i}>{inline(l, i)}</div>;
      })}
    </>
  );
}

export default function AssistantChat() {
  const { user } = useAuth();
  const [enabled, setEnabled] = useState(false);
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const storeKey = user ? `hdmc_chat_${user.id}` : null;

  useEffect(() => {
    assistantApi.status().then((s) => setEnabled(s.enabled)).catch(() => setEnabled(false));
  }, []);

  useEffect(() => {
    if (!storeKey) return;
    try {
      const raw = sessionStorage.getItem(storeKey);
      if (raw) setMsgs(JSON.parse(raw));
    } catch { /* ignore */ }
  }, [storeKey]);

  useEffect(() => {
    if (!storeKey) return;
    try { sessionStorage.setItem(storeKey, JSON.stringify(msgs.slice(-30))); } catch { /* ignore */ }
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs, storeKey, busy]);

  if (!enabled || !user) return null;

  async function send(text: string) {
    const q = text.trim();
    if (!q || busy) return;
    const next: ChatMsg[] = [...msgs, { role: "user", content: q.slice(0, 1000) }];
    setMsgs(next);
    setInput("");
    setError(null);
    setBusy(true);
    try {
      const r = await assistantApi.chat(next.slice(-12));
      setMsgs((m) => [...m, { role: "assistant", content: r.reply }]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "The assistant couldn't answer. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  const suggestions = SUGGESTIONS[user.role as UserRole] ?? SUGGESTIONS.default;
  const first = user.full_name?.split(" ")[0] ?? "";

  return (
    <div className="no-print">
      {!open && (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="fixed bottom-4 right-4 z-40 h-14 pl-4 pr-5 rounded-full bg-brand-700 text-white shadow-xl flex items-center gap-2 hover:bg-brand-800 transition"
          aria-label="Open Jeevay Rana Brothers Assistant"
        >
          <Bot className="w-6 h-6" />
          <span className="text-sm font-semibold hidden sm:inline">Ask Jeevay Rana Brothers</span>
        </button>
      )}

      {open && (
        <div className="fixed z-50 inset-0 sm:inset-auto sm:bottom-4 sm:right-4 sm:w-[390px] sm:h-[600px] sm:max-h-[calc(100vh-2rem)] bg-white sm:rounded-2xl shadow-2xl border border-gray-200 flex flex-col overflow-hidden">
          <div className="flex items-center gap-3 px-4 py-3 bg-gradient-to-r from-brand-950 to-brand-700 text-white">
            <div className="w-9 h-9 rounded-full bg-white/15 flex items-center justify-center"><Bot className="w-5 h-5" /></div>
            <div className="flex-1 min-w-0">
              <p className="font-semibold leading-tight">Jeevay Rana Brothers Assistant</p>
              <p className="text-[11px] text-white/75">Answers from your own Jeevay Rana Brothers data</p>
            </div>
            {msgs.length > 0 && (
              <button type="button" onClick={() => { setMsgs([]); setError(null); }} className="p-1.5 rounded-lg hover:bg-white/15" title="Clear chat" aria-label="Clear chat">
                <Trash2 className="w-4 h-4" />
              </button>
            )}
            <button type="button" onClick={() => setOpen(false)} className="p-1.5 rounded-lg hover:bg-white/15" aria-label="Close">
              <X className="w-5 h-5" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto px-3 py-4 space-y-3 bg-gray-50" data-no-translate>
            {msgs.length === 0 && (
              <div className="text-center px-2 pt-4">
                <Sparkles className="w-8 h-8 text-accent mx-auto" />
                <p className="mt-2 font-semibold text-gray-800">Assalam o Alaikum{first ? `, ${first}` : ""}!</p>
                <p className="text-sm text-gray-500 mt-1">Ask me about your trips, bills and offers, or how anything in Jeevay Rana Brothers works. English or اردو.</p>
                <div className="mt-4 flex flex-col gap-2">
                  {suggestions.map((s) => (
                    <button key={s} type="button" onClick={() => send(s)} className="text-sm text-left px-3 py-2 rounded-xl border border-gray-200 bg-white hover:border-brand-400 hover:bg-brand-50">
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {msgs.map((m, i) => (
              <div key={i} className={m.role === "user" ? "flex justify-end" : "flex justify-start"}>
                <div
                  dir="auto"
                  className={
                    m.role === "user"
                      ? "max-w-[85%] rounded-2xl rounded-br-md bg-brand-700 text-white px-3.5 py-2 text-sm whitespace-pre-wrap"
                      : "max-w-[90%] rounded-2xl rounded-bl-md bg-white border border-gray-200 text-gray-800 px-3.5 py-2.5 text-sm leading-relaxed"
                  }
                >
                  {m.role === "user" ? m.content : <Rich text={m.content} />}
                </div>
              </div>
            ))}
            {busy && (
              <div className="flex items-center gap-2 text-sm text-gray-500 pl-1">
                <Loader2 className="w-4 h-4 animate-spin" /> Thinking…
              </div>
            )}
            {error && <p className="text-sm text-red-600 px-1">{error}</p>}
            <div ref={endRef} />
          </div>

          <form
            onSubmit={(e) => { e.preventDefault(); send(input); }}
            className="flex items-end gap-2 p-3 border-t border-gray-200 bg-white"
          >
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); } }}
              rows={1}
              maxLength={1000}
              dir="auto"
              placeholder="Type your question…"
              className="flex-1 resize-none max-h-32 px-3 py-2.5 text-sm border border-gray-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
            <button type="submit" disabled={busy || !input.trim()} className="h-10 w-10 shrink-0 rounded-xl bg-accent text-white flex items-center justify-center disabled:opacity-40" aria-label="Send">
              <Send className="w-4 h-4" />
            </button>
          </form>
          <p className="text-[10px] text-gray-400 text-center pb-2 bg-white">AI can make mistakes — check important figures on the page.</p>
        </div>
      )}
    </div>
  );
}
