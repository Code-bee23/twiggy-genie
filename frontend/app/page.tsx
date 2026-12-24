"use client";

import { useCallback, useEffect, useState } from "react";
import { Menu, ShoppingBag, X } from "lucide-react";
import { AuthView } from "@/components/AuthView";
import { CartSidebar } from "@/components/CartSidebar";
import { ChatView } from "@/components/ChatView";
import { DiscoverView } from "@/components/DiscoverView";
import { OrdersView } from "@/components/OrdersView";
import { ProfileView } from "@/components/ProfileView";
import { Sidebar, type NavTab } from "@/components/Sidebar";
import { api, getStoredToken, setStoredToken, streamChat } from "@/lib/api";
import type {
  Cart,
  ChatMessage,
  ConversationSummary,
  Order,
  ToolTraceEntry,
  UserProfile,
} from "@/lib/types";

export default function HomePage() {
  const [booting, setBooting] = useState(true);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [activeTab, setActiveTab] = useState<NavTab>("chat");

  const [cart, setCart] = useState<Cart | null>(null);
  const [orders, setOrders] = useState<Order[]>([]);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [streaming, setStreaming] = useState(false);
  const [activeProvider, setActiveProvider] = useState<string | null>(null);

  const [leftOpen, setLeftOpen] = useState(false);
  const [rightOpen, setRightOpen] = useState(false);

  const hydrateUserData = useCallback(async () => {
    const [c, o, convs] = await Promise.all([
      api.getCart(),
      api.listOrders(),
      api.listConversations(),
    ]);
    setCart(c);
    setOrders(o);
    setConversations(convs);
  }, []);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setBooting(false);
      return;
    }
    api
      .me()
      .then(async (u) => {
        setUser(u);
        await hydrateUserData();
      })
      .catch(() => {
        setStoredToken(null);
      })
      .finally(() => setBooting(false));
  }, [hydrateUserData]);

  // Periodically poll active orders so simulator stage transitions appear live.
  useEffect(() => {
    if (!user) return;
    const hasActive = orders.some(
      (o) => !["DELIVERED", "CANCELLED"].includes(o.status)
    );
    if (!hasActive) return;
    const id = setInterval(() => {
      api.listOrders().then(setOrders).catch(() => {});
    }, 5000);
    return () => clearInterval(id);
  }, [user, orders]);

  const handleAuthenticated = async (u: UserProfile) => {
    setUser(u);
    await hydrateUserData();
  };

  const handleLogout = () => {
    setStoredToken(null);
    setUser(null);
    setCart(null);
    setOrders([]);
    setConversations([]);
    setActiveConvId(null);
    setMessages([]);
  };

  const handleSelectConversation = async (id: string) => {
    try {
      const detail = await api.getConversation(id);
      setActiveConvId(detail.id);
      setMessages(
        detail.messages.map((m) => ({
          ...m,
          tool_trace: (m.tool_trace || []).map((t) => ({ ...t, status: "done" })),
        }))
      );
      setLeftOpen(false);
    } catch {
      // ignore
    }
  };

  const handleNewConversation = () => {
    setActiveConvId(null);
    setMessages([]);
    setLeftOpen(false);
  };

  const handleDeleteConversation = async (id: string) => {
    try {
      await api.deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (activeConvId === id) {
        handleNewConversation();
      }
    } catch {
      // ignore
    }
  };

  const handleSendMessage = async (text: string) => {
    const userMsg: ChatMessage = {
      id: `local-u-${Date.now()}`,
      role: "user",
      content: text,
      tool_trace: [],
    };
    const asstId = `local-a-${Date.now()}`;
    const asstMsg: ChatMessage = {
      id: asstId,
      role: "assistant",
      content: "",
      tool_trace: [],
    };
    setMessages((prev) => [...prev, userMsg, asstMsg]);
    setStreaming(true);

    try {
      await streamChat(text, activeConvId, {
        onMeta: (meta) => {
          if (meta.conversation_id) setActiveConvId(meta.conversation_id);
          setActiveProvider(meta.provider);
        },
        onToolStart: (ev) => {
          const entry: ToolTraceEntry = {
            tool: ev.tool,
            arguments: ev.arguments || {},
            status: "running",
          };
          setMessages((prev) =>
            prev.map((m) =>
              m.id === asstId ? { ...m, tool_trace: [...m.tool_trace, entry] } : m
            )
          );
        },
        onToolEnd: (ev) => {
          setMessages((prev) =>
            prev.map((m) => {
              if (m.id !== asstId) return m;
              const nextTrace = [...m.tool_trace];
              const runIdx = nextTrace.findIndex(
                (t) => t.tool === ev.tool && t.status === "running"
              );
              const doneEntry: ToolTraceEntry = {
                tool: ev.tool,
                arguments: ev.arguments || {},
                ok: ev.ok,
                latency_ms: ev.latency_ms,
                summary: ev.summary,
                status: "done",
              };
              if (runIdx >= 0) nextTrace[runIdx] = doneEntry;
              else nextTrace.push(doneEntry);
              return { ...m, tool_trace: nextTrace };
            })
          );
        },
        onToken: (chunk) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === asstId ? { ...m, content: m.content + chunk } : m
            )
          );
        },
        onCart: (updatedCart) => {
          setCart(updatedCart);
        },
        onDone: async (done) => {
          setActiveConvId(done.conversation_id);
          setActiveProvider(done.provider);
          setMessages((prev) =>
            prev.map((m) =>
              m.id === asstId
                ? {
                    ...m,
                    id: done.message_id || m.id,
                    content: done.content,
                    tool_trace: (done.tool_trace || []).map((t) => ({
                      ...t,
                      status: "done",
                    })),
                  }
                : m
            )
          );
          await hydrateUserData();
        },
        onError: (msg) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === asstId
                ? { ...m, content: `Something went wrong: ${msg}` }
                : m
            )
          );
        },
      });
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === asstId
            ? {
                ...m,
                content: `Unable to reach Genie backend: ${
                  err instanceof Error ? err.message : "Network error"
                }`,
              }
            : m
        )
      );
    } finally {
      setStreaming(false);
    }
  };

  if (booting) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#f8f7f5] text-stone-500 text-sm">
        Loading Twiggy Genie…
      </div>
    );
  }

  if (!user) {
    return <AuthView onAuthenticated={handleAuthenticated} />;
  }

  return (
    <div className="h-screen w-screen overflow-hidden flex flex-col bg-[#f8f7f5]">
      {/* Mobile top bar */}
      <div className="lg:hidden flex items-center justify-between px-4 py-2.5 bg-white border-b border-stone-200">
        <button
          onClick={() => setLeftOpen(true)}
          className="p-1.5 rounded-lg hover:bg-stone-100"
        >
          <Menu className="w-5 h-5" />
        </button>
        <span className="font-bold text-sm text-stone-900">Twiggy Genie</span>
        <button
          onClick={() => setRightOpen(true)}
          className="relative p-1.5 rounded-lg hover:bg-stone-100"
        >
          <ShoppingBag className="w-5 h-5 text-brand-500" />
          {(cart?.item_count ?? 0) > 0 && (
            <span className="absolute -top-0.5 -right-0.5 text-[10px] font-bold bg-brand-500 text-white w-4 h-4 rounded-full flex items-center justify-center">
              {cart?.item_count}
            </span>
          )}
        </button>
      </div>

      <div className="flex-1 flex overflow-hidden relative">
        {/* Desktop left sidebar */}
        <div className="hidden lg:block h-full">
          <Sidebar
            user={user}
            activeTab={activeTab}
            onSelectTab={setActiveTab}
            conversations={conversations}
            activeConversationId={activeConvId}
            onSelectConversation={handleSelectConversation}
            onNewConversation={handleNewConversation}
            onDeleteConversation={handleDeleteConversation}
            onLogout={handleLogout}
            orderCount={orders.filter((o) => !["DELIVERED", "CANCELLED"].includes(o.status)).length}
          />
        </div>

        {/* Mobile left drawer */}
        {leftOpen && (
          <div className="fixed inset-0 z-40 lg:hidden flex">
            <div className="relative z-50 h-full">
              <button
                onClick={() => setLeftOpen(false)}
                className="absolute top-3 -right-10 p-1.5 bg-white rounded-full shadow"
              >
                <X className="w-4 h-4" />
              </button>
              <Sidebar
                user={user}
                activeTab={activeTab}
                onSelectTab={(t) => {
                  setActiveTab(t);
                  setLeftOpen(false);
                }}
                conversations={conversations}
                activeConversationId={activeConvId}
                onSelectConversation={handleSelectConversation}
                onNewConversation={handleNewConversation}
                onDeleteConversation={handleDeleteConversation}
                onLogout={handleLogout}
                orderCount={
                  orders.filter((o) => !["DELIVERED", "CANCELLED"].includes(o.status)).length
                }
              />
            </div>
            <div className="flex-1 bg-black/30" onClick={() => setLeftOpen(false)} />
          </div>
        )}

        {/* Center main pane */}
        <main className="flex-1 h-full overflow-hidden">
          {activeTab === "chat" && (
            <ChatView
              user={user}
              messages={messages}
              streaming={streaming}
              activeProvider={activeProvider}
              onSendMessage={handleSendMessage}
            />
          )}
          {activeTab === "discover" && (
            <DiscoverView user={user} onCartUpdated={setCart} />
          )}
          {activeTab === "orders" && (
            <OrdersView
              orders={orders}
              onRefresh={() => {
                api.listOrders().then(setOrders).catch(() => {});
              }}
            />
          )}
          {activeTab === "profile" && (
            <ProfileView user={user} onUpdated={setUser} />
          )}
        </main>

        {/* Desktop right live cart */}
        <div className="hidden lg:block h-full">
          <CartSidebar
            cart={cart}
            onCartUpdated={setCart}
            onOrderPlaced={(ord) => {
              setOrders((prev) => [ord, ...prev]);
              setActiveTab("orders");
            }}
          />
        </div>

        {/* Mobile right cart drawer */}
        {rightOpen && (
          <div className="fixed inset-0 z-40 lg:hidden flex justify-end">
            <div className="flex-1 bg-black/30" onClick={() => setRightOpen(false)} />
            <div className="relative z-50 h-full">
              <button
                onClick={() => setRightOpen(false)}
                className="absolute top-3 -left-10 p-1.5 bg-white rounded-full shadow"
              >
                <X className="w-4 h-4" />
              </button>
              <CartSidebar
                cart={cart}
                onCartUpdated={setCart}
                onOrderPlaced={(ord) => {
                  setOrders((prev) => [ord, ...prev]);
                  setRightOpen(false);
                  setActiveTab("orders");
                }}
              />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
