"use client";

import { Activity, Cpu, Database, Filter, Gauge, GitMerge, ShieldCheck } from "lucide-react";
import type { StudioBundle } from "@/types/studio";

interface SparkLabProps {
  bundle: StudioBundle;
}

export default function SparkLab({ bundle }: SparkLabProps) {
  const { etl_audit, mllib, evaluation, scalability } = bundle;
  const maxCatRev = Math.max(1, ...etl_audit.category_summary.map((c) => c.revenue));
  const maxCoreTime = Math.max(1, ...scalability.core_scaling.map((c) => c.runtime_sec));
  const maxVolTime = Math.max(1, ...scalability.volume_scaling.map((v) => v.runtime_sec));

  const pipelineStages = [
    {
      step: "01",
      title: "Raw Ingestion",
      detail: `${etl_audit.raw_transactions.toLocaleString()} raw rows across customers, catalog & clickstream logs`,
      icon: Database,
    },
    {
      step: "02",
      title: "PySpark Cleaning",
      detail: `Removed ${etl_audit.dropped_total} defects (nulls, duplicate retries, returns, outliers)`,
      icon: Filter,
    },
    {
      step: "03",
      title: "GraphX Analytics",
      detail: `${bundle.graph.summary.bipartite_vertices} vertices, PageRank, Triangles & Co-Purchase Lift`,
      icon: GitMerge,
    },
    {
      step: "04",
      title: "MLlib ALS + GBT",
      detail: `Rank-${mllib.best_als_config.rank} ALS embeddings + GBT Propensity (AUC ${mllib.gbt_metrics.auc_roc})`,
      icon: Cpu,
    },
    {
      step: "05",
      title: "Edge Serving",
      detail: "Sub-20ms Next.js hybrid ranking & cold-start basket matching",
      icon: Activity,
    },
  ];

  return (
    <div className="space-y-6">
      {/* Task 1: System Architecture */}
      <section className="paper-card p-6">
        <div className="mb-4 flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="font-serif text-xl font-semibold text-ink-900">
              Task 1 · Distributed Apache Spark Architecture
            </h2>
            <p className="text-xs text-ink-500">
              End-to-end batch intelligence in PySpark + Scala GraphX feeding a stateless Next.js serving layer
            </p>
          </div>
          <span className="rounded-full bg-sand-100 px-3 py-1 font-mono text-xs text-ink-700">
            Total pipeline runtime: {bundle.meta.total_pipeline_sec}s
          </span>
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
          {pipelineStages.map((stage) => {
            const Icon = stage.icon;
            return (
              <div
                key={stage.step}
                className="flex flex-col justify-between rounded-xl border border-sand-200 bg-sand-50/70 p-4"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-bold text-terracotta-600">
                      STAGE {stage.step}
                    </span>
                    <Icon className="h-4 w-4 text-sage-600" />
                  </div>
                  <h3 className="mt-2 text-sm font-semibold text-ink-900">{stage.title}</h3>
                  <p className="mt-1 text-xs leading-relaxed text-ink-600">{stage.detail}</p>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Task 2: Data Cleaning Audit & Category Distribution */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="paper-card p-6 lg:col-span-6">
          <div className="mb-4 flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-sage-600" />
            <h2 className="font-serif text-lg font-semibold text-ink-900">
              Task 2 · PySpark Defensive Cleaning Audit
            </h2>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <div className="rounded-xl bg-sand-50 p-3">
              <div className="text-xs text-ink-500">Raw Events</div>
              <div className="font-mono text-xl font-bold text-ink-900">
                {etl_audit.raw_transactions.toLocaleString()}
              </div>
            </div>
            <div className="rounded-xl bg-sage-50 p-3">
              <div className="text-xs text-sage-600">Verified Clean</div>
              <div className="font-mono text-xl font-bold text-sage-600">
                {etl_audit.clean_transactions.toLocaleString()}
              </div>
            </div>
            <div className="rounded-xl bg-terracotta-50 p-3">
              <div className="text-xs text-terracotta-700">Retention Rate</div>
              <div className="font-mono text-xl font-bold text-terracotta-700">
                {etl_audit.retention_rate_pct}%
              </div>
            </div>
          </div>

          <div className="mt-4 space-y-2 text-xs">
            {[
              { label: "Null customer_id / product_id dropped", count: etl_audit.dropped_missing_ids },
              { label: "Duplicate webhook retries removed", count: etl_audit.dropped_duplicates },
              { label: "Negative / zero quantity returns filtered", count: etl_audit.dropped_invalid_qty },
              { label: "Price outliers (<=0 or >$2,500) filtered", count: etl_audit.dropped_price_outliers },
            ].map((row) => (
              <div
                key={row.label}
                className="flex items-center justify-between rounded-lg border border-sand-200 px-3 py-2"
              >
                <span className="text-ink-700">{row.label}</span>
                <span className="font-mono font-semibold text-terracotta-600">-{row.count}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="paper-card p-6 lg:col-span-6">
          <h2 className="mb-4 font-serif text-lg font-semibold text-ink-900">
            Cleaned Revenue by Lifestyle Category
          </h2>
          <div className="space-y-3">
            {etl_audit.category_summary.map((cat) => (
              <div key={cat.category}>
                <div className="mb-1 flex items-center justify-between text-xs">
                  <span className="font-medium text-ink-900">{cat.category}</span>
                  <span className="font-mono text-ink-700">
                    ${cat.revenue.toLocaleString()} · {cat.units} units
                  </span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-sand-100">
                  <div
                    className="h-full rounded-full bg-terracotta-500"
                    style={{ width: `${Math.round((cat.revenue / maxCatRev) * 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* Task 4 & 5: Recommendation Quality Comparison + Purchase Propensity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="paper-card p-6 lg:col-span-7">
          <h2 className="mb-1 font-serif text-lg font-semibold text-ink-900">
            Task 5 · Recommender Effectiveness Benchmarks
          </h2>
          <p className="mb-4 text-xs text-ink-500">
            Held-out 20% evaluation comparing Popularity, Spark MLlib ALS, and Hybrid ALS + GraphX
          </p>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-sand-200 text-ink-500">
                  <th className="py-2 pr-3 font-medium">Strategy</th>
                  <th className="py-2 px-2 font-mono font-medium">P@5</th>
                  <th className="py-2 px-2 font-mono font-medium">P@10</th>
                  <th className="py-2 px-2 font-mono font-medium">Recall@10</th>
                  <th className="py-2 px-2 font-mono font-medium">NDCG@10</th>
                  <th className="py-2 pl-2 font-mono font-medium">Coverage</th>
                </tr>
              </thead>
              <tbody>
                {evaluation.strategy_comparison.map((row) => {
                  const isHybrid = row.strategy.includes("Hybrid");
                  return (
                    <tr
                      key={row.strategy}
                      className={`border-b border-sand-100 ${isHybrid ? "bg-sage-50/60 font-semibold" : ""}`}
                    >
                      <td className="py-2.5 pr-3 text-ink-900">{row.strategy}</td>
                      <td className="py-2.5 px-2 font-mono">{row.precision_at_5.toFixed(3)}</td>
                      <td className="py-2.5 px-2 font-mono">{row.precision_at_10.toFixed(3)}</td>
                      <td className="py-2.5 px-2 font-mono">{row.recall_at_10.toFixed(3)}</td>
                      <td className="py-2.5 px-2 font-mono text-terracotta-700">
                        {row.ndcg_at_10.toFixed(3)}
                      </td>
                      <td className="py-2.5 pl-2 font-mono">{row.catalog_coverage_pct}%</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="mt-5">
            <div className="mb-2 text-xs font-semibold text-ink-700">
              ALS Latent Rank Sensitivity (Validation RMSE & NDCG@10)
            </div>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {evaluation.rank_sensitivity.map((r) => (
                <div key={r.rank} className="rounded-xl border border-sand-200 bg-sand-50/70 p-2.5">
                  <div className="font-mono text-xs font-bold text-ink-900">Rank {r.rank}</div>
                  <div className="mt-1 font-mono text-[11px] text-ink-600">
                    RMSE: {r.rmse.toFixed(3)}
                  </div>
                  <div className="font-mono text-[11px] text-sage-600">
                    NDCG@10: {r.ndcg_at_10.toFixed(3)}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="paper-card p-6 lg:col-span-5">
          <h2 className="mb-1 font-serif text-lg font-semibold text-ink-900">
            Task 4 · Purchase Propensity (Spark MLlib)
          </h2>
          <p className="mb-4 text-xs text-ink-500">
            GBT & Random Forest trained on RFM + GraphX PageRank & triangle features
          </p>

          <div className="grid grid-cols-2 gap-3">
            {[mllib.gbt_metrics, mllib.rf_metrics].map((m) => (
              <div key={m.model} className="rounded-xl border border-sand-200 bg-sand-50/70 p-3">
                <div className="text-xs font-semibold text-ink-900">{m.model}</div>
                <div className="mt-2 space-y-1 font-mono text-xs text-ink-700">
                  <div className="flex justify-between">
                    <span>AUC-ROC</span>
                    <span className="font-bold text-terracotta-600">{m.auc_roc}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>AUC-PR</span>
                    <span>{m.auc_pr}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>F1 Score</span>
                    <span>{m.f1}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="mt-4">
            <div className="mb-2 text-xs font-semibold text-ink-700">
              Top GBT Feature Importances
            </div>
            <div className="space-y-2">
              {mllib.feature_importances.slice(0, 6).map((fi) => (
                <div key={fi.feature}>
                  <div className="mb-0.5 flex justify-between font-mono text-[11px]">
                    <span className="text-ink-700">{fi.feature}</span>
                    <span className="text-ink-900">{(fi.importance * 100).toFixed(1)}%</span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-sand-100">
                    <div
                      className="h-full rounded-full bg-sage-500"
                      style={{
                        width: `${Math.min(
                          100,
                          Math.round(
                            (fi.importance / Math.max(0.01, mllib.feature_importances[0]?.importance ?? 1)) * 100
                          )
                        )}%`,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>
      </div>

      {/* Task 5: Spark Core & Volume Scalability */}
      <section className="paper-card p-6">
        <div className="mb-4 flex items-center gap-2">
          <Gauge className="h-4 w-4 text-terracotta-500" />
          <h2 className="font-serif text-lg font-semibold text-ink-900">
            Task 5 · Apache Spark Parallelism & Volume Scaling Benchmarks
          </h2>
        </div>

        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <div>
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-ink-500">
              Worker Core Scaling (ALS + Repartition)
            </h3>
            <div className="space-y-3">
              {scalability.core_scaling.map((c) => (
                <div key={c.workers}>
                  <div className="mb-1 flex justify-between font-mono text-xs">
                    <span className="font-semibold text-ink-900">{c.workers}</span>
                    <span className="text-ink-600">
                      {c.runtime_sec}s · {c.speedup}x speedup
                    </span>
                  </div>
                  <div className="h-3 w-full rounded-full bg-sand-100">
                    <div
                      className="h-full rounded-full bg-terracotta-500"
                      style={{ width: `${Math.round((c.runtime_sec / maxCoreTime) * 100)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div>
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-ink-500">
              Dataset Volume Scaling (local[4])
            </h3>
            <div className="space-y-3">
              {scalability.volume_scaling.map((v) => (
                <div key={v.scale_label}>
                  <div className="mb-1 flex justify-between font-mono text-xs">
                    <span className="font-semibold text-ink-900">
                      {v.scale_label} ({v.records.toLocaleString()} interactions)
                    </span>
                    <span className="text-ink-600">
                      {v.runtime_sec}s · {v.throughput_rec_per_sec} rec/s
                    </span>
                  </div>
                  <div className="h-3 w-full rounded-full bg-sand-100">
                    <div
                      className="h-full rounded-full bg-sage-500"
                      style={{ width: `${Math.round((v.runtime_sec / maxVolTime) * 100)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
