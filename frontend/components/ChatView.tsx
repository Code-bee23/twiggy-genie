"use client";

import { useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Loader2,
  Send,
  Sparkles,
  Wrench,
  XCircle,
} from "lucide-react";
import type { ChatMessage, ToolTraceEntry, UserProfile } from "@/lib/types";

interface ChatViewProps {
  user: UserProfile;
  messages: ChatMessage[];
  streaming: boolean;
  activeProvider: string | null;
  onSendMessage: (text: string) => void;
}

const EXAMPLE_PROMPTS = [
  "Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian",
  "Show me Jain-friendly options without gluten",
  "Check what's in my cart and preview the order",
  "What are the top rated South Indian restaurants near me?",
];

function ToolTraceList({ trace }: { trace: ToolTraceEntry[] }) {
  const [open, setOpen] = useState(false);
  if (!trace || trace.length === 0) return null;

  return (
    <div className="mb-2">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center gap-1.5 text-[11px] font-medium px-2.5 py-1 rounded-full bg-stone-100 hover:bg-stone-200/80 text-stone-600 transition"
      >
        <Wrench className="w-3 h-3 text-brand-500" />
        <span>
          {trace.length} MCP tool call{trace.length > 1 ? "s" : ""}
        </span>
        {open ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
      </button>

      {open && (
        <div className="mt-2 space-y-1.5">
          {trace.map((t, idx) => (
            <div
              key={`${t.tool}-${idx}`}
              className="rounded-xl border border-stone-200/80 bg-stone-50 p-2.5 text-[11px]"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 font-mono font-semibold text-stone-800">
                  {t.status === "running" ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin text-brand-500" />
                  ) : t.ok === false ? (
                    <XCircle className="w-3.5 h-3.5 text-red-500" />
                  ) : (
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                  )}
                  <span>{t.tool}</span>
                </div>
                {t.latency_ms !== undefined && (
                  <span className="text-stone-400">{t.latency_ms}ms</span>
                )}
              </div>
              {t.summary && <div className="text-stone-600 mt-1">{t.summary}</div>}
              {Object.keys(t.arguments || {}).length > 0 && (
                <pre className="mt-1.5 text-[10px] bg-white border border-stone-200 rounded-lg p-1.5 overflow-x-auto text-stone-500">
                  {JSON.stringify(t.arguments)}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function ChatView({
  user,
  messages,
  streaming,
  activeProvider,
  onSendMessage,
}: ChatViewProps) {
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streaming]);

  const submit = (text?: string) => {
    const val = (text ?? input).trim();
    if (!val || streaming) return;
    onSendMessage(val);
    setInput("");
  };

  return (
    <div className="flex flex-col h-full bg-[#f8f7f5]">
      {/* Header */}
      <header className="px-6 py-3.5 bg-white border-b border-stone-200/80 flex items-center justify-between">
        <div>
          <h1 className="font-semibold text-sm text-stone-900">Genie Assistant</h1>
          <p className="text-[11px] text-stone-500">
            Active profile: <span className="font-medium text-stone-700">{user.diet}</span> ·{" "}
            <span className="font-medium text-stone-700">{user.city}</span>
            {user.allergens.length > 0
              ? ` · Blocking ${user.allergens.join(", ")}`
              : " · No allergens blocked"}
            {user.budget ? ` · Budget ₹${user.budget}` : ""}
          </p>
        </div>
        {activeProvider && (
          <span className="text-[11px] font-medium px-2.5 py-1 rounded-full bg-orange-50 text-brand-700 border border-orange-200/70">
            {activeProvider === "deterministic_mcp_fallback"
              ? "MCP Rule Router (No LLM Key)"
              : activeProvider === "none"
              ? "LLM Unconfigured"
              : `LLM: ${activeProvider}`}
          </span>
        )}
      </header>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 md:px-8 py-6">
        {messages.length === 0 ? (
          <div className="max-w-2xl mx-auto text-center py-10 md:py-16">
            <div className="w-14 h-14 mx-auto rounded-2xl bg-gradient-to-br from-brand-500 to-orange-600 text-white flex items-center justify-center shadow-card mb-5">
              <Sparkles className="w-7 h-7" />
            </div>
            <h2 className="text-2xl font-bold text-stone-900 tracking-tight">
              Hi {user.name.split(" ")[0]}, what are you craving?
            </h2>
            <p className="text-sm text-stone-500 mt-2 max-w-md mx-auto">
              I search live menus through Twiggy&apos;s MCP server, block allergens automatically,
              and always ask before placing your order.
            </p>

            <div className="mt-8 grid sm:grid-cols-2 gap-3 text-left">
              {EXAMPLE_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  onClick={() => submit(prompt)}
                  className="p-3.5 rounded-2xl bg-white border border-stone-200/80 hover:border-brand-300 hover:shadow-soft text-xs text-stone-700 leading-relaxed transition"
                >
                  &ldquo;{prompt}&rdquo;
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="max-w-3xl mx-auto space-y-5">
            {messages.map((m) => (
              <div
                key={m.id}
                className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm ${
                    m.role === "user"
                      ? "bg-stone-900 text-white rounded-br-md"
                      : "bg-white text-stone-800 border border-stone-200/80 rounded-bl-md"
                  }`}
                >
                  {m.role === "assistant" && <ToolTraceList trace={m.tool_trace} />}
                  <div className="whitespace-pre-wrap break-words">{m.content}</div>
                  {m.role === "assistant" && !m.content && streaming && (
                    <div className="flex items-center gap-1 py-1">
                      <span className="w-2 h-2 rounded-full bg-brand-400 typing-dot" />
                      <span className="w-2 h-2 rounded-full bg-brand-400 typing-dot" />
                      <span className="w-2 h-2 rounded-full bg-brand-400 typing-dot" />
                    </div>
                  )}
                </div>
              </div>
            ))}
            <div ref={endRef} />
          </div>
        )}
      </div>

      {/* Input */}
      <div className="p-4 bg-white border-t border-stone-200/80">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            submit();
          }}
          className="max-w-3xl mx-auto flex items-center gap-2 bg-stone-50 border border-stone-200 rounded-2xl px-3 py-2 focus-within:ring-2 focus-within:ring-brand-400 focus-within:bg-white transition"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask Genie in English or Hinglish… e.g. 'spicy veg under 300 in 30 min'"
            disabled={streaming}
            className="flex-1 bg-transparent text-sm text-stone-900 placeholder:text-stone-400 focus:outline-none px-1"
          />
          <button
            type="submit"
            disabled={streaming || !input.trim()}
            className="p-2 rounded-xl bg-brand-500 hover:bg-brand-600 text-white transition disabled:opacity-40"
          >
            {streaming ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          </button>
        </form>
      </div>
    </div>
  );
}
