"use client";

import { useMemo, useState } from "react";
import { Award, MapPin, PackageCheck, Sparkles, Star, TrendingUp, UserCheck } from "lucide-react";
import type { ShopperProfile } from "@/types/studio";

interface ShopperLensProps {
  shoppers: ShopperProfile[];
}

export default function ShopperLens({ shoppers }: ShopperLensProps) {
  const personas = useMemo(
    () => ["All Personas", ...Array.from(new Set(shoppers.map((s) => s.persona_segment)))],
    [shoppers]
  );

  const [selectedPersona, setSelectedPersona] = useState("All Personas");
  const [selectedId, setSelectedId] = useState(shoppers[0]?.customer_id ?? "");

  const filteredShoppers = useMemo(() => {
    if (selectedPersona === "All Personas") return shoppers;
    return shoppers.filter((s) => s.persona_segment === selectedPersona);
  }, [shoppers, selectedPersona]);

  const activeShopper =
    filteredShoppers.find((s) => s.customer_id === selectedId) ?? filteredShoppers[0] ?? shoppers[0];

  if (!activeShopper) return null;

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Left Directory */}
      <aside className="paper-card p-4 lg:col-span-4">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h2 className="font-serif text-lg font-semibold text-ink-900">Shopper Profiles</h2>
            <p className="text-xs text-ink-500">Pick a real customer to inspect their taste graph</p>
          </div>
          <span className="rounded-full bg-sand-100 px-2.5 py-1 font-mono text-xs text-ink-700">
            {filteredShoppers.length}
          </span>
        </div>

        <div className="mb-3 flex flex-wrap gap-1.5">
          {personas.map((persona) => (
            <button
              key={persona}
              onClick={() => setSelectedPersona(persona)}
              className={`rounded-full px-2.5 py-1 text-xs font-medium transition ${
                selectedPersona === persona
                  ? "bg-ink-900 text-white"
                  : "bg-sand-100 text-ink-700 hover:bg-sand-200"
              }`}
            >
              {persona}
            </button>
          ))}
        </div>

        <div className="max-h-[560px] space-y-2 overflow-y-auto pr-1">
          {filteredShoppers.map((shopper) => {
            const selected = shopper.customer_id === activeShopper.customer_id;
            return (
              <button
                key={shopper.customer_id}
                onClick={() => setSelectedId(shopper.customer_id)}
                className={`w-full rounded-xl border p-3 text-left transition ${
                  selected
                    ? "border-terracotta-500 bg-terracotta-50/70 shadow-sm"
                    : "border-sand-200 bg-white hover:border-sand-300 hover:bg-sand-50"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-semibold text-ink-900">{shopper.full_name}</div>
                    <div className="text-xs text-ink-500">
                      {shopper.persona_segment} · {shopper.city}
                    </div>
                  </div>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                      shopper.rfm_tier === "Champion"
                        ? "bg-sage-50 text-sage-600 ring-1 ring-sage-100"
                        : shopper.rfm_tier === "Loyal"
                        ? "bg-ochre-50 text-amber-800 ring-1 ring-amber-200"
                        : "bg-sand-100 text-ink-700"
                    }`}
                  >
                    {shopper.rfm_tier}
                  </span>
                </div>
                <div className="mt-2 flex items-center justify-between font-mono text-[11px] text-ink-500">
                  <span>{shopper.frequency} orders</span>
                  <span>${shopper.monetary.toFixed(0)} spend</span>
                  <span>PR {shopper.pagerank.toFixed(2)}</span>
                </div>
              </button>
            );
          })}
        </div>
      </aside>

      {/* Right Detail & Explainable Recommendations */}
      <section className="space-y-6 lg:col-span-8">
        {/* Customer Narrative Header */}
        <div className="paper-card p-6">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-md bg-sand-100 px-2 py-0.5 font-mono text-xs text-ink-700">
                  {activeShopper.customer_id}
                </span>
                <span className="rounded-full bg-terracotta-50 px-2.5 py-0.5 text-xs font-medium text-terracotta-700">
                  {activeShopper.persona_segment}
                </span>
                <span className="inline-flex items-center gap-1 text-xs text-ink-500">
                  <MapPin className="h-3.5 w-3.5" /> {activeShopper.city}
                </span>
              </div>
              <h2 className="mt-2 font-serif text-2xl font-semibold text-ink-900">
                {activeShopper.full_name}
              </h2>
              <p className="mt-1 text-sm text-ink-500">
                {activeShopper.loyalty_tier} member · Connected to {activeShopper.bipartite_degree} items across{" "}
                {activeShopper.category_bridge_span} lifestyle categories
              </p>
            </div>

            <div className="flex items-center gap-3 rounded-xl border border-sage-100 bg-sage-50/70 px-4 py-3">
              <TrendingUp className="h-5 w-5 text-sage-600" />
              <div>
                <div className="text-[11px] font-medium uppercase tracking-wide text-sage-600">
                  GBT Purchase Propensity
                </div>
                <div className="font-mono text-xl font-bold text-ink-900">
                  {Math.round(activeShopper.purchase_propensity * 100)}%
                </div>
              </div>
            </div>
          </div>

          <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-xl bg-sand-50 p-3">
              <div className="text-xs text-ink-500">Total Spend</div>
              <div className="mt-0.5 font-mono text-lg font-semibold text-ink-900">
                ${activeShopper.monetary.toFixed(2)}
              </div>
            </div>
            <div className="rounded-xl bg-sand-50 p-3">
              <div className="text-xs text-ink-500">Avg Basket</div>
              <div className="mt-0.5 font-mono text-lg font-semibold text-ink-900">
                ${activeShopper.avg_order_value.toFixed(2)}
              </div>
            </div>
            <div className="rounded-xl bg-sand-50 p-3">
              <div className="text-xs text-ink-500">Last Active</div>
              <div className="mt-0.5 font-mono text-lg font-semibold text-ink-900">
                {activeShopper.recency_days}d ago
              </div>
            </div>
            <div className="rounded-xl bg-sand-50 p-3">
              <div className="text-xs text-ink-500">GraphX PageRank</div>
              <div className="mt-0.5 font-mono text-lg font-semibold text-ink-900">
                {activeShopper.pagerank.toFixed(3)}
              </div>
            </div>
          </div>
        </div>

        {/* Purchase History */}
        <div className="paper-card p-6">
          <div className="mb-3 flex items-center gap-2">
            <PackageCheck className="h-4 w-4 text-sage-600" />
            <h3 className="font-serif text-lg font-semibold text-ink-900">
              Verified Purchase History
            </h3>
          </div>
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            {activeShopper.purchase_history.map((item) => (
              <div
                key={item.product_id}
                className="flex items-center justify-between rounded-xl border border-sand-200 bg-sand-50/50 px-3.5 py-2.5"
              >
                <div>
                  <div className="text-sm font-medium text-ink-900">{item.title}</div>
                  <div className="text-xs text-ink-500">
                    {item.category} · {item.units}x · {item.last_bought}
                  </div>
                </div>
                <div className="font-mono text-sm font-semibold text-ink-700">
                  ${item.spend.toFixed(0)}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Personalized Hybrid Recommendations */}
        <div className="paper-card p-6">
          <div className="mb-4 flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-terracotta-500" />
              <h3 className="font-serif text-lg font-semibold text-ink-900">
                Explainable Next-Best Recommendations
              </h3>
            </div>
            <span className="text-xs text-ink-500">
              Blends 50% Spark ALS + 30% GraphX Co-Purchase + 20% GBT Propensity
            </span>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {activeShopper.recommendations.map((rec, idx) => (
              <div
                key={rec.product_id}
                className="flex flex-col justify-between rounded-xl border border-sand-200 bg-white p-4 transition hover:border-terracotta-500/50 hover:shadow-sm"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="font-mono text-[11px] font-semibold text-terracotta-600">
                        RANK #{idx + 1} · {rec.category}
                      </span>
                      <h4 className="mt-0.5 text-base font-semibold text-ink-900">{rec.title}</h4>
                    </div>
                    <div className="text-right">
                      <div className="font-mono text-sm font-bold text-ink-900">
                        ${rec.price.toFixed(0)}
                      </div>
                      <div className="inline-flex items-center gap-0.5 text-xs text-amber-700">
                        <Star className="h-3 w-3 fill-amber-500 text-amber-500" />
                        {rec.avg_rating}
                      </div>
                    </div>
                  </div>

                  <p className="mt-2.5 rounded-lg bg-sand-50 p-2.5 text-xs leading-relaxed text-ink-700">
                    {rec.reason}
                  </p>

                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {rec.signals.map((sig) => (
                      <span
                        key={sig}
                        className="inline-flex items-center gap-1 rounded-full bg-sage-50 px-2 py-0.5 text-[11px] font-medium text-sage-600"
                      >
                        <UserCheck className="h-3 w-3" /> {sig}
                      </span>
                    ))}
                  </div>
                </div>

                {/* Score Decomposition Bar */}
                <div className="mt-4 border-t border-sand-100 pt-3">
                  <div className="mb-1 flex items-center justify-between text-[11px]">
                    <span className="font-medium text-ink-500">Hybrid Confidence</span>
                    <span className="font-mono font-bold text-ink-900">
                      {(rec.hybrid_score * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div className="flex h-2 w-full overflow-hidden rounded-full bg-sand-100">
                    <div
                      style={{ width: `${Math.round(rec.als_component * 50)}%` }}
                      className="bg-terracotta-500"
                      title={`ALS Latent: ${rec.als_component}`}
                    />
                    <div
                      style={{ width: `${Math.round(rec.graph_component * 30)}%` }}
                      className="bg-sage-500"
                      title={`GraphX Co-Purchase: ${rec.graph_component}`}
                    />
                    <div
                      style={{ width: `${Math.round(rec.propensity_component * 20)}%` }}
                      className="bg-amber-500"
                      title={`GBT Propensity: ${rec.propensity_component}`}
                    />
                  </div>
                  <div className="mt-1.5 flex justify-between font-mono text-[10px] text-ink-400">
                    <span>ALS {(rec.als_component * 100).toFixed(0)}%</span>
                    <span>GraphX {(rec.graph_component * 100).toFixed(0)}%</span>
                    <span>GBT {(rec.propensity_component * 100).toFixed(0)}%</span>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="mt-4 flex items-center gap-2 rounded-xl bg-sand-50 px-3.5 py-2.5 text-xs text-ink-500">
            <Award className="h-4 w-4 shrink-0 text-terracotta-500" />
            Recommendations exclude items already purchased by {activeShopper.full_name} and are re-ranked
            with GraphX co-purchase lift.
          </div>
        </div>
      </section>
    </div>
  );
}
