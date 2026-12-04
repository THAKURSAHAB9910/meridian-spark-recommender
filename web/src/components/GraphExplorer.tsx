"use client";

import { useMemo, useState } from "react";
import { GitBranch, Network, Share2, Triangle, Users } from "lucide-react";
import type { BridgeCustomer, CatalogItem, CoPurchaseEdge, GraphSummary, ProductTriad } from "@/types/studio";

interface GraphExplorerProps {
  summary: GraphSummary;
  catalog: CatalogItem[];
  edges: CoPurchaseEdge[];
  triads: ProductTriad[];
  bridgeCustomers: BridgeCustomer[];
}

const CATEGORY_COLORS: Record<string, string> = {
  "Coffee & Kitchen": "#C85A32",
  "Workspace & Desk": "#2E6F5E",
  "Trail & Wellness": "#C98A2C",
  "Audio & Focus": "#4B648A",
  "Home & Living": "#8E5B75",
  "Travel & Carry": "#6D655E",
};

export default function GraphExplorer({
  summary,
  catalog,
  edges,
  triads,
  bridgeCustomers,
}: GraphExplorerProps) {
  const categories = useMemo(
    () => Array.from(new Set(catalog.map((c) => c.category))),
    [catalog]
  );

  const [selectedCategory, setSelectedCategory] = useState<string>("All");
  const [minCoPurchase, setMinCoPurchase] = useState<number>(8);
  const [selectedProductId, setSelectedProductId] = useState<string>(catalog[0]?.product_id ?? "P101");

  // Deterministic clustered radial layout around 6 category hubs
  const nodePositions = useMemo(() => {
    const width = 760;
    const height = 480;
    const cx = width / 2;
    const cy = height / 2;

    const byCat = new Map<string, CatalogItem[]>();
    for (const item of catalog) {
      const list = byCat.get(item.category) ?? [];
      list.push(item);
      byCat.set(item.category, list);
    }

    const pos = new Map<string, { x: number; y: number; item: CatalogItem }>();
    categories.forEach((cat, catIdx) => {
      const clusterAngle = (catIdx / categories.length) * Math.PI * 2 - Math.PI / 2;
      const hubX = cx + Math.cos(clusterAngle) * 150;
      const hubY = cy + Math.sin(clusterAngle) * 125;
      const items = byCat.get(cat) ?? [];
      items.forEach((item, idx) => {
        const localAngle = clusterAngle + ((idx - (items.length - 1) / 2) * 0.62);
        const radius = 58 + (idx % 2) * 32;
        pos.set(item.product_id, {
          x: Math.max(42, Math.min(width - 42, hubX + Math.cos(localAngle) * radius)),
          y: Math.max(36, Math.min(height - 36, hubY + Math.sin(localAngle) * radius)),
          item,
        });
      });
    });
    return pos;
  }, [catalog, categories]);

  const visibleEdges = useMemo(() => {
    return edges.filter((e) => {
      if (e.co_purchase_count < minCoPurchase) return false;
      if (selectedCategory === "All") return true;
      return e.source_category === selectedCategory || e.target_category === selectedCategory;
    });
  }, [edges, minCoPurchase, selectedCategory]);

  const selectedProduct =
    catalog.find((c) => c.product_id === selectedProductId) ?? catalog[0];

  const selectedNeighbors = useMemo(() => {
    if (!selectedProduct) return [];
    return edges
      .filter((e) => e.source === selectedProduct.product_id || e.target === selectedProduct.product_id)
      .sort((a, b) => b.co_purchase_count - a.co_purchase_count)
      .slice(0, 7);
  }, [edges, selectedProduct]);

  return (
    <div className="space-y-6">
      {/* Top GraphX Telemetry Strip */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="paper-card p-4">
          <div className="text-xs text-ink-500">Bipartite Vertices</div>
          <div className="mt-1 font-mono text-2xl font-bold text-ink-900">
            {summary.bipartite_vertices}
          </div>
          <div className="text-[11px] text-ink-400">
            {summary.bipartite_edges.toLocaleString()} interaction edges
          </div>
        </div>
        <div className="paper-card p-4">
          <div className="text-xs text-ink-500">Co-Purchase Edges</div>
          <div className="mt-1 font-mono text-2xl font-bold text-terracotta-600">
            {summary.copurchase_edges}
          </div>
          <div className="text-[11px] text-ink-400">
            {summary.cross_category_bridges} cross-category bridges
          </div>
        </div>
        <div className="paper-card p-4">
          <div className="text-xs text-ink-500">Bundle Triangle Motifs</div>
          <div className="mt-1 font-mono text-2xl font-bold text-sage-600">
            {summary.triangle_motifs_found}
          </div>
          <div className="text-[11px] text-ink-400">
            {summary.connected_components} connected component
          </div>
        </div>
        <div className="paper-card p-4">
          <div className="text-xs text-ink-500">Avg Bipartite Degree</div>
          <div className="mt-1 font-mono text-2xl font-bold text-ink-900">
            {summary.avg_bipartite_degree}
          </div>
          <div className="text-[11px] text-ink-400">
            Computed in {summary.graph_runtime_sec}s
          </div>
        </div>
      </div>

      {/* Main Interactive Graph Canvas + Node Inspector */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="paper-card p-5 lg:col-span-8">
          <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="flex items-center gap-2">
                <Network className="h-4 w-4 text-terracotta-500" />
                <h2 className="font-serif text-lg font-semibold text-ink-900">
                  GraphX Product Co-Purchase Projection
                </h2>
              </div>
              <p className="text-xs text-ink-500">
                Click any product node to inspect PageRank centrality, triangles, and lift edges
              </p>
            </div>
            <div className="flex items-center gap-2 rounded-xl bg-sand-50 px-3 py-1.5 text-xs">
              <span className="text-ink-500">Min co-buys:</span>
              <input
                type="range"
                min={3}
                max={20}
                value={minCoPurchase}
                onChange={(e) => setMinCoPurchase(Number(e.target.value))}
                className="w-24 accent-terracotta-500"
              />
              <span className="font-mono font-semibold text-ink-900">{minCoPurchase}+</span>
            </div>
          </div>

          {/* Category Filter Pills */}
          <div className="mb-3 flex flex-wrap gap-1.5">
            <button
              onClick={() => setSelectedCategory("All")}
              className={`rounded-full px-2.5 py-1 text-xs font-medium ${
                selectedCategory === "All"
                  ? "bg-ink-900 text-white"
                  : "bg-sand-100 text-ink-700 hover:bg-sand-200"
              }`}
            >
              All Categories
            </button>
            {categories.map((cat) => (
              <button
                key={cat}
                onClick={() => setSelectedCategory(cat)}
                className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${
                  selectedCategory === cat
                    ? "bg-ink-900 text-white"
                    : "bg-sand-50 text-ink-700 ring-1 ring-sand-200 hover:bg-sand-100"
                }`}
              >
                <span
                  className="h-2 w-2 rounded-full"
                  style={{ backgroundColor: CATEGORY_COLORS[cat] ?? "#6D655E" }}
                />
                {cat}
              </button>
            ))}
          </div>

          <div className="overflow-hidden rounded-xl border border-sand-200 bg-sand-50/70">
            <svg viewBox="0 0 760 480" className="h-auto w-full">
              {/* Edges */}
              {visibleEdges.map((edge) => {
                const src = nodePositions.get(edge.source);
                const dst = nodePositions.get(edge.target);
                if (!src || !dst) return null;
                const isHighlighted =
                  edge.source === selectedProduct?.product_id ||
                  edge.target === selectedProduct?.product_id;
                return (
                  <line
                    key={`${edge.source}-${edge.target}`}
                    x1={src.x}
                    y1={src.y}
                    x2={dst.x}
                    y2={dst.y}
                    stroke={
                      isHighlighted
                        ? "#C85A32"
                        : edge.cross_category
                        ? "#C98A2C"
                        : "#9CA8A2"
                    }
                    strokeOpacity={isHighlighted ? 0.9 : 0.35}
                    strokeWidth={
                      isHighlighted
                        ? Math.min(4.5, 1.5 + edge.co_purchase_count / 10)
                        : Math.min(2.5, 0.7 + edge.co_purchase_count / 16)
                    }
                  />
                );
              })}

              {/* Nodes */}
              {Array.from(nodePositions.values()).map(({ x, y, item }) => {
                const isSelected = item.product_id === selectedProduct?.product_id;
                const dimmed =
                  selectedCategory !== "All" && item.category !== selectedCategory;
                const radius = Math.max(6, Math.min(14, 5 + item.pagerank * 4.5));
                const fill = CATEGORY_COLORS[item.category] ?? "#6D655E";
                return (
                  <g
                    key={item.product_id}
                    onClick={() => setSelectedProductId(item.product_id)}
                    className="cursor-pointer"
                    opacity={dimmed ? 0.25 : 1}
                  >
                    {isSelected && (
                      <circle
                        cx={x}
                        cy={y}
                        r={radius + 5}
                        fill="none"
                        stroke="#1A1816"
                        strokeWidth={2}
                        strokeDasharray="3 2"
                      />
                    )}
                    <circle
                      cx={x}
                      cy={y}
                      r={radius}
                      fill={fill}
                      stroke="#FAF8F5"
                      strokeWidth={1.8}
                    />
                    <text
                      x={x}
                      y={y + radius + 11}
                      textAnchor="middle"
                      fontSize="9"
                      fontWeight={isSelected ? "700" : "500"}
                      fill="#2C2825"
                    >
                      {item.product_id}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
          <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-ink-500">
            <span>Node radius scales with GraphX PageRank · Highlighted lines show selected node edges</span>
            <span>Amber lines = cross-category shopping bridges</span>
          </div>
        </div>

        {/* Right: Node Inspector */}
        <aside className="paper-card p-5 lg:col-span-4">
          {selectedProduct && (
            <>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-semibold text-terracotta-600">
                    {selectedProduct.product_id} · {selectedProduct.category}
                  </span>
                  <h3 className="mt-0.5 font-serif text-xl font-semibold text-ink-900">
                    {selectedProduct.title}
                  </h3>
                </div>
                <span className="font-mono text-base font-bold text-ink-900">
                  ${selectedProduct.price.toFixed(0)}
                </span>
              </div>

              <div className="mt-4 grid grid-cols-2 gap-2.5">
                <div className="rounded-xl bg-sand-50 p-2.5">
                  <div className="text-[11px] text-ink-500">PageRank</div>
                  <div className="font-mono text-base font-bold text-ink-900">
                    {selectedProduct.pagerank.toFixed(3)}
                  </div>
                </div>
                <div className="rounded-xl bg-sand-50 p-2.5">
                  <div className="text-[11px] text-ink-500">Bipartite Degree</div>
                  <div className="font-mono text-base font-bold text-ink-900">
                    {selectedProduct.bipartite_degree} buyers
                  </div>
                </div>
                <div className="rounded-xl bg-sand-50 p-2.5">
                  <div className="text-[11px] text-ink-500">Co-Purchase Links</div>
                  <div className="font-mono text-base font-bold text-ink-900">
                    {selectedProduct.copurchase_degree} SKUs
                  </div>
                </div>
                <div className="rounded-xl bg-sand-50 p-2.5">
                  <div className="text-[11px] text-ink-500">Triangle Motifs</div>
                  <div className="font-mono text-base font-bold text-sage-600">
                    {selectedProduct.triangle_count} triads
                  </div>
                </div>
              </div>

              <div className="mt-5">
                <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-ink-500">
                  <Share2 className="h-3.5 w-3.5 text-terracotta-500" />
                  Strongest Co-Purchased Items
                </div>
                <div className="space-y-2">
                  {selectedNeighbors.map((edge) => {
                    const isSrc = edge.source === selectedProduct.product_id;
                    const neighborTitle = isSrc ? edge.target_title : edge.source_title;
                    const neighborId = isSrc ? edge.target : edge.source;
                    return (
                      <button
                        key={`${edge.source}-${edge.target}`}
                        onClick={() => setSelectedProductId(neighborId)}
                        className="flex w-full items-center justify-between rounded-xl border border-sand-200 bg-white px-3 py-2 text-left hover:border-terracotta-500/50"
                      >
                        <div className="min-w-0 pr-2">
                          <div className="truncate text-xs font-semibold text-ink-900">
                            {neighborTitle}
                          </div>
                          <div className="text-[10px] text-ink-500">
                            Lift {edge.lift.toFixed(2)}x · Conf {(edge.confidence * 100).toFixed(0)}%
                          </div>
                        </div>
                        <span className="shrink-0 rounded-full bg-terracotta-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-terracotta-700">
                          {edge.co_purchase_count}x
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            </>
          )}
        </aside>
      </div>

      {/* Bottom: Frequent Triads & Bridge Customers */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="paper-card p-5">
          <div className="mb-3 flex items-center gap-2">
            <Triangle className="h-4 w-4 text-sage-600" />
            <h3 className="font-serif text-lg font-semibold text-ink-900">
              Top 3-Product Purchasing Triads (Triangle Count)
            </h3>
          </div>
          <div className="space-y-2.5">
            {triads.slice(0, 6).map((triad, idx) => (
              <div
                key={triad.product_ids.join("-")}
                className="flex items-center justify-between rounded-xl border border-sand-200 bg-sand-50/50 px-3.5 py-2.5"
              >
                <div>
                  <div className="text-xs font-semibold text-ink-900">
                    #{idx + 1} · {triad.products.join("  +  ")}
                  </div>
                  <div className="mt-0.5 text-[11px] text-ink-500">
                    Categories: {triad.categories.join(", ")}
                  </div>
                </div>
                <span className="ml-3 shrink-0 rounded-full bg-sage-50 px-2.5 py-1 font-mono text-xs font-semibold text-sage-600">
                  {triad.combined_copurchases} links
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="paper-card p-5">
          <div className="mb-3 flex items-center gap-2">
            <Users className="h-4 w-4 text-terracotta-500" />
            <h3 className="font-serif text-lg font-semibold text-ink-900">
              High-Centrality Bridge Shoppers (PageRank)
            </h3>
          </div>
          <div className="space-y-2.5">
            {bridgeCustomers.slice(0, 6).map((cust) => (
              <div
                key={cust.customer_id}
                className="flex items-center justify-between rounded-xl border border-sand-200 bg-sand-50/50 px-3.5 py-2.5"
              >
                <div>
                  <div className="text-xs font-semibold text-ink-900">
                    {cust.full_name}{" "}
                    <span className="font-normal text-ink-500">
                      ({cust.persona_segment} · {cust.city})
                    </span>
                  </div>
                  <div className="mt-0.5 flex items-center gap-2 text-[11px] text-ink-500">
                    <span>{cust.bipartite_degree} items connected</span>
                    <span>·</span>
                    <span>{cust.category_bridge_span} categories bridged</span>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full bg-terracotta-50 px-2.5 py-1 font-mono text-xs font-semibold text-terracotta-700">
                  <GitBranch className="h-3 w-3" /> {cust.pagerank.toFixed(3)}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
