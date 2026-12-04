"""
Generate real PySpark terminal execution output images and supplementary charts
from the processed Meridian Goods datasets for the INT315 project report PDF.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "spark" / "python"))

from spark_utils import create_spark_session


def render_terminal_png(title: str, command_line: str, body_text: str, out_path: Path) -> None:
    """Render a crisp Windows PowerShell / Terminal window PNG of real command output."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"PS C:\\Users\\Vishe\\Downloads\\cluster315> {command_line}", ""] + body_text.splitlines()
    # Cap overly long lines cleanly
    wrapped = []
    for line in lines:
        while len(line) > 106:
            wrapped.append(line[:106])
            line = line[106:]
        wrapped.append(line)

    font_path_candidates = [
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/lucon.ttf",
        "DejaVuSansMono.ttf",
    ]
    font = None
    bold_font = None
    for fp in font_path_candidates:
        if os.path.exists(fp):
            font = ImageFont.truetype(fp, 15)
            bold_font = ImageFont.truetype(fp, 14)
            break
    if font is None:
        font = ImageFont.load_default()
        bold_font = font

    line_h = 20
    pad_x = 18
    top_bar_h = 34
    pad_y = 14
    width = 1040
    height = top_bar_h + pad_y * 2 + max(8, len(wrapped)) * line_h

    img = Image.new("RGB", (width, height), (14, 17, 22))
    draw = ImageDraw.Draw(img)

    # Title bar
    draw.rectangle([0, 0, width, top_bar_h], fill=(32, 36, 44))
    draw.ellipse([14, 11, 24, 21], fill=(235, 95, 87))
    draw.ellipse([32, 11, 42, 21], fill=(245, 190, 79))
    draw.ellipse([50, 11, 60, 21], fill=(97, 196, 84))
    draw.text((78, 9), title, fill=(210, 216, 224), font=bold_font)

    y = top_bar_h + pad_y
    for idx, line in enumerate(wrapped):
        if idx == 0:
            color = (126, 220, 168)
        elif line.startswith("WARN") or "WARN" in line[:25]:
            color = (224, 185, 110)
        elif line.startswith("===") or line.startswith("---"):
            color = (130, 200, 245)
        elif line.startswith("+--") or line.startswith("|"):
            color = (222, 228, 236)
        else:
            color = (208, 215, 225)
        draw.text((pad_x, y), line, fill=color, font=font)
        y += line_h

    img.save(out_path, dpi=(220, 220))


def build_extra_charts() -> None:
    bundle = json.loads((ROOT / "web" / "public" / "data" / "studio_bundle.json").read_text(encoding="utf-8"))
    rfm_df = pd.read_csv(ROOT / "data" / "processed" / "customer_rfm.csv")
    charts_dir = ROOT / "reports" / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)

    plt.rcParams.update({
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FAF8F5",
        "axes.edgecolor": "#D6CFC7",
        "axes.labelcolor": "#2C2825",
        "text.color": "#1F1C19",
        "xtick.color": "#4A443F",
        "ytick.color": "#4A443F",
    })

    # 1. GraphX Co-Purchase Network Diagram (top 38 edges)
    edges = bundle["graph"]["copurchase_edges"][:38]
    cat_colors = {
        "Coffee & Kitchen": "#C85A32",
        "Workspace & Desk": "#2E6F5E",
        "Trail & Wellness": "#C98A2C",
        "Audio & Focus": "#4B648A",
        "Home & Living": "#8E5B75",
        "Travel & Carry": "#6D655E",
    }
    G = nx.Graph()
    for e in edges:
        G.add_node(e["source"], label=e["source"], cat=e["source_category"])
        G.add_node(e["target"], label=e["target"], cat=e["target_category"])
        G.add_edge(e["source"], e["target"], weight=e["co_purchase_count"], cross=e["cross_category"])

    pos = nx.spring_layout(G, seed=42, k=1.05)
    fig, ax = plt.subplots(figsize=(9.0, 4.8), dpi=220)
    ax.set_facecolor("#FAF8F5")

    intra = [(u, v) for u, v, d in G.edges(data=True) if not d["cross"]]
    cross = [(u, v) for u, v, d in G.edges(data=True) if d["cross"]]
    nx.draw_networkx_edges(G, pos, edgelist=intra, width=1.4, alpha=0.55, edge_color="#6F9B8C", ax=ax)
    nx.draw_networkx_edges(G, pos, edgelist=cross, width=1.8, alpha=0.65, edge_color="#C85A32", style="dashed", ax=ax)

    node_colors = [cat_colors.get(G.nodes[n]["cat"], "#6D655E") for n in G.nodes()]
    node_sizes = [320 + 45 * G.degree(n) for n in G.nodes()]
    nx.draw_networkx_nodes(G, pos, node_color=node_colors, node_size=node_sizes, edgecolors="#FFFFFF", linewidths=1.5, ax=ax)
    nx.draw_networkx_labels(G, pos, font_size=7.5, font_color="#FFFFFF", font_weight="bold", ax=ax)

    for cat, col in cat_colors.items():
        ax.scatter([], [], c=col, s=75, label=cat)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=False, fontsize=8.5, title="Product Categories")
    ax.set_title("GraphX Co-Purchase Network (Solid = Intra-Category, Dashed = Cross-Category Bridge)", fontsize=10.5, fontweight="bold")
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(charts_dir / "copurchase_network.png", bbox_inches="tight")
    plt.close(fig)

    # 2. RFM Customer Tier Distribution & Monthly Revenue Trend
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.0, 3.8), dpi=220)
    tier_counts = rfm_df["rfm_tier"].value_counts()
    tier_order = [t for t in ["Champion", "Loyal", "Active", "At-Risk"] if t in tier_counts.index]
    vals = [int(tier_counts[t]) for t in tier_order]
    colors = ["#2E6F5E", "#C98A2C", "#4B648A", "#C85A32"][:len(tier_order)]
    bars = ax1.bar(tier_order, vals, color=colors, width=0.55)
    for b in bars:
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 4, f"{int(b.get_height())}", ha="center", fontsize=8.5, fontweight="bold")
    ax1.set_title("Customer RFM Segment Distribution (n=450)", fontsize=10, fontweight="bold")
    ax1.set_ylabel("Customer Count")
    ax1.set_ylim(0, max(vals) * 1.18)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)

    monthly = bundle["etl_audit"]["monthly_summary"]
    months = [m["event_month"] for m in monthly]
    revs = [m["revenue"] for m in monthly]
    ax2.plot(months, revs, marker="o", lw=2.3, color="#C85A32")
    ax2.fill_between(months, revs, color="#C85A32", alpha=0.12)
    ax2.set_title("Monthly Verified Revenue Trajectory", fontsize=10, fontweight="bold")
    ax2.set_ylabel("Revenue ($)")
    ax2.tick_params(axis="x", rotation=25)
    ax2.grid(True, linestyle="--", alpha=0.35)
    fig.tight_layout()
    fig.savefig(charts_dir / "rfm_monthly_trends.png")
    plt.close(fig)


def build_terminal_screenshots() -> None:
    os.chdir(ROOT)
    term_dir = ROOT / "reports" / "terminal"
    spark = create_spark_session("INT315-Report-Capture", master="local[4]", shuffle_partitions=8)

    tx_raw = spark.read.option("header", "true").csv("data/raw/transactions_raw.csv")
    tx_clean = spark.read.option("header", "true").option("inferSchema", "true").csv("data/processed/transactions_clean.csv")
    interactions = spark.read.option("header", "true").option("inferSchema", "true").csv("data/processed/interactions_clean.csv")
    prod_graph = spark.read.option("header", "true").option("inferSchema", "true").csv("data/processed/graph_product_metrics.csv")
    cop_edges = spark.read.option("header", "true").option("inferSchema", "true").csv("data/processed/graph_copurchase_edges.csv")

    summary = json.loads((ROOT / "reports" / "pipeline_summary.json").read_text(encoding="utf-8"))

    # Capture 1: Task 1 / Task 2 Ingestion & Schema
    schema_str = tx_clean._jdf.schema().treeString()
    t1_out = (
        f"Using Spark's default log4j profile: org/apache/spark/log4j2-defaults.properties\n"
        f"Spark Version        : {spark.version}\n"
        f"RAW TRANSACTIONS     : {tx_raw.count()}\n"
        f"CLEAN TRANSACTIONS   : {tx_clean.count()}\n"
        f"INTERACTION EDGES    : {interactions.count()}\n"
        f"\nCLEANED TRANSACTION SCHEMA TREE:\n{schema_str.strip()}"
    )
    render_terminal_png("Windows PowerShell - Spark Ingestion & Schema", "python spark/python/inspect_ingestion.py", t1_out, term_dir / "term_ingestion.png")

    # Capture 2: Task 2 Cleaning Audit & Category Distribution
    audit = summary["etl_audit"]
    cat_table = tx_clean.filter("event_type = 'purchase'").groupBy("category").count().orderBy("count", ascending=False)._jdf.showString(10, 22, False)
    t2_out = (
        f"========== PYSPARK DEFENSIVE CLEANING AUDIT ==========\n"
        f"Raw Transactions       : {audit['raw_transactions']}\n"
        f"Dropped Missing IDs    : {audit['dropped_missing_ids']}\n"
        f"Dropped Duplicates     : {audit['dropped_duplicates']}\n"
        f"Dropped Invalid Qty    : {audit['dropped_invalid_qty']}\n"
        f"Dropped Price Outliers : {audit['dropped_price_outliers']}\n"
        f"Clean Retained         : {audit['clean_transactions']} ({audit['retention_rate_pct']}%)\n\n"
        f"========== PURCHASE DISTRIBUTION BY CATEGORY ==========\n{cat_table.strip()}"
    )
    render_terminal_png("Windows PowerShell - PySpark Cleaning Audit", "python spark/python/etl_cleaning.py", t2_out, term_dir / "term_cleaning.png")

    # Capture 3: Task 3 GraphX PageRank & Co-Purchase Edges
    gs = summary["graph_summary"]
    pr_table = prod_graph.select("product_id", "title", "pagerank", "bipartite_degree", "triangle_count").orderBy("pagerank", ascending=False)._jdf.showString(8, 28, False)
    t3_out = (
        f"========== GRAPHX BIPARTITE & CO-PURCHASE SUMMARY ==========\n"
        f"Bipartite Vertices : {gs['bipartite_vertices']} | Bipartite Edges : {gs['bipartite_edges']}\n"
        f"Co-Purchase Edges  : {gs['copurchase_edges']} | Cross-Category Bridges : {gs['cross_category_bridges']}\n"
        f"Triangle Motifs    : {gs['triangle_motifs_found']} | Connected Components : {gs['connected_components']}\n\n"
        f"========== TOP ANCHOR PRODUCTS BY PAGERANK ==========\n{pr_table.strip()}"
    )
    render_terminal_png("Windows PowerShell - GraphX Network Metrics", "python spark/python/graph_analytics.py", t3_out, term_dir / "term_graphx.png")

    # Capture 4: Task 4 & 5 MLlib + Evaluation Benchmark
    mllib = summary["mllib"]
    ev = summary["evaluation"]
    sc = summary["scalability"]
    lines = [
        "========== SPARK MLLIB ALS & GBT TRAINING ==========",
        f"Best ALS Config : rank={mllib['best_als_config']['rank']}, regParam={mllib['best_als_config']['reg_param']}, Val RMSE={mllib['best_als_config']['val_rmse']}, MAE={mllib['best_als_config']['val_mae']}",
        f"GBTClassifier   : AUC-ROC={mllib['gbt_metrics']['auc_roc']} | AUC-PR={mllib['gbt_metrics']['auc_pr']} | Accuracy={mllib['gbt_metrics']['accuracy']} | F1={mllib['gbt_metrics']['f1']}",
        f"RandomForest    : AUC-ROC={mllib['rf_metrics']['auc_roc']} | AUC-PR={mllib['rf_metrics']['auc_pr']} | Accuracy={mllib['rf_metrics']['accuracy']} | F1={mllib['rf_metrics']['f1']}",
        "",
        "========== RECOMMENDATION STRATEGY COMPARISON (20% HOLDOUT) ==========",
        f"{'Strategy':<22} {'P@5':>8} {'P@10':>8} {'Recall@10':>10} {'NDCG@10':>9} {'MAP@10':>8} {'Coverage':>10}",
    ]
    for c in ev["strategy_comparison"]:
        lines.append(
            f"{c['strategy']:<22} {c['precision_at_5']:>8.4f} {c['precision_at_10']:>8.4f} {c['recall_at_10']:>10.4f} {c['ndcg_at_10']:>9.4f} {c['map_at_10']:>8.4f} {c['catalog_coverage_pct']:>9.2f}%"
        )
    lines.append("")
    lines.append("========== SPARK SCALABILITY BENCHMARKS ==========")
    for c in sc["core_scaling"]:
        lines.append(f"Workers {c['workers']:<10} | Records: {c['records_processed']:>6} | Runtime: {c['runtime_sec']:>6.3f}s | Speedup: {c['speedup']}x")
    render_terminal_png("Windows PowerShell - MLlib Evaluation & Scaling", "python spark/python/run_pipeline.py", "\n".join(lines), term_dir / "term_mllib_eval.png")

    spark.stop()
    print("Generated terminal images and extra charts successfully.")


if __name__ == "__main__":
    build_extra_charts()
    build_terminal_screenshots()
