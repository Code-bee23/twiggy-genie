"use client";

import { useState } from "react";
import { CheckCircle2, Clock, Package, RefreshCw, XCircle } from "lucide-react";
import { api } from "@/lib/api";
import type { Order } from "@/lib/types";

const STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"] as const;

interface OrdersViewProps {
  orders: Order[];
  onRefresh: () => void;
}

export function OrdersView({ orders, onRefresh }: OrdersViewProps) {
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const cancel = async (orderId: string) => {
    setBusyId(orderId);
    setError(null);
    try {
      await api.cancelOrder(orderId, "Cancelled from dashboard");
      onRefresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not cancel order");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="h-full overflow-y-auto bg-[#f8f7f5] p-6">
      <div className="max-w-4xl mx-auto">
        <div className="flex items-center justify-between mb-5">
          <div>
            <h1 className="text-xl font-bold text-stone-900">My Orders</h1>
            <p className="text-xs text-stone-500">
              Live order lifecycle simulated server-side (`PLACED → DELIVERED`).
            </p>
          </div>
          <button
            onClick={onRefresh}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-stone-200 text-xs font-medium text-stone-700 hover:bg-stone-50 transition"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>

        {error && (
          <div className="mb-4 rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">
            {error}
          </div>
        )}

        {orders.length === 0 ? (
          <div className="bg-white rounded-2xl border border-stone-200/80 p-12 text-center text-stone-400">
            <Package className="w-10 h-10 mx-auto mb-2 opacity-30" />
            <p className="text-sm font-medium text-stone-600">No orders yet</p>
            <p className="text-xs mt-1">Ask Genie to find dishes and place your first order.</p>
          </div>
        ) : (
          <div className="space-y-4">
            {orders.map((order) => {
              const cancelled = order.status === "CANCELLED";
              const stageIdx = STAGES.indexOf(order.status as (typeof STAGES)[number]);
              const canCancel =
                !cancelled && order.status !== "DELIVERED" && order.status !== "OUT_FOR_DELIVERY";

              return (
                <div
                  key={order.id}
                  className="bg-white rounded-2xl border border-stone-200/80 p-5 shadow-soft"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-bold text-sm text-stone-900">
                          {order.id}
                        </span>
                        <span
                          className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full ${
                            cancelled
                              ? "bg-red-50 text-red-700"
                              : order.status === "DELIVERED"
                              ? "bg-emerald-50 text-emerald-700"
                              : "bg-orange-50 text-brand-700"
                          }`}
                        >
                          {order.status.replaceAll("_", " ")}
                        </span>
                      </div>
                      <p className="text-xs text-stone-500 mt-1">
                        {order.restaurant_name} · {order.delivery_address}
                      </p>
                    </div>
                    <div className="text-right">
                      <div className="text-base font-bold text-stone-900">
                        ₹{order.total.toFixed(2)}
                      </div>
                      <div className="inline-flex items-center gap-1 text-[11px] text-stone-500">
                        <Clock className="w-3 h-3" /> ETA {order.eta_minutes}m
                      </div>
                    </div>
                  </div>

                  {/* Lifecycle timeline */}
                  {cancelled ? (
                    <div className="mt-4 flex items-center gap-2 text-xs text-red-700 bg-red-50 border border-red-200/70 rounded-xl px-3 py-2">
                      <XCircle className="w-4 h-4" />
                      <span>Cancelled{order.cancelled_reason ? `: ${order.cancelled_reason}` : ""}</span>
                    </div>
                  ) : (
                    <div className="mt-4 grid grid-cols-5 gap-1.5">
                      {STAGES.map((st, idx) => {
                        const done = idx <= stageIdx;
                        return (
                          <div key={st} className="text-center">
                            <div
                              className={`h-1.5 rounded-full mb-1.5 transition-all ${
                                done ? "bg-brand-500" : "bg-stone-200"
                              }`}
                            />
                            <div
                              className={`text-[10px] font-medium truncate ${
                                done ? "text-stone-900" : "text-stone-400"
                              }`}
                            >
                              {st === "OUT_FOR_DELIVERY" ? "ON WAY" : st}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {/* Items snapshot */}
                  <div className="mt-4 pt-3 border-t border-stone-100 space-y-1 text-xs">
                    {order.items.map((it) => (
                      <div key={it.id} className="flex justify-between text-stone-600">
                        <span>
                          {it.quantity}× {it.dish_name}{" "}
                          <span className="text-stone-400 font-mono text-[10px]">
                            ({it.dish_id})
                          </span>
                        </span>
                        <span className="font-medium">₹{it.line_total.toFixed(2)}</span>
                      </div>
                    ))}
                  </div>

                  {canCancel && (
                    <div className="mt-4 flex justify-end">
                      <button
                        onClick={() => cancel(order.id)}
                        disabled={busyId === order.id}
                        className="px-3 py-1.5 rounded-xl border border-red-200 text-red-600 hover:bg-red-50 text-xs font-medium transition disabled:opacity-50"
                      >
                        {busyId === order.id ? "Cancelling..." : "Cancel Order"}
                      </button>
                    </div>
                  )}

                  {order.status === "DELIVERED" && (
                    <div className="mt-3 inline-flex items-center gap-1 text-[11px] text-emerald-700 font-medium">
                      <CheckCircle2 className="w-3.5 h-3.5" /> Order delivered safely
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
