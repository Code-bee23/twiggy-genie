"use client";

import { useState } from "react";
import { Flame, ShieldCheck, Sparkles, UtensilsCrossed } from "lucide-react";
import { api, setStoredToken } from "@/lib/api";
import { ALLERGEN_OPTIONS, CITIES, type DietType, type UserProfile } from "@/lib/types";

interface AuthViewProps {
  onAuthenticated: (user: UserProfile) => void;
}

export function AuthView({ onAuthenticated }: AuthViewProps) {
  const [mode, setMode] = useState<"login" | "signup" | "guest">("login");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState<string>("Bengaluru");
  const [diet, setDiet] = useState<DietType>("veg");
  const [allergens, setAllergens] = useState<string[]>(["peanut"]);
  const [budget, setBudget] = useState<string>("500");
  const [address, setAddress] = useState("Indiranagar, Bengaluru");

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (mode === "login") {
        const res = await api.login(email, password);
        setStoredToken(res.token);
        onAuthenticated(res.user);
      } else if (mode === "signup") {
        const res = await api.signup({
          name: name || "Twiggy User",
          email,
          password,
          city,
          diet,
          allergens,
          budget: budget ? Number(budget) : null,
          delivery_address: address,
        });
        setStoredToken(res.token);
        onAuthenticated(res.user);
      } else {
        const tokRes = await api.evalGuestToken({
          city,
          diet,
          allergens,
          budget: budget ? Number(budget) : null,
        });
        setStoredToken(tokRes.token);
        const me = await api.me();
        onAuthenticated(me);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-orange-50 via-[#f8f7f5] to-amber-50 flex items-center justify-center p-4">
      <div className="w-full max-w-5xl grid md:grid-cols-2 bg-white rounded-3xl shadow-card overflow-hidden border border-stone-200/80">
        {/* Left brand panel */}
        <div className="bg-gradient-to-br from-brand-500 via-brand-600 to-orange-700 text-white p-8 md:p-10 flex flex-col justify-between">
          <div>
            <div className="inline-flex items-center gap-2.5 bg-white/15 backdrop-blur rounded-2xl px-3.5 py-2 mb-8">
              <Sparkles className="w-5 h-5" />
              <span className="font-semibold tracking-tight">Twiggy Genie</span>
            </div>
            <h1 className="text-3xl md:text-4xl font-bold leading-tight tracking-tight">
              Order food safely with natural language & MCP.
            </h1>
            <p className="mt-4 text-orange-100 text-sm md:text-base leading-relaxed">
              Every dish recommendation, cart check, allergen guardrail, and order confirmation
              flows through the authenticated Twiggy MCP Server and Commerce API.
            </p>
          </div>

          <div className="mt-10 space-y-3 text-sm text-orange-50">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-white/15">
                <UtensilsCrossed className="w-4 h-4" />
              </div>
              <span>120 restaurants &amp; 3,000 real dishes across 6 cities</span>
            </div>
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-white/15">
                <ShieldCheck className="w-4 h-4" />
              </div>
              <span>Hard server-side allergen, Jain, veg &amp; budget guardrails</span>
            </div>
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-white/15">
                <Flame className="w-4 h-4" />
              </div>
              <span>8 authenticated Streamable HTTP MCP tools at <code>/mcp</code></span>
            </div>
          </div>
        </div>

        {/* Right form panel */}
        <div className="p-8 md:p-10">
          <div className="flex gap-1 p-1 bg-stone-100 rounded-2xl mb-6">
            {(
              [
                ["login", "Sign In"],
                ["signup", "Create Account"],
                ["guest", "Quick Demo"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => {
                  setMode(key);
                  setError(null);
                }}
                className={`flex-1 py-2 text-xs md:text-sm font-medium rounded-xl transition ${
                  mode === key
                    ? "bg-white text-stone-900 shadow-sm"
                    : "text-stone-500 hover:text-stone-800"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "signup" && (
              <div>
                <label className="block text-xs font-medium text-stone-600 mb-1">Full Name</label>
                <input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Priya Sharma"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-stone-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-400"
                />
              </div>
            )}

            {mode !== "guest" && (
              <>
                <div>
                  <label className="block text-xs font-medium text-stone-600 mb-1">Email</label>
                  <input
                    required
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-stone-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-400"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-stone-600 mb-1">Password</label>
                  <input
                    required
                    type="password"
                    minLength={mode === "signup" ? 6 : 1}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-stone-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-400"
                  />
                </div>
              </>
            )}

            {(mode === "signup" || mode === "guest") && (
              <>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-stone-600 mb-1">City</label>
                    <select
                      value={city}
                      onChange={(e) => setCity(e.target.value)}
                      className="w-full px-3 py-2.5 rounded-xl border border-stone-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-400"
                    >
                      {CITIES.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-stone-600 mb-1">Diet</label>
                    <select
                      value={diet}
                      onChange={(e) => setDiet(e.target.value as DietType)}
                      className="w-full px-3 py-2.5 rounded-xl border border-stone-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-400"
                    >
                      <option value="veg">Vegetarian</option>
                      <option value="jain">Jain</option>
                      <option value="eggetarian">Eggetarian</option>
                      <option value="nonveg">Non-Veg</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-medium text-stone-600 mb-1">
                    Budget (₹, optional)
                  </label>
                  <input
                    type="number"
                    min={0}
                    value={budget}
                    onChange={(e) => setBudget(e.target.value)}
                    placeholder="500"
                    className="w-full px-3.5 py-2 rounded-xl border border-stone-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-400"
                  />
                </div>

                {mode === "signup" && (
                  <div>
                    <label className="block text-xs font-medium text-stone-600 mb-1">
                      Delivery Address
                    </label>
                    <input
                      value={address}
                      onChange={(e) => setAddress(e.target.value)}
                      placeholder="12th Main, Indiranagar"
                      className="w-full px-3.5 py-2 rounded-xl border border-stone-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-400"
                    />
                  </div>
                )}

                <div>
                  <label className="block text-xs font-medium text-stone-600 mb-1.5">
                    Blocked Allergens
                  </label>
                  <div className="flex flex-wrap gap-1.5">
                    {ALLERGEN_OPTIONS.map((a) => {
                      const active = allergens.includes(a);
                      return (
                        <button
                          key={a}
                          type="button"
                          onClick={() => toggleAllergen(a)}
                          className={`px-2.5 py-1 rounded-full text-xs font-medium border transition ${
                            active
                              ? "bg-red-50 border-red-300 text-red-700"
                              : "bg-stone-50 border-stone-200 text-stone-600 hover:bg-stone-100"
                          }`}
                        >
                          {active ? `No ${a.replace("_", " ")}` : a.replace("_", " ")}
                        </button>
                      );
                    })}
                  </div>
                </div>
              </>
            )}

            {mode === "guest" && (
              <p className="text-xs text-stone-500 bg-orange-50/70 border border-orange-200/70 rounded-xl p-2.5">
                Creates an isolated user via <code>POST /api/eval/token</code> and authenticates
                against the real backend &amp; MCP server.
              </p>
            )}

            {error && (
              <div className="text-xs text-red-700 bg-red-50 border border-red-200 rounded-xl p-3">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 px-4 rounded-xl bg-brand-500 hover:bg-brand-600 text-white font-semibold text-sm shadow-sm transition disabled:opacity-60"
            >
              {loading
                ? "Please wait..."
                : mode === "login"
                ? "Sign In to Twiggy Genie"
                : mode === "signup"
                ? "Create Account & Continue"
                : "Launch Isolated Eval Session"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
