"use client";

import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Minus,
  Plus,
  ShoppingBag,
  Trash2,
} from "lucide-react";
import type { Cart, Order, OrderPreview } from "@/lib/types";
import { api } from "@/lib/api";

interface CartSidebarProps {
  cart: Cart | null;
  onCartUpdated: (cart: Cart) => void;
  onOrderPlaced: (order: Order) => void;
}

export function CartSidebar({ cart, onCartUpdated, onOrderPlaced }: CartSidebarProps) {
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [hvConfirmed, setHvConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const items = cart?.items || [];

  const handleQty = async (itemId: string, newQty: number) => {
    setError(null);
    setSuccessMsg(null);
    setPreview(null); // Cart mutation invalidates previous confirmation
    setHvConfirmed(false);
    setBusy(true);
    try {
      const updated =
        newQty <= 0 ? await api.removeCartItem(itemId) : await api.updateCartItem(itemId, newQty);
      onCartUpdated(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to update cart");
    } finally {
      setBusy(false);
    }
  };

  const handleClear = async () => {
    setError(null);
    setSuccessMsg(null);
    setPreview(null);
    setHvConfirmed(false);
    setBusy(true);
    try {
      onCartUpdated(await api.clearCart());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to clear cart");
    } finally {
      setBusy(false);
    }
  };

  const handlePreview = async () => {
    setError(null);
    setSuccessMsg(null);
    setHvConfirmed(false);
    setBusy(true);
    try {
      const p = await api.previewOrder();
      setPreview(p);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not preview order");
    } finally {
      setBusy(false);
    }
  };

  const handlePlace = async () => {
    if (!preview) return;
    setError(null);
    setBusy(true);
    try {
      const order = await api.placeOrder(preview.confirmation_id, hvConfirmed);
      setSuccessMsg(`Order ${order.id} placed!`);
      setPreview(null);
      setHvConfirmed(false);
      onOrderPlaced(order);
      onCartUpdated(await api.getCart());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Order placement failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <aside className="flex flex-col h-full w-80 bg-white border-l border-stone-200/80 shrink-0">
      <div className="p-4 border-b border-stone-100 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <ShoppingBag className="w-4 h-4 text-brand-500" />
          <h2 className="font-semibold text-sm text-stone-900">Live Cart</h2>
          <span className="text-[11px] font-semibold bg-brand-100 text-brand-700 px-1.5 py-0.5 rounded-full">
            {cart?.item_count ?? 0}
          </span>
        </div>
        {items.length > 0 && (
          <button
            onClick={handleClear}
            disabled={busy}
            className="text-xs text-stone-400 hover:text-red-600 transition"
          >
            Clear
          </button>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {cart?.restaurant_name && items.length > 0 && (
          <div className="bg-orange-50/70 border border-orange-200/60 rounded-xl px-3 py-2 flex items-center justify-between">
            <div>
              <div className="text-xs font-semibold text-stone-800">{cart.restaurant_name}</div>
              <div className="text-[11px] text-stone-500">ID: {cart.restaurant_id}</div>
            </div>
            {cart.estimated_eta_minutes && (
              <div className="flex items-center gap-1 text-[11px] font-medium text-brand-700 bg-white px-2 py-1 rounded-lg border border-orange-200/60">
                <Clock className="w-3 h-3" />
                {cart.estimated_eta_minutes}m
              </div>
            )}
          </div>
        )}

        {items.length === 0 ? (
          <div className="text-center py-12 text-stone-400">
            <ShoppingBag className="w-10 h-10 mx-auto mb-2 opacity-30" />
            <p className="text-sm font-medium text-stone-500">Your cart is empty</p>
            <p className="text-xs mt-1">Ask Genie or add dishes from Discover.</p>
          </div>
        ) : (
          items.map((item) => (
            <div
              key={item.item_id}
              className="rounded-xl border border-stone-200/80 p-3 bg-stone-50/40"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`inline-block w-2 h-2 rounded-full shrink-0 ${
                        item.veg_type === "veg"
                          ? "bg-emerald-500"
                          : item.veg_type === "egg"
                          ? "bg-amber-500"
                          : "bg-red-500"
                      }`}
                    />
                    <span className="text-xs font-semibold text-stone-800 truncate">
                      {item.dish_name}
                    </span>
                  </div>
                  <div className="text-[11px] text-stone-500 mt-0.5">
                    ₹{item.unit_price.toFixed(0)} each
                    {item.jain_friendly ? " · Jain" : ""}
                    {item.allergens.length > 0 ? ` · ${item.allergens.join(", ")}` : ""}
                  </div>
                </div>
                <button
                  onClick={() => handleQty(item.item_id, 0)}
                  disabled={busy}
                  className="text-stone-300 hover:text-red-500 transition"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
              <div className="mt-2.5 flex items-center justify-between">
                <div className="inline-flex items-center gap-2 bg-white border border-stone-200 rounded-lg px-1.5 py-0.5">
                  <button
                    onClick={() => handleQty(item.item_id, item.quantity - 1)}
                    disabled={busy}
                    className="p-0.5 text-stone-500 hover:text-stone-900"
                  >
                    <Minus className="w-3 h-3" />
                  </button>
                  <span className="text-xs font-semibold w-4 text-center">{item.quantity}</span>
                  <button
                    onClick={() => handleQty(item.item_id, item.quantity + 1)}
                    disabled={busy}
                    className="p-0.5 text-stone-500 hover:text-stone-900"
                  >
                    <Plus className="w-3 h-3" />
                  </button>
                </div>
                <span className="text-xs font-bold text-stone-900">
                  ₹{item.line_total.toFixed(2)}
                </span>
              </div>
            </div>
          ))
        )}

        {(cart?.validation_errors?.length ?? 0) > 0 && (
          <div className="rounded-xl bg-red-50 border border-red-200 p-2.5 text-[11px] text-red-700 space-y-1">
            {cart!.validation_errors.map((err, i) => (
              <div key={i} className="flex gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                <span>{err}</span>
              </div>
            ))}
          </div>
        )}

        {(cart?.warnings?.length ?? 0) > 0 && (
          <div className="rounded-xl bg-amber-50 border border-amber-200 p-2.5 text-[11px] text-amber-800 space-y-1">
            {cart!.warnings.map((w, i) => (
              <div key={i} className="flex gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                <span>{w}</span>
              </div>
            ))}
          </div>
        )}

        {error && (
          <div className="rounded-xl bg-red-50 border border-red-200 p-2.5 text-xs text-red-700">
            {error}
          </div>
        )}

        {successMsg && (
          <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-2.5 text-xs text-emerald-700 flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{successMsg}</span>
          </div>
        )}

        {preview && (
          <div className="rounded-xl border border-brand-200 bg-brand-50/60 p-3 space-y-2 text-xs">
            <div className="font-semibold text-brand-800">Confirmation Required</div>
            <div className="text-[11px] text-stone-600 break-all">
              ID: <code className="bg-white px-1.5 py-0.5 rounded border border-brand-200">{preview.confirmation_id}</code>
            </div>
            <div className="text-[11px] text-stone-500">
              Deliver to: {preview.delivery_address}
            </div>
            {preview.requires_high_value_confirm && (
              <label className="flex items-start gap-2 bg-amber-50 border border-amber-200 p-2 rounded-lg text-[11px] text-amber-900 cursor-pointer">
                <input
                  type="checkbox"
                  checked={hvConfirmed}
                  onChange={(e) => setHvConfirmed(e.target.checked)}
                  className="mt-0.5"
                />
                <span>
                  I explicitly confirm this high-value order exceeding ₹2,000 (₹
                  {preview.total.toFixed(2)}).
                </span>
              </label>
            )}
            <button
              onClick={handlePlace}
              disabled={busy || (preview.requires_high_value_confirm && !hvConfirmed)}
              className="w-full py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs transition disabled:opacity-50"
            >
              Confirm &amp; Place Order · ₹{preview.total.toFixed(2)}
            </button>
          </div>
        )}
      </div>

      {/* Footer Totals */}
      {items.length > 0 && (
        <div className="p-4 border-t border-stone-100 bg-stone-50/60 space-y-2.5">
          <div className="space-y-1 text-xs">
            <div className="flex justify-between text-stone-500">
              <span>Subtotal</span>
              <span>₹{(cart?.subtotal ?? 0).toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-stone-500">
              <span>Delivery Fee</span>
              <span>
                {(cart?.delivery_fee ?? 0) === 0
                  ? "FREE"
                  : `₹${(cart?.delivery_fee ?? 0).toFixed(2)}`}
              </span>
            </div>
            <div className="flex justify-between text-sm font-bold text-stone-900 pt-1 border-t border-stone-200">
              <span>Total</span>
              <span>₹{(cart?.total ?? 0).toFixed(2)}</span>
            </div>
          </div>
          {!preview && (
            <button
              onClick={handlePreview}
              disabled={busy}
              className="w-full py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white font-semibold text-xs shadow-sm transition disabled:opacity-50"
            >
              Preview Order &amp; Get Confirmation ID
            </button>
          )}
        </div>
      )}
    </aside>
  );
}
