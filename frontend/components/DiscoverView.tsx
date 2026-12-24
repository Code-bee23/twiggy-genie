"use client";

import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  Clock,
  Flame,
  Plus,
  Search,
  Star,
} from "lucide-react";
import { api } from "@/lib/api";
import { CITIES, CUISINES, type Cart, type MenuResponse, type Restaurant, type UserProfile } from "@/lib/types";

interface DiscoverViewProps {
  user: UserProfile;
  onCartUpdated: (cart: Cart) => void;
}

export function DiscoverView({ user, onCartUpdated }: DiscoverViewProps) {
  const [city, setCity] = useState(user.city);
  const [cuisine, setCuisine] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [maxEta, setMaxEta] = useState("");
  const [query, setQuery] = useState("");
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeMenu, setActiveMenu] = useState<MenuResponse | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.searchRestaurants({
        city,
        cuisine: cuisine || undefined,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        max_delivery_minutes: maxEta ? Number(maxEta) : undefined,
        q: query || undefined,
        open_only: true,
        limit: 40,
      });
      setRestaurants(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load restaurants");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [city, cuisine]);

  const openMenu = async (rid: string) => {
    setLoading(true);
    setError(null);
    try {
      const m = await api.getMenu(rid);
      setActiveMenu(m);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load menu");
    } finally {
      setLoading(false);
    }
  };

  const addDish = async (dishId: string, dishName: string) => {
    setError(null);
    try {
      const updated = await api.addToCart(dishId, 1);
      onCartUpdated(updated);
      setToast(`Added ${dishName} to cart`);
      setTimeout(() => setToast(null), 2200);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not add dish");
    }
  };

  return (
    <div className="h-full overflow-y-auto bg-[#f8f7f5] p-6">
      <div className="max-w-5xl mx-auto">
        {activeMenu ? (
          <div>
            <button
              onClick={() => setActiveMenu(null)}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-stone-600 hover:text-stone-900 mb-4"
            >
              <ArrowLeft className="w-3.5 h-3.5" /> Back to restaurants
            </button>

            <div className="bg-white rounded-2xl border border-stone-200/80 p-5 shadow-soft mb-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-xl font-bold text-stone-900">
                    {activeMenu.restaurant.name}{" "}
                    <span className="text-xs font-mono text-stone-400">
                      {activeMenu.restaurant.id}
                    </span>
                  </h2>
                  <p className="text-xs text-stone-500 mt-1">
                    {activeMenu.restaurant.cuisine} · {activeMenu.restaurant.city} · Hours{" "}
                    {activeMenu.restaurant.open_hours}
                  </p>
                  <p className="text-xs text-stone-500 mt-2 max-w-2xl">
                    {activeMenu.restaurant.description}
                  </p>
                </div>
                <div className="text-right space-y-1">
                  <div className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-semibold">
                    <Star className="w-3.5 h-3.5 fill-current" />
                    {activeMenu.restaurant.rating.toFixed(1)}
                  </div>
                  <div className="text-[11px] text-stone-500">
                    {activeMenu.filtered_safe_count} / {activeMenu.total_dishes} safe for your
                    profile
                  </div>
                </div>
              </div>
            </div>

            {error && (
              <div className="mb-4 rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">
                {error}
              </div>
            )}

            <div className="grid md:grid-cols-2 gap-3">
              {activeMenu.dishes.map((d) => (
                <div
                  key={d.id}
                  className={`bg-white rounded-2xl border p-4 flex flex-col justify-between transition ${
                    d.safe_for_user
                      ? "border-stone-200/80 hover:border-brand-300"
                      : "border-red-200/80 bg-red-50/30 opacity-80"
                  }`}
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-1.5">
                          <span
                            className={`w-2.5 h-2.5 rounded-full shrink-0 ${
                              d.veg_type === "veg"
                                ? "bg-emerald-500"
                                : d.veg_type === "egg"
                                ? "bg-amber-500"
                                : "bg-red-500"
                            }`}
                          />
                          <h3 className="font-semibold text-sm text-stone-900">{d.name}</h3>
                        </div>
                        <div className="text-[11px] text-stone-400 mt-0.5 font-mono">{d.id}</div>
                      </div>
                      <span className="font-bold text-sm text-stone-900">₹{d.price.toFixed(0)}</span>
                    </div>

                    <div className="flex flex-wrap gap-1.5 mt-2.5 text-[11px]">
                      {d.jain_friendly && (
                        <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                          Jain
                        </span>
                      )}
                      <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full bg-orange-50 text-orange-700">
                        <Flame className="w-3 h-3" /> Spice {d.spice_level}/5
                      </span>
                      <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full bg-stone-100 text-stone-600">
                        <Clock className="w-3 h-3" /> {d.delivery_eta_minutes ?? d.prep_minutes}m
                      </span>
                      {d.allergens.map((a) => (
                        <span
                          key={a}
                          className="px-2 py-0.5 rounded-full bg-stone-100 text-stone-500"
                        >
                          {a}
                        </span>
                      ))}
                    </div>

                    {!d.safe_for_user && d.safety_warnings.length > 0 && (
                      <div className="mt-2 flex items-start gap-1 text-[11px] text-red-700">
                        <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                        <span>{d.safety_warnings[0]}</span>
                      </div>
                    )}
                  </div>

                  <button
                    onClick={() => addDish(d.id, d.name)}
                    disabled={!d.safe_for_user || !activeMenu.restaurant.is_open}
                    className="mt-3 w-full py-2 rounded-xl text-xs font-semibold flex items-center justify-center gap-1 transition disabled:opacity-40 disabled:cursor-not-allowed bg-brand-500 hover:bg-brand-600 text-white"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    {d.safe_for_user ? "Add to Cart" : "Blocked by Safety Profile"}
                  </button>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div>
            <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
              <div>
                <h1 className="text-xl font-bold text-stone-900">Discover Restaurants</h1>
                <p className="text-xs text-stone-500">
                  Filtered automatically for your diet ({user.diet}) and allergens (
                  {user.allergens.join(", ") || "none"}).
                </p>
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-stone-200/80 p-3.5 shadow-soft mb-5 grid sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
              <div className="relative lg:col-span-2">
                <Search className="w-4 h-4 text-stone-400 absolute left-3 top-2.5" />
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && load()}
                  placeholder="Search dish or restaurant..."
                  className="w-full pl-9 pr-3 py-2 rounded-xl border border-stone-200 text-xs focus:outline-none focus:ring-2 focus:ring-brand-400"
                />
              </div>
              <select
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="px-3 py-2 rounded-xl border border-stone-200 text-xs bg-white"
              >
                {CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <select
                value={cuisine}
                onChange={(e) => setCuisine(e.target.value)}
                className="px-3 py-2 rounded-xl border border-stone-200 text-xs bg-white"
              >
                <option value="">All Cuisines</option>
                {CUISINES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <div className="flex gap-1.5">
                <input
                  type="number"
                  value={maxPrice}
                  onChange={(e) => setMaxPrice(e.target.value)}
                  placeholder="Max ₹"
                  className="w-1/2 px-2 py-2 rounded-xl border border-stone-200 text-xs"
                />
                <input
                  type="number"
                  value={maxEta}
                  onChange={(e) => setMaxEta(e.target.value)}
                  placeholder="ETA m"
                  className="w-1/2 px-2 py-2 rounded-xl border border-stone-200 text-xs"
                />
              </div>
            </div>

            <div className="flex justify-end mb-4">
              <button
                onClick={load}
                className="px-4 py-1.5 rounded-xl bg-stone-900 text-white text-xs font-medium hover:bg-stone-800 transition"
              >
                Apply Filters
              </button>
            </div>

            {error && (
              <div className="mb-4 rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-700">
                {error}
              </div>
            )}

            {loading ? (
              <div className="text-center py-12 text-sm text-stone-500">Loading restaurants...</div>
            ) : restaurants.length === 0 ? (
              <div className="text-center py-12 text-sm text-stone-500">
                No open restaurants match these filters and your safety profile.
              </div>
            ) : (
              <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
                {restaurants.map((r) => (
                  <div
                    key={r.id}
                    onClick={() => openMenu(r.id)}
                    className="bg-white rounded-2xl border border-stone-200/80 p-4 shadow-soft hover:shadow-card hover:border-brand-300 cursor-pointer transition flex flex-col justify-between"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <h3 className="font-semibold text-sm text-stone-900">{r.name}</h3>
                          <p className="text-[11px] text-stone-500">
                            {r.cuisine} · {r.city}
                          </p>
                        </div>
                        <span className="inline-flex items-center gap-1 text-xs font-semibold bg-emerald-50 text-emerald-700 px-2 py-0.5 rounded-full">
                          <Star className="w-3 h-3 fill-current" />
                          {r.rating.toFixed(1)}
                        </span>
                      </div>
                      <div className="mt-3 flex items-center gap-3 text-[11px] text-stone-500">
                        <span className="inline-flex items-center gap-1">
                          <Clock className="w-3 h-3 text-brand-500" />
                          {r.min_delivery_eta_minutes ? `${r.min_delivery_eta_minutes} min` : r.open_hours}
                        </span>
                        {r.distance_km !== null && r.distance_km !== undefined && (
                          <span>{r.distance_km} km away</span>
                        )}
                        <span className="ml-auto font-mono text-stone-400">{r.id}</span>
                      </div>
                    </div>

                    {r.matching_dishes && r.matching_dishes.length > 0 && (
                      <div className="mt-3 pt-2.5 border-t border-stone-100 text-[11px] text-stone-600">
                        {r.matching_dishes.length} safe dish(es) · from ₹
                        {Math.min(...r.matching_dishes.map((d) => d.price)).toFixed(0)}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {toast && (
        <div className="fixed bottom-6 left-1/2 -translate-x-1/2 bg-stone-900 text-white text-xs font-medium px-4 py-2 rounded-full shadow-lg z-50">
          {toast}
        </div>
      )}
    </div>
  );
}
