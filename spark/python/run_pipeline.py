"""
End-to-End Apache Spark Orchestrator for Meridian Goods.

Runs:
  1. Raw dataset generation (with realistic dirty anomalies)
  2. Task 2: PySpark ingestion, cleaning & RFM analysis
  3. Task 3: Bipartite & Co-Purchase GraphX-equivalent analytics
  4. Task 4: Spark MLlib ALS Collaborative Filtering + GBT Purchase Propensity
  5. Task 5: Offline evaluation + multi-core & volume scalability benchmarks
  6. Exports curated serving bundle (web/public/data/studio_bundle.json)
     and high-resolution analytics charts (reports/charts/).
"""

from __future__ import annotations

import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# Ensure local imports work regardless of invocation directory
SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from pyspark.sql import functions as F

from etl_cleaning import run_etl_cleaning
from evaluate_scale import evaluate_recommenders, run_scalability_benchmarks
from generate_dataset import generate_all
from graph_analytics import run_graph_analytics
from mllib_recommender import train_mllib_models
from spark_utils import create_spark_session


def _build_human_explanation(
    prod_info: dict,
    bought_titles: list[tuple[str, int]],
    cop_neighbors: dict[int, list[dict]],
    als_norm: float,
    graph_norm: float,
    propensity: float,
) -> tuple[str, list[str]]:
    """Generate a clear, human-readable reason for why this product was recommended."""
    pid_num = int(prod_info["product_num_id"])
    reasons = []
    # Check if directly linked via GraphX co-purchase to something the user already owns
    matching_anchors = []
    for edge in cop_neighbors.get(pid_num, []):
        other_id = edge["target_num_id"] if edge["source_num_id"] == pid_num else edge["source_num_id"]
        other_title = edge["target_title"] if edge["source_num_id"] == pid_num else edge["source_title"]
        for b_title, b_id in bought_titles:
            if b_id == other_id:
                matching_anchors.append((other_title, edge["co_purchase_count"], edge["lift"]))

    matching_anchors.sort(key=lambda x: x[1], reverse=True)
    if matching_anchors:
        anchor_title, co_cnt, lift = matching_anchors[0]
        reasons.append(
            f"Paired with {anchor_title} by {co_cnt} shoppers (GraphX lift {lift:.1f}x)."
        )
    if als_norm >= 0.65:
        reasons.append(
            f"Strong latent taste match ({int(als_norm * 100)}% ALS affinity) for your {prod_info['category']} profile."
        )
    elif not reasons:
        reasons.append(
            f"Popular anchor in {prod_info['category']} (PageRank {prod_info['pagerank']:.2f}, {int(propensity * 100)}% propensity)."
        )

    tags = []
    if matching_anchors:
        tags.append("GraphX Co-Purchase")
    if als_norm >= 0.45:
        tags.append("ALS Latent Match")
    if propensity >= 0.65:
        tags.append("High Propensity")
    if not tags:
        tags.append("Catalog Discovery")

    return " ".join(reasons), tags


def _generate_charts(report: dict, charts_dir: Path) -> list[str]:
    charts_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "figure.facecolor": "#FAF8F5",
        "axes.facecolor": "#FAF8F5",
        "axes.edgecolor": "#D6CFC7",
        "axes.labelcolor": "#2C2825",
        "text.color": "#1F1C19",
        "xtick.color": "#4A443F",
        "ytick.color": "#4A443F",
        "font.sans-serif": ["DejaVu Sans", "Segoe UI", "Arial"],
    })
    created = []

    # Chart 1: Model Strategy Comparison (Precision@10, NDCG@10, Recall@10)
    comp = report["evaluation"]["strategy_comparison"]
    strategies = [c["strategy"] for c in comp]
    x = np.arange(len(strategies))
    w = 0.25
    fig, ax = plt.subplots(figsize=(8.2, 4.4), dpi=180)
    b1 = ax.bar(x - w, [c["precision_at_10"] for c in comp], width=w, label="Precision@10", color="#C85A32")
    b2 = ax.bar(x, [c["recall_at_10"] for c in comp], width=w, label="Recall@10", color="#2E6F5E")
    b3 = ax.bar(x + w, [c["ndcg_at_10"] for c in comp], width=w, label="NDCG@10", color="#D49A3A")
    ax.set_xticks(x)
    ax.set_xticklabels(strategies, fontsize=10, fontweight="bold")
    ax.set_ylabel("Score")
    ax.set_title("Recommendation Quality: Hybrid (ALS + GraphX) vs. Baselines", fontsize=12, fontweight="bold", pad=12)
    ax.legend(frameon=False)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.008, f"{h:.3f}", ha="center", va="bottom", fontsize=8)
    fig.tight_layout()
    c1 = charts_dir / "model_comparison.png"
    fig.savefig(c1)
    plt.close(fig)
    created.append(str(c1))

    # Chart 2: Spark Core & Volume Scalability
    cores = report["scalability"]["core_scaling"]
    vols = report["scalability"]["volume_scaling"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 4.0), dpi=180)

    ax1.plot([c["workers"] for c in cores], [c["runtime_sec"] for c in cores], marker="o", lw=2.5, color="#C85A32")
    for c in cores:
        ax1.annotate(f"{c['runtime_sec']}s ({c['speedup']}x)", (c["workers"], c["runtime_sec"]),
                     textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.5)
    ax1.set_title("Parallel Core Scaling (ALS + Repartition)", fontsize=10.5, fontweight="bold")
    ax1.set_ylabel("Execution Time (sec)")
    ax1.grid(True, linestyle="--", alpha=0.35)

    ax2.bar([v["scale_label"] for v in vols], [v["runtime_sec"] for v in vols], color=["#2E6F5E", "#4A8C7A", "#C85A32"], width=0.5)
    for v in vols:
        ax2.text(v["scale_label"], v["runtime_sec"] + 0.08, f"{v['runtime_sec']}s\n({int(v['throughput_rec_per_sec'])} rec/s)",
                 ha="center", va="bottom", fontsize=8)
    ax2.set_title("Dataset Volume Scaling (local[4])", fontsize=10.5, fontweight="bold")
    ax2.set_ylabel("Execution Time (sec)")
    ax2.grid(axis="y", linestyle="--", alpha=0.35)

    fig.tight_layout()
    c2 = charts_dir / "spark_scalability.png"
    fig.savefig(c2)
    plt.close(fig)
    created.append(str(c2))

    # Chart 3: Data Cleaning Audit + Category Revenue
    audit = report["etl_audit"]
    cats = audit["category_summary"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 4.0), dpi=180)

    stages = ["Raw Logs", "After Nulls", "After Dedup", "Clean Valid"]
    counts = [
        audit["raw_transactions"],
        audit["raw_transactions"] - audit["dropped_missing_ids"],
        audit["raw_transactions"] - audit["dropped_missing_ids"] - audit["dropped_duplicates"],
        audit["clean_transactions"],
    ]
    ax1.barh(stages[::-1], counts[::-1], color=["#2E6F5E", "#6F9B8C", "#D49A3A", "#8B8178"])
    for idx, val in enumerate(counts[::-1]):
        ax1.text(val + 80, idx, f"{val:,}", va="center", fontsize=8.5, fontweight="bold")
    ax1.set_xlim(0, max(counts) * 1.18)
    ax1.set_title("PySpark Defensive Cleaning Funnel", fontsize=10.5, fontweight="bold")

    cat_names = [c["category"] for c in cats][::-1]
    cat_rev = [c["revenue"] for c in cats][::-1]
    ax2.barh(cat_names, cat_rev, color="#C85A32")
    for idx, val in enumerate(cat_rev):
        ax2.text(val + 150, idx, f"${val:,.0f}", va="center", fontsize=8.5)
    ax2.set_xlim(0, max(cat_rev) * 1.22)
    ax2.set_title("Cleaned Revenue by Category", fontsize=10.5, fontweight="bold")

    fig.tight_layout()
    c3 = charts_dir / "etl_category_audit.png"
    fig.savefig(c3)
    plt.close(fig)
    created.append(str(c3))

    # Chart 4: GBT Feature Importances & ALS Rank Tuning
    imps = report["mllib"]["feature_importances"][:7][::-1]
    rank_curve = report["evaluation"]["rank_sensitivity"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 4.0), dpi=180)

    ax1.barh([i["feature"] for i in imps], [i["importance"] for i in imps], color="#2E6F5E")
    ax1.set_title("GBT Purchase Propensity Feature Importance", fontsize=10.5, fontweight="bold")
    ax1.set_xlabel("Relative Gain")

    ax2.plot([r["rank"] for r in rank_curve], [r["ndcg_at_10"] for r in rank_curve], marker="s", lw=2.3, color="#C85A32", label="NDCG@10")
    ax2.plot([r["rank"] for r in rank_curve], [r["precision_at_10"] for r in rank_curve], marker="o", lw=2.3, color="#2E6F5E", label="Precision@10")
    ax2.set_title("ALS Latent Rank Sensitivity", fontsize=10.5, fontweight="bold")
    ax2.set_xlabel("Latent Factors (Rank)")
    ax2.legend(frameon=False)
    ax2.grid(True, linestyle="--", alpha=0.35)

    fig.tight_layout()
    c4 = charts_dir / "mllib_tuning.png"
    fig.savefig(c4)
    plt.close(fig)
    created.append(str(c4))

    return created


def run_all() -> dict:
    os.chdir(ROOT_DIR)
    pipeline_start = time.perf_counter()

    print("[1/5] Generating realistic raw e-commerce dataset (customers, products, messy logs)...")
    gen_info = generate_all("data/raw", n_customers=450, seed=42)

    print("[2/5] Starting Apache Spark & executing defensive ETL + RFM preprocessing...")
    spark = create_spark_session("MeridianGoods-FullPipeline", master="local[*]", shuffle_partitions=8)

    etl_res = run_etl_cleaning(spark, "data/raw", "data/processed")

    print("[3/5] Running GraphX-equivalent customer-product graph & co-purchase pattern mining...")
    graph_res = run_graph_analytics(
        spark,
        etl_res["interactions"],
        etl_res["customers_clean"],
        etl_res["products_clean"],
        "data/processed",
    )

    print("[4/5] Training Spark MLlib ALS Recommender & GBT Purchase Propensity Classifier...")
    mllib_res = train_mllib_models(
        spark,
        etl_res["interactions"],
        etl_res["tx_clean"],
        etl_res["customer_rfm"],
        etl_res["product_stats"],
        graph_res["product_graph_df"],
        graph_res["customer_graph_df"],
    )

    print("[5/5] Evaluating ranking quality (NDCG@K, Precision@K, Recall@K) & running Spark scalability tests...")
    eval_res = evaluate_recommenders(
        mllib_res["train_als"],
        mllib_res["val_als"],
        mllib_res["best_als_model"],
        graph_res["copurchase_edges"],
        etl_res["audit"]["unique_products"],
    )

    # Build curated shopper profiles & personalized hybrid recommendations before stopping Spark
    prod_graph_map = {int(p["product_num_id"]): p for p in graph_res["product_nodes"]}
    prod_stats_map = {
        int(r["product_num_id"]): r.asDict()
        for r in etl_res["product_stats"].collect()
    }
    cust_rfm_map = {
        int(r["customer_num_id"]): r.asDict()
        for r in etl_res["customer_rfm"].collect()
    }
    cust_graph_map = {int(c["customer_num_id"]): c for c in graph_res["customer_nodes"]}

    # Purchase histories per customer
    cust_history: dict[int, list[dict]] = defaultdict(list)
    hist_rows = (
        etl_res["tx_clean"]
        .filter(F.col("event_type") == "purchase")
        .groupBy("customer_num_id", "product_num_id", "product_id", "title", "category")
        .agg(
            F.sum("quantity").alias("units"),
            F.round(F.sum("line_total"), 2).alias("spend"),
            F.max("parsed_ts").alias("last_bought"),
        )
        .orderBy(F.desc("spend"))
        .collect()
    )
    for r in hist_rows:
        cust_history[int(r["customer_num_id"])].append(
            {
                "product_num_id": int(r["product_num_id"]),
                "product_id": r["product_id"],
                "title": r["title"],
                "category": r["category"],
                "units": int(r["units"]),
                "spend": float(r["spend"]),
                "last_bought": str(r["last_bought"])[:10],
            }
        )

    cop_neighbors: dict[int, list[dict]] = defaultdict(list)
    for edge in graph_res["copurchase_edges"]:
        cop_neighbors[int(edge["source_num_id"])].append(edge)
        cop_neighbors[int(edge["target_num_id"])].append(edge)

    # Select 24 diverse, interesting showcase shoppers across all 6 personas + tiers
    all_cust_ids_sorted = sorted(cust_rfm_map.keys())
    featured_ids = []
    seen_personas = defaultdict(int)
    for cid in all_cust_ids_sorted:
        rfm = cust_rfm_map[cid]
        if len(cust_history.get(cid, [])) >= 3:
            p = rfm["persona_segment"]
            if seen_personas[p] < 4:
                featured_ids.append(cid)
                seen_personas[p] += 1
        if len(featured_ids) >= 24:
            break

    shoppers_bundle = []
    for cid in featured_ids:
        rfm = cust_rfm_map[cid]
        cg = cust_graph_map[cid]
        bought = cust_history[cid]
        bought_ids = {b["product_num_id"] for b in bought}
        bought_titles = [(b["title"], b["product_num_id"]) for b in bought]
        propensity = mllib_res["customer_propensity"].get(cid, 0.72)

        # Compute hybrid scores combining ALS + GraphX co-purchase + GBT propensity
        als_cands = {r["product_num_id"]: r["als_score"] for r in mllib_res["als_user_recs"].get(cid, [])}
        max_als = max(als_cands.values(), default=1.0) or 1.0

        graph_scores: dict[int, float] = defaultdict(float)
        for b_id in bought_ids:
            for edge in cop_neighbors.get(b_id, []):
                nbr = edge["target_num_id"] if edge["source_num_id"] == b_id else edge["source_num_id"]
                if nbr not in bought_ids:
                    graph_scores[nbr] += float(edge["co_purchase_count"]) * float(edge["lift"])
        max_g = max(graph_scores.values(), default=1.0) or 1.0

        candidate_ids = (set(als_cands.keys()) | set(graph_scores.keys())) - bought_ids
        scored_recs = []
        for pid_num in candidate_ids:
            p_info = prod_graph_map.get(pid_num)
            p_stat = prod_stats_map.get(pid_num)
            if not p_info or not p_stat:
                continue
            als_norm = min(1.0, max(0.0, als_cands.get(pid_num, 0.0) / max_als))
            graph_norm = min(1.0, max(0.0, graph_scores.get(pid_num, 0.0) / max_g))
            hybrid_score = round(0.50 * als_norm + 0.30 * graph_norm + 0.20 * propensity, 4)

            reason, tags = _build_human_explanation(
                p_info, bought_titles, cop_neighbors, als_norm, graph_norm, propensity
            )
            scored_recs.append(
                {
                    "product_num_id": pid_num,
                    "product_id": p_info["product_id"],
                    "title": p_info["title"],
                    "category": p_info["category"],
                    "price": float(p_info["price"]),
                    "avg_rating": float(p_stat["avg_rating"]),
                    "hybrid_score": hybrid_score,
                    "als_component": round(als_norm, 3),
                    "graph_component": round(graph_norm, 3),
                    "propensity_component": round(propensity, 3),
                    "reason": reason,
                    "signals": tags,
                }
            )
        scored_recs.sort(key=lambda x: x["hybrid_score"], reverse=True)

        shoppers_bundle.append(
            {
                "customer_num_id": cid,
                "customer_id": rfm["customer_id"],
                "full_name": rfm["full_name"],
                "city": rfm["city"],
                "persona_segment": rfm["persona_segment"],
                "loyalty_tier": rfm["loyalty_tier"],
                "rfm_tier": rfm["rfm_tier"],
                "frequency": int(rfm["frequency"]),
                "monetary": float(rfm["monetary"]),
                "recency_days": int(rfm["recency_days"]),
                "avg_order_value": float(rfm["avg_order_value"]),
                "pagerank": float(cg["pagerank"]),
                "bipartite_degree": int(cg["bipartite_degree"]),
                "category_bridge_span": int(cg["category_bridge_span"]),
                "purchase_propensity": propensity,
                "purchase_history": bought[:8],
                "recommendations": scored_recs[:6],
            }
        )

    # Enrich catalog with ALS item factors & graph stats for live cold-start basket simulation
    catalog_bundle = []
    for pid_num, p_info in sorted(prod_graph_map.items()):
        p_stat = prod_stats_map[pid_num]
        catalog_bundle.append(
            {
                "product_num_id": pid_num,
                "product_id": p_info["product_id"],
                "title": p_info["title"],
                "category": p_info["category"],
                "price": float(p_info["price"]),
                "avg_rating": float(p_stat["avg_rating"]),
                "tags": p_stat["tags"],
                "units_sold": int(p_stat["units_sold"]),
                "total_revenue": float(p_stat["total_revenue"]),
                "unique_buyers": int(p_stat["unique_buyers"]),
                "pagerank": float(p_info["pagerank"]),
                "bipartite_degree": int(p_info["bipartite_degree"]),
                "copurchase_degree": int(p_info["copurchase_degree"]),
                "triangle_count": int(p_info["triangle_count"]),
                "component_id": int(p_info["component_id"]),
                "item_factor": mllib_res["item_factors"].get(pid_num, []),
            }
        )

    spark.stop()

    # Run multi-core & volume scalability benchmarks sequentially across fresh SparkSessions
    scale_res = run_scalability_benchmarks("data/processed/interactions_clean.csv")

    total_elapsed = round(time.perf_counter() - pipeline_start, 2)

    report = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_pipeline_sec": total_elapsed,
        "dataset": gen_info,
        "etl_audit": etl_res["audit"],
        "graph_summary": graph_res["summary"],
        "mllib": {
            "best_als_config": mllib_res["best_als_config"],
            "als_tuning_log": mllib_res["als_tuning_log"],
            "gbt_metrics": mllib_res["gbt_metrics"],
            "rf_metrics": mllib_res["rf_metrics"],
            "feature_importances": mllib_res["feature_importances"],
            "mllib_runtime_sec": mllib_res["mllib_runtime_sec"],
        },
        "evaluation": eval_res,
        "scalability": scale_res,
    }

    Path("reports").mkdir(parents=True, exist_ok=True)
    with open("reports/pipeline_summary.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    chart_paths = _generate_charts(report, Path("reports/charts"))
    print(f"Generated {len(chart_paths)} charts in reports/charts/")

    studio_bundle = {
        "meta": {
            "brand": "Meridian Goods",
            "subtitle": "Distributed E-Commerce Analytics & Hybrid Recommendation Engine",
            "spark_version": "3.5.10",
            "generated_at": report["generated_at"],
            "total_pipeline_sec": total_elapsed,
        },
        "etl_audit": etl_res["audit"],
        "graph": {
            "summary": graph_res["summary"],
            "copurchase_edges": graph_res["copurchase_edges"][:80],
            "top_triads": graph_res["top_triads"],
            "top_bridge_customers": graph_res["customer_nodes"][:12],
        },
        "mllib": report["mllib"],
        "evaluation": eval_res,
        "scalability": scale_res,
        "catalog": catalog_bundle,
        "shoppers": shoppers_bundle,
    }

    web_data_dir = Path("web/public/data")
    web_data_dir.mkdir(parents=True, exist_ok=True)
    bundle_path = web_data_dir / "studio_bundle.json"
    with open(bundle_path, "w", encoding="utf-8") as f:
        json.dump(studio_bundle, f, indent=2)

    print(f"[DONE] Full Spark pipeline finished in {total_elapsed}s. Bundle written to {bundle_path}")
    return report


if __name__ == "__main__":
    run_all()
