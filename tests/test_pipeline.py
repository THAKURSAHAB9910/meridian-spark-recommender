"""Automated verification tests for the Meridian Goods Spark pipeline."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_processed_datasets_exist():
    processed = ROOT / "data" / "processed"
    expected = [
        "customers_clean.csv",
        "products_clean.csv",
        "transactions_clean.csv",
        "interactions_clean.csv",
        "customer_rfm.csv",
        "product_stats.csv",
        "graph_product_metrics.csv",
        "graph_customer_metrics.csv",
        "graph_copurchase_edges.csv",
    ]
    for name in expected:
        p = processed / name
        assert p.exists(), f"Missing processed dataset: {p}"
        assert p.stat().st_size > 100, f"Processed file looks empty: {p}"


def test_pipeline_summary_metrics():
    summary_path = ROOT / "reports" / "pipeline_summary.json"
    assert summary_path.exists(), "reports/pipeline_summary.json missing"
    data = json.loads(summary_path.read_text(encoding="utf-8"))

    audit = data["etl_audit"]
    assert audit["raw_transactions"] > audit["clean_transactions"] > 0
    assert audit["dropped_missing_ids"] > 0
    assert audit["dropped_duplicates"] > 0
    assert audit["dropped_invalid_qty"] > 0

    g = data["graph_summary"]
    assert g["bipartite_vertices"] >= 450
    assert g["copurchase_edges"] > 10
    assert g["triangle_motifs_found"] > 0

    gbt = data["mllib"]["gbt_metrics"]
    assert 0.5 <= gbt["auc_roc"] <= 1.0

    strategies = {s["strategy"]: s for s in data["evaluation"]["strategy_comparison"]}
    assert "Hybrid ALS + GraphX" in strategies
    assert "Popularity Baseline" in strategies


def test_web_bundle_and_ppt_exist():
    bundle_path = ROOT / "web" / "public" / "data" / "studio_bundle.json"
    assert bundle_path.exists(), "web/public/data/studio_bundle.json missing"
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    assert len(bundle["catalog"]) == 42
    assert len(bundle["shoppers"]) >= 12
    for shopper in bundle["shoppers"]:
        assert len(shopper["recommendations"]) > 0
        assert len(shopper["recommendations"][0]["reason"]) > 10

    ppt_path = ROOT / "presentation" / "Meridian_Spark_Recommendation_System.pptx"
    assert ppt_path.exists(), "PowerPoint file missing"
    assert ppt_path.stat().st_size > 50_000
