"use client";

import { useState } from "react";
import type { StudioBundle } from "@/types/studio";
import BasketSimulator from "./BasketSimulator";
import GraphExplorer from "./GraphExplorer";
import ShopperLens from "./ShopperLens";
import SparkLab from "./SparkLab";
import StudioHeader, { type StudioTab } from "./StudioHeader";

interface StudioAppProps {
  bundle: StudioBundle;
}

export default function StudioApp({ bundle }: StudioAppProps) {
  const [activeTab, setActiveTab] = useState<StudioTab>("shopper");

  return (
    <div className="min-h-screen bg-sand-50">
      <StudioHeader
        activeTab={activeTab}
        onTabChange={setActiveTab}
        sparkVersion={bundle.meta.spark_version}
        cleanTransactions={bundle.etl_audit.clean_transactions}
        customerCount={bundle.etl_audit.unique_customers}
        productCount={bundle.etl_audit.unique_products}
      />

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
        {activeTab === "shopper" && <ShopperLens shoppers={bundle.shoppers} />}
        {activeTab === "simulator" && <BasketSimulator catalog={bundle.catalog} />}
        {activeTab === "graphx" && (
          <GraphExplorer
            summary={bundle.graph.summary}
            catalog={bundle.catalog}
            edges={bundle.graph.copurchase_edges}
            triads={bundle.graph.top_triads}
            bridgeCustomers={bundle.graph.top_bridge_customers}
          />
        )}
        {activeTab === "lab" && <SparkLab bundle={bundle} />}
      </main>

      <footer className="mt-10 border-t border-sand-200 bg-white/70 py-5">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-2 px-4 text-xs text-ink-500 sm:flex-row sm:px-6 lg:px-8">
          <span>
            Meridian Goods · Distributed E-Commerce Recommendation Engine (Apache Spark + GraphX + MLlib)
          </span>
          <span className="font-mono">
            Pipeline snapshot: {bundle.meta.generated_at} · Total runtime {bundle.meta.total_pipeline_sec}s
          </span>
        </div>
      </footer>
    </div>
  );
}
