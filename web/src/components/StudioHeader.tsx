"use client";

import { Compass, GitBranch, Layers, ShoppingBag, Sparkles } from "lucide-react";

export type StudioTab = "shopper" | "simulator" | "graphx" | "lab";

interface StudioHeaderProps {
  activeTab: StudioTab;
  onTabChange: (tab: StudioTab) => void;
  sparkVersion: string;
  cleanTransactions: number;
  customerCount: number;
  productCount: number;
}

const TABS: Array<{ id: StudioTab; label: string; subtitle: string; icon: typeof Sparkles }> = [
  { id: "shopper", label: "Shopper Lens", subtitle: "Explainable picks", icon: Sparkles },
  { id: "simulator", label: "Basket Simulator", subtitle: "Live cold-start API", icon: ShoppingBag },
  { id: "graphx", label: "GraphX Explorer", subtitle: "Co-purchase network", icon: GitBranch },
  { id: "lab", label: "Spark & MLlib Lab", subtitle: "ETL, metrics & scale", icon: Layers },
];

export default function StudioHeader({
  activeTab,
  onTabChange,
  sparkVersion,
  cleanTransactions,
  customerCount,
  productCount,
}: StudioHeaderProps) {
  return (
    <header className="border-b border-sand-200 bg-white/85 backdrop-blur-md sticky top-0 z-30">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-4 py-4 md:flex-row md:items-center md:justify-between">
          <div className="flex items-start gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-terracotta-500 text-white shadow-sm">
              <Compass className="h-5 w-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="font-serif text-xl font-semibold tracking-tight text-ink-900 sm:text-2xl">
                  Meridian Goods
                </h1>
                <span className="rounded-full border border-sage-100 bg-sage-50 px-2.5 py-0.5 font-mono text-[11px] font-medium text-sage-600">
                  Spark {sparkVersion} · GraphX · MLlib
                </span>
              </div>
              <p className="mt-0.5 text-sm text-ink-500">
                Human-centered retail intelligence across {customerCount} shoppers, {productCount} curated items &{" "}
                {cleanTransactions.toLocaleString()} verified events
              </p>
            </div>
          </div>

          <nav className="flex flex-wrap gap-1.5 rounded-xl bg-sand-100 p-1">
            {TABS.map((tab) => {
              const Icon = tab.icon;
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => onTabChange(tab.id)}
                  className={`flex items-center gap-2 rounded-lg px-3 py-2 text-left transition-all ${
                    isActive
                      ? "bg-white text-ink-900 shadow-sm ring-1 ring-sand-200"
                      : "text-ink-500 hover:bg-white/60 hover:text-ink-900"
                  }`}
                >
                  <Icon
                    className={`h-4 w-4 ${isActive ? "text-terracotta-500" : "text-ink-400"}`}
                  />
                  <div>
                    <div className="text-xs font-semibold leading-tight">{tab.label}</div>
                    <div className="hidden text-[10px] text-ink-400 sm:block">{tab.subtitle}</div>
                  </div>
                </button>
              );
            })}
          </nav>
        </div>
      </div>
    </header>
  );
}
