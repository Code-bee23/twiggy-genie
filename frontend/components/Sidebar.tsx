"use client";

import {
  Compass,
  LogOut,
  MessageSquare,
  Package,
  Plus,
  Sparkles,
  Trash2,
  User,
} from "lucide-react";
import type { ConversationSummary, UserProfile } from "@/lib/types";

export type NavTab = "chat" | "discover" | "orders" | "profile";

interface SidebarProps {
  user: UserProfile;
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  onSelectConversation: (id: string) => void;
  onNewConversation: () => void;
  onDeleteConversation: (id: string) => void;
  onLogout: () => void;
  orderCount: number;
}

export function Sidebar({
  user,
  activeTab,
  onSelectTab,
  conversations,
  activeConversationId,
  onSelectConversation,
  onNewConversation,
  onDeleteConversation,
  onLogout,
  orderCount,
}: SidebarProps) {
  const navItems: Array<{ id: NavTab; label: string; icon: React.ReactNode; badge?: number }> = [
    { id: "chat", label: "Genie Chat", icon: <MessageSquare className="w-4 h-4" /> },
    { id: "discover", label: "Discover", icon: <Compass className="w-4 h-4" /> },
    {
      id: "orders",
      label: "My Orders",
      icon: <Package className="w-4 h-4" />,
      badge: orderCount || undefined,
    },
    { id: "profile", label: "Profile & Safety", icon: <User className="w-4 h-4" /> },
  ];

  return (
    <aside className="flex flex-col h-full w-64 bg-white border-r border-stone-200/80 shrink-0">
      {/* Brand */}
      <div className="p-4 border-b border-stone-100">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-brand-500 to-orange-600 text-white flex items-center justify-center shadow-sm">
            <Sparkles className="w-5 h-5" />
          </div>
          <div>
            <div className="font-bold text-stone-900 text-sm tracking-tight">Twiggy Genie</div>
            <div className="text-[11px] text-stone-500">AI Food Ordering · MCP</div>
          </div>
        </div>

        <button
          onClick={() => {
            onNewConversation();
            onSelectTab("chat");
          }}
          className="mt-3.5 w-full flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-brand-50 hover:bg-brand-100 text-brand-700 font-medium text-xs transition border border-brand-200/70"
        >
          <Plus className="w-3.5 h-3.5" />
          New Conversation
        </button>
      </div>

      {/* Nav */}
      <nav className="p-2.5 space-y-0.5">
        {navItems.map((item) => {
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onSelectTab(item.id)}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-sm font-medium transition ${
                active
                  ? "bg-stone-900 text-white shadow-sm"
                  : "text-stone-600 hover:bg-stone-100 hover:text-stone-900"
              }`}
            >
              <span className="flex items-center gap-2.5">
                {item.icon}
                {item.label}
              </span>
              {item.badge !== undefined && (
                <span
                  className={`text-[11px] px-1.5 py-0.5 rounded-full font-semibold ${
                    active ? "bg-brand-500 text-white" : "bg-brand-100 text-brand-700"
                  }`}
                >
                  {item.badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* History */}
      <div className="flex-1 overflow-y-auto px-2.5 pt-2 pb-4">
        <div className="px-2 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-stone-400">
          Conversations
        </div>
        {conversations.length === 0 ? (
          <p className="px-2 text-xs text-stone-400">No chats yet.</p>
        ) : (
          <div className="space-y-0.5">
            {conversations.map((c) => {
              const selected = activeTab === "chat" && activeConversationId === c.id;
              return (
                <div
                  key={c.id}
                  className={`group flex items-center justify-between gap-1 px-2.5 py-2 rounded-xl cursor-pointer transition text-xs ${
                    selected
                      ? "bg-brand-50 text-brand-800 font-medium"
                      : "text-stone-600 hover:bg-stone-100"
                  }`}
                  onClick={() => {
                    onSelectConversation(c.id);
                    onSelectTab("chat");
                  }}
                >
                  <span className="truncate">{c.title}</span>
                  <button
                    title="Delete chat"
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteConversation(c.id);
                    }}
                    className="opacity-0 group-hover:opacity-100 text-stone-400 hover:text-red-500 p-0.5 transition"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* User Footer */}
      <div className="p-3 border-t border-stone-100 bg-stone-50/70">
        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0">
            <div className="text-xs font-semibold text-stone-800 truncate">{user.name}</div>
            <div className="text-[11px] text-stone-500 truncate">
              {user.city} · {user.diet}
              {user.allergens.length > 0 ? ` · ${user.allergens.length} blocked` : ""}
            </div>
          </div>
          <button
            onClick={onLogout}
            title="Logout"
            className="p-1.5 rounded-lg text-stone-500 hover:text-red-600 hover:bg-red-50 transition"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </aside>
  );
}
