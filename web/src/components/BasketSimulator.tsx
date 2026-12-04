"use client";

import { useEffect, useState } from "react";
import { Plus, RefreshCw, ShoppingBag, SlidersHorizontal, Sparkles, Trash2 } from "lucide-react";
import type { CatalogItem, RecommendationItem } from "@/types/studio";

interface BasketSimulatorProps {
  catalog: CatalogItem[];
}

const PRESETS = [
  { label: "Morning Pour-Over", ids: ["P101", "P106"] },
  { label: "Remote Desk Build", ids: ["P201", "P202"] },
  { label: "Weekend Trail Pack", ids: ["P301", "P302", "P304"] },
];

export default function BasketSimulator({ catalog }: BasketSimulatorProps) {
  const [basketIds, setBasketIds] = useState<string[]>(["P101", "P106"]);
  const [alsWeight, setAlsWeight] = useState(0.55);
  const [categoryFilter, setCategoryFilter] = useState("All");
  const [recs, setRecs] = useState<RecommendationItem[]>([]);
  const [loading, setLoading] = useState(false);

  const categories = ["All", ...Array.from(new Set(catalog.map((c) => c.category)))];

  useEffect(() => {
    let active = true;
    setLoading(true);
    fetch("/api/simulate-basket", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ productIds: basketIds, alsWeight }),
    })
      .then((res) => res.json())
      .then((data) => {
        if (active && Array.isArray(data.recommendations)) {
          setRecs(data.recommendations);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [basketIds, alsWeight]);

  const basketItems = catalog.filter((item) => basketIds.includes(item.product_id));
  const filteredCatalog =
    categoryFilter === "All"
      ? catalog
      : catalog.filter((item) => item.category === categoryFilter);

  const toggleItem = (id: string) => {
    setBasketIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Left: Catalog Picker */}
      <div className="paper-card p-5 lg:col-span-6">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-serif text-lg font-semibold text-ink-900">
              Build a Cold-Start Basket
            </h2>
            <p className="text-xs text-ink-500">
              Select 1–4 items to query live Spark ALS embeddings + GraphX neighbors
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {PRESETS.map((preset) => (
              <button
                key={preset.label}
                onClick={() => setBasketIds(preset.ids)}
                className="rounded-full bg-sand-100 px-2.5 py-1 text-[11px] font-medium text-ink-700 hover:bg-sand-200"
              >
                {preset.label}
              </button>
            ))}
          </div>
        </div>

        <div className="mb-3 flex flex-wrap gap-1.5">
          {categories.map((cat) => (
            <button
              key={cat}
              onClick={() => setCategoryFilter(cat)}
              className={`rounded-full px-2.5 py-1 text-xs font-medium transition ${
                categoryFilter === cat
                  ? "bg-ink-900 text-white"
                  : "bg-sand-50 text-ink-600 ring-1 ring-sand-200 hover:bg-sand-100"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        <div className="grid max-h-[500px] grid-cols-1 gap-2 overflow-y-auto pr-1 sm:grid-cols-2">
          {filteredCatalog.map((item) => {
            const inBasket = basketIds.includes(item.product_id);
            return (
              <button
                key={item.product_id}
                onClick={() => toggleItem(item.product_id)}
                className={`flex items-center justify-between rounded-xl border p-3 text-left transition ${
                  inBasket
                    ? "border-terracotta-500 bg-terracotta-50/70"
                    : "border-sand-200 bg-white hover:border-sand-300 hover:bg-sand-50"
                }`}
              >
                <div className="min-w-0 pr-2">
                  <div className="truncate text-sm font-medium text-ink-900">{item.title}</div>
                  <div className="text-[11px] text-ink-500">
                    {item.category} · ${item.price.toFixed(0)}
                  </div>
                </div>
                <span
                  className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full ${
                    inBasket ? "bg-terracotta-500 text-white" : "bg-sand-100 text-ink-700"
                  }`}
                >
                  {inBasket ? <Trash2 className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Right: Active Basket & Live API Output */}
      <div className="space-y-5 lg:col-span-6">
        <div className="paper-card p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ShoppingBag className="h-4 w-4 text-terracotta-500" />
              <h3 className="font-serif text-lg font-semibold text-ink-900">
                Active Session Basket ({basketItems.length})
              </h3>
            </div>
            {basketItems.length > 0 && (
              <button
                onClick={() => setBasketIds([])}
                className="text-xs font-medium text-ink-500 hover:text-terracotta-600"
              >
                Clear basket
              </button>
            )}
          </div>

          <div className="mt-3 flex flex-wrap gap-2">
            {basketItems.length === 0 ? (
              <p className="text-xs text-ink-500">
                Empty basket — showing top GraphX PageRank catalog anchors.
              </p>
            ) : (
              basketItems.map((item) => (
                <span
                  key={item.product_id}
                  className="inline-flex items-center gap-2 rounded-full border border-terracotta-100 bg-terracotta-50 px-3 py-1 text-xs font-medium text-terracotta-700"
                >
                  {item.title}
                  <button onClick={() => toggleItem(item.product_id)} className="hover:text-ink-900">
                    ×
                  </button>
                </span>
              ))
            )}
          </div>

          {/* Blending Slider */}
          <div className="mt-4 rounded-xl bg-sand-50 p-3.5">
            <div className="mb-1.5 flex items-center justify-between text-xs">
              <span className="inline-flex items-center gap-1.5 font-medium text-ink-700">
                <SlidersHorizontal className="h-3.5 w-3.5 text-terracotta-500" />
                Scoring Balance
              </span>
              <span className="font-mono text-ink-700">
                ALS {Math.round(alsWeight * 100)}% / GraphX {Math.round((1 - alsWeight) * 100)}%
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={alsWeight}
              onChange={(e) => setAlsWeight(parseFloat(e.target.value))}
              className="w-full accent-terracotta-500"
            />
            <div className="mt-1 flex justify-between text-[10px] text-ink-400">
              <span>Pure GraphX Co-Purchase</span>
              <span>Balanced Hybrid</span>
              <span>Pure ALS Item Embedding</span>
            </div>
          </div>
        </div>

        <div className="paper-card p-5">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-sage-600" />
              <h3 className="font-serif text-lg font-semibold text-ink-900">
                Live API Recommendations
              </h3>
            </div>
            {loading && <RefreshCw className="h-4 w-4 animate-spin text-ink-400" />}
          </div>

          <div className="space-y-3">
            {recs.map((rec, idx) => (
              <div
                key={rec.product_id}
                className="rounded-xl border border-sand-200 bg-white p-3.5"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-mono text-[11px] font-semibold text-sage-600">
                      #{idx + 1} · {rec.category}
                    </div>
                    <div className="text-sm font-semibold text-ink-900">{rec.title}</div>
                  </div>
                  <div className="text-right">
                    <div className="font-mono text-sm font-bold text-ink-900">
                      {(rec.hybrid_score * 100).toFixed(1)}%
                    </div>
                    <div className="font-mono text-[11px] text-ink-500">${rec.price.toFixed(0)}</div>
                  </div>
                </div>
                <p className="mt-1.5 text-xs text-ink-600">{rec.reason}</p>
                <div className="mt-2 flex flex-wrap items-center gap-2 font-mono text-[10px] text-ink-500">
                  <span className="rounded bg-terracotta-50 px-1.5 py-0.5 text-terracotta-700">
                    ALS {(rec.als_component * 100).toFixed(0)}%
                  </span>
                  <span className="rounded bg-sage-50 px-1.5 py-0.5 text-sage-600">
                    GraphX {(rec.graph_component * 100).toFixed(0)}%
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
