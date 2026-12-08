import React, { useState } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { MessageCircle, Send, Sparkles, X } from "lucide-react";
import { storeApi } from "@/api/client";
import type { AIChatResponse } from "@/types";

interface ChatMsg {
  role: "user" | "assistant";
  content: string;
  meta?: AIChatResponse;
}

const SUGGESTIONS = [
  "Which smartwatch is best for fitness?",
  "Can I return an unopened product?",
  "Where is my order?",
  "Compare headphones",
];

export function FloatingAIAssistant() {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      role: "assistant",
      content:
        "Welcome to NovaRetail Concierge. Ask about products, comparisons, shipping & returns, or sign in to check your order status.",
    },
  ]);

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setLoading(true);
    try {
      const res = await storeApi<AIChatResponse>("/storefront/ai/chat", {
        method: "POST",
        body: JSON.stringify({ message: trimmed }),
      });
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: res.reply, meta: res },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content:
            err instanceof Error
              ? `Sorry, I couldn't complete that request: ${err.message}`
              : "Assistant temporarily unavailable.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed bottom-5 right-5 z-40">
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 16, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 16, scale: 0.96 }}
            className="mb-3 w-[360px] max-w-[calc(100vw-2rem)] h-[500px] liquid-glass rounded-3xl flex flex-col overflow-hidden"
          >
            <div className="flex items-center justify-between px-4 py-3 border-b border-border bg-gradient-to-r from-violet-600/15 to-sky-500/15">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-violet-500" />
                <div>
                  <p className="text-xs font-bold">NovaRetail AI Concierge</p>
                  <p className="text-[10px] text-muted-foreground">
                    Live Catalog • ClientOps Policy RAG
                  </p>
                </div>
              </div>
              <button
                aria-label="Close AI Assistant"
                onClick={() => setOpen(false)}
                className="p-1 rounded-full hover:bg-muted"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-3.5 space-y-3 text-xs">
              {messages.map((m, idx) => (
                <div
                  key={idx}
                  className={`rounded-2xl p-3 space-y-2 ${
                    m.role === "user"
                      ? "bg-gradient-to-r from-violet-600 to-sky-500 text-white ml-8"
                      : "bg-muted/70 border border-border mr-6"
                  }`}
                >
                  <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>
                  {m.meta?.products && m.meta.products.length > 0 && (
                    <div className="space-y-1.5 pt-1">
                      {m.meta.products.slice(0, 2).map((p) => (
                        <Link
                          key={p.id}
                          to={`/products/${p.id}`}
                          onClick={() => setOpen(false)}
                          className="flex items-center gap-2 rounded-xl border border-border bg-card p-1.5 hover:border-primary transition"
                        >
                          <img
                            src={p.image_url}
                            alt={p.name}
                            className="h-9 w-9 rounded-lg object-cover"
                          />
                          <div className="min-w-0">
                            <p className="font-semibold truncate">{p.name}</p>
                            <p className="text-[11px] text-muted-foreground">
                              ${p.price.toFixed(2)} • {p.stock_qty} left
                            </p>
                          </div>
                        </Link>
                      ))}
                    </div>
                  )}
                  {m.meta?.citations && m.meta.citations.length > 0 && (
                    <p className="text-[10px] text-muted-foreground">
                      Sources: {m.meta.citations.map((c) => c.filename).join(", ")}
                    </p>
                  )}
                  {m.meta?.actions && m.meta.actions.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {m.meta.actions.map((act, i) => (
                        <Link
                          key={i}
                          to={act.to}
                          onClick={() => setOpen(false)}
                          className="rounded-full bg-primary/10 text-primary px-2.5 py-1 text-[11px] font-semibold hover:bg-primary/20"
                        >
                          {act.label}
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
              ))}
              {loading && (
                <div className="rounded-2xl p-3 bg-muted/70 text-muted-foreground mr-8">
                  Checking live catalog &amp; policies...
                </div>
              )}
            </div>

            <div className="px-3 pb-2 flex gap-1.5 overflow-x-auto">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => sendMessage(s)}
                  className="shrink-0 rounded-full border border-border px-2.5 py-1 text-[10px] hover:bg-muted"
                >
                  {s}
                </button>
              ))}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendMessage(input);
              }}
              className="p-3 border-t border-border flex gap-2"
            >
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask about products, policies, orders..."
                className="flex-1 rounded-full border border-border bg-background px-3.5 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary/40"
              />
              <button
                type="submit"
                aria-label="Send assistant message"
                disabled={loading || !input.trim()}
                className="flex h-8 w-8 items-center justify-center rounded-full bg-primary text-white disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" />
              </button>
            </form>
          </motion.div>
        )}
      </AnimatePresence>

      <motion.button
        whileHover={{ scale: 1.05 }}
        whileTap={{ scale: 0.96 }}
        aria-label="Open AI Shopping Assistant"
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-2 rounded-full bg-gradient-to-r from-violet-600 to-sky-500 px-4 py-3 text-white shadow-xl shadow-violet-600/30 text-xs font-semibold"
      >
        <MessageCircle className="h-4 w-4" />
        <span className="hidden sm:inline">AI Shopping Concierge</span>
      </motion.button>
    </div>
  );
}
