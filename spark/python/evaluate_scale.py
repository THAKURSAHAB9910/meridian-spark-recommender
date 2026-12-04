"""
Task 5: Recommendation Quality Evaluation & Distributed Scalability Experiments.

Measures:
  - Ranking metrics on held-out 20% interactions (Precision@K, Recall@K, NDCG@K, MAP@K, Coverage)
  - Hybrid ALS + GraphX Co-Purchase vs. ALS-only vs. Popularity Baseline comparison
  - ALS Rank sensitivity curve (rank = 8, 16, 24, 32)
  - Spark Core Scaling (local[1], local[2], local[4]) and Data Volume Scaling (1x, 2x, 4x)
"""

from __future__ import annotations

import math
import time
from collections import defaultdict

from pyspark.ml.recommendation import ALS
from pyspark.ml.evaluation import RegressionEvaluator
from pyspark.sql import DataFrame, SparkSession, functions as F

from spark_utils import create_spark_session


def _ndcg_at_k(recommended: list[int], relevant: set[int], k: int) -> float:
    if not relevant:
        return 0.0
    dcg = 0.0
    for idx, item in enumerate(recommended[:k]):
        if item in relevant:
            dcg += 1.0 / math.log2(idx + 2)
    ideal_hits = min(k, len(relevant))
    idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_hits))
    return dcg / idcg if idcg > 0 else 0.0


def _ap_at_k(recommended: list[int], relevant: set[int], k: int) -> float:
    if not relevant:
        return 0.0
    hits = 0
    score = 0.0
    for idx, item in enumerate(recommended[:k]):
        if item in relevant:
            hits += 1
            score += hits / (idx + 1)
    return score / min(len(relevant), k)


def evaluate_recommenders(
    train_als: DataFrame,
    val_als: DataFrame,
    best_als_model,
    copurchase_edges: list[dict],
    total_products: int,
) -> dict:
    # Build ground truth held-out sets per user
    val_ground_truth: dict[int, set[int]] = defaultdict(set)
    for r in val_als.select("userId", "itemId").collect():
        val_ground_truth[int(r["userId"])].add(int(r["itemId"]))

    train_seen: dict[int, set[int]] = defaultdict(set)
    pop_counts: dict[int, int] = defaultdict(int)
    for r in train_als.select("userId", "itemId").collect():
        uid = int(r["userId"])
        iid = int(r["itemId"])
        train_seen[uid].add(iid)
        pop_counts[iid] += 1

    pop_ranking = [pid for pid, _ in sorted(pop_counts.items(), key=lambda x: x[1], reverse=True)]

    # Co-purchase lookup for hybrid reranking
    cop_neighbors: dict[int, list[tuple[int, float]]] = defaultdict(list)
    for edge in copurchase_edges:
        s = int(edge["source_num_id"])
        t = int(edge["target_num_id"])
        score = float(edge["co_purchase_count"]) * float(edge["lift"])
        cop_neighbors[s].append((t, score))
        cop_neighbors[t].append((s, score))

    # Predict top-25 candidates per user from ALS
    als_recs_df = best_als_model.recommendForAllUsers(25)
    als_candidates: dict[int, list[tuple[int, float]]] = {}
    for row in als_recs_df.collect():
        uid = int(row["userId"])
        als_candidates[uid] = [(int(r["itemId"]), float(r["rating"])) for r in row["recommendations"]]

    def _score_strategy(name: str, ranking_fn) -> dict:
        p5, p10, r5, r10, n5, n10, map10 = [], [], [], [], [], [], []
        covered_items: set[int] = set()
        for uid, rel in val_ground_truth.items():
            if not rel:
                continue
            recs = ranking_fn(uid)
            covered_items.update(recs[:10])
            hits5 = len(set(recs[:5]) & rel)
            hits10 = len(set(recs[:10]) & rel)
            p5.append(hits5 / 5.0)
            p10.append(hits10 / 10.0)
            r5.append(hits5 / len(rel))
            r10.append(hits10 / len(rel))
            n5.append(_ndcg_at_k(recs, rel, 5))
            n10.append(_ndcg_at_k(recs, rel, 10))
            map10.append(_ap_at_k(recs, rel, 10))

        cnt = max(1, len(p10))
        return {
            "strategy": name,
            "precision_at_5": round(sum(p5) / cnt, 4),
            "precision_at_10": round(sum(p10) / cnt, 4),
            "recall_at_5": round(sum(r5) / cnt, 4),
            "recall_at_10": round(sum(r10) / cnt, 4),
            "ndcg_at_5": round(sum(n5) / cnt, 4),
            "ndcg_at_10": round(sum(n10) / cnt, 4),
            "map_at_10": round(sum(map10) / cnt, 4),
            "catalog_coverage_pct": round((len(covered_items) / max(1, total_products)) * 100.0, 2),
        }

    def pop_fn(uid: int) -> list[int]:
        seen = train_seen.get(uid, set())
        return [p for p in pop_ranking if p not in seen][:10]

    def als_fn(uid: int) -> list[int]:
        seen = train_seen.get(uid, set())
        return [p for p, _ in als_candidates.get(uid, []) if p not in seen][:10]

    def hybrid_fn(uid: int) -> list[int]:
        seen = train_seen.get(uid, set())
        scores: dict[int, float] = defaultdict(float)
        cands = als_candidates.get(uid, [])
        max_als = max([s for _, s in cands], default=1.0) or 1.0
        for pid, s in cands:
            if pid not in seen:
                scores[pid] += 0.65 * (s / max_als)

        graph_boost: dict[int, float] = defaultdict(float)
        for bought_pid in seen:
            for nbr, gscore in cop_neighbors.get(bought_pid, []):
                if nbr not in seen:
                    graph_boost[nbr] += gscore
        max_g = max(graph_boost.values(), default=1.0) or 1.0
        for pid, gs in graph_boost.items():
            scores[pid] += 0.35 * (gs / max_g)

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [pid for pid, _ in ranked[:10]]

    comparison = [
        _score_strategy("Popularity Baseline", pop_fn),
        _score_strategy("Spark MLlib ALS", als_fn),
        _score_strategy("Hybrid ALS + GraphX", hybrid_fn),
    ]

    # Rank sensitivity experiment (ranks 8, 16, 24, 32)
    reg_eval = RegressionEvaluator(metricName="rmse", labelCol="rating", predictionCol="prediction")
    rank_curve = []
    for r in [8, 16, 24, 32]:
        t_start = time.perf_counter()
        m = ALS(
            rank=r,
            maxIter=10,
            regParam=0.08,
            alpha=1.2,
            implicitPrefs=True,
            userCol="userId",
            itemCol="itemId",
            ratingCol="rating",
            coldStartStrategy="drop",
            nonnegative=True,
            seed=42,
        ).fit(train_als)
        rmse = float(reg_eval.evaluate(m.transform(val_als)))
        recs_df = m.recommendForAllUsers(15)
        tmp_cands = {
            int(row["userId"]): [int(x["itemId"]) for x in row["recommendations"]]
            for row in recs_df.collect()
        }
        p10_vals, ndcg10_vals = [], []
        for uid, rel in val_ground_truth.items():
            seen = train_seen.get(uid, set())
            top10 = [p for p in tmp_cands.get(uid, []) if p not in seen][:10]
            p10_vals.append(len(set(top10) & rel) / 10.0)
            ndcg10_vals.append(_ndcg_at_k(top10, rel, 10))
        rank_curve.append(
            {
                "rank": r,
                "rmse": round(rmse, 4),
                "precision_at_10": round(sum(p10_vals) / max(1, len(p10_vals)), 4),
                "ndcg_at_10": round(sum(ndcg10_vals) / max(1, len(ndcg10_vals)), 4),
                "fit_time_sec": round(time.perf_counter() - t_start, 3),
            }
        )

    return {
        "strategy_comparison": comparison,
        "rank_sensitivity": rank_curve,
    }


def run_scalability_benchmarks(interactions_path: str) -> dict:
    """
    Measure actual Spark processing time across:
      1. Worker parallelism: local[1], local[2], local[4]
      2. Dataset volume scale: 1x, 2x, 4x replicated transactions
    """
    # Note: SparkContext in a single JVM process cannot change master cleanly without stopping first.
    # Here we run distinct SparkSessions sequentially for genuine timing.
    core_scaling = []
    for cores in [1, 2, 4]:
        s = create_spark_session(
            app_name=f"ScaleTest-{cores}cores",
            master=f"local[{cores}]",
            shuffle_partitions=max(4, cores * 2),
        )
        t0 = time.perf_counter()
        df = s.read.option("header", "true").csv(interactions_path).select(
            F.col("customer_num_id").cast("int").alias("userId"),
            F.col("product_num_id").cast("int").alias("itemId"),
            F.col("interaction_weight").cast("double").alias("rating"),
        )
        # Replicate 3x to ensure non-trivial distributed workload across partitions
        expanded = df.union(df.withColumn("userId", F.col("userId") + 1000)).union(
            df.withColumn("userId", F.col("userId") + 2000)
        ).repartition(max(4, cores * 2)).cache()
        row_cnt = expanded.count()
        _ = (
            ALS(
                rank=16,
                maxIter=8,
                regParam=0.08,
                implicitPrefs=True,
                userCol="userId",
                itemCol="itemId",
                ratingCol="rating",
                seed=42,
            )
            .fit(expanded)
            .recommendForAllUsers(10)
            .count()
        )
        elapsed = round(time.perf_counter() - t0, 3)
        core_scaling.append(
            {
                "workers": f"local[{cores}]",
                "cores": cores,
                "records_processed": int(row_cnt),
                "runtime_sec": elapsed,
            }
        )
        s.stop()

    base_time = core_scaling[0]["runtime_sec"]
    for item in core_scaling:
        item["speedup"] = round(base_time / max(0.01, item["runtime_sec"]), 2)

    # Volume scaling on local[4]
    s_vol = create_spark_session(app_name="VolumeScaleTest", master="local[4]", shuffle_partitions=8)
    base_df = s_vol.read.option("header", "true").csv(interactions_path).select(
        F.col("customer_num_id").cast("int").alias("userId"),
        F.col("product_num_id").cast("int").alias("itemId"),
        F.col("interaction_weight").cast("double").alias("rating"),
    ).cache()
    base_cnt = base_df.count()

    volume_scaling = []
    for mult in [1, 2, 4]:
        t0 = time.perf_counter()
        work_df = base_df
        for offset in range(1, mult):
            work_df = work_df.union(base_df.withColumn("userId", F.col("userId") + (offset * 1000)))
        work_df = work_df.repartition(8).cache()
        cnt = work_df.count()
        _ = (
            ALS(
                rank=16,
                maxIter=8,
                regParam=0.08,
                implicitPrefs=True,
                userCol="userId",
                itemCol="itemId",
                ratingCol="rating",
                seed=42,
            )
            .fit(work_df)
            .itemFactors.count()
        )
        elapsed = round(time.perf_counter() - t0, 3)
        volume_scaling.append(
            {
                "scale_label": f"{mult}x",
                "records": int(cnt),
                "runtime_sec": elapsed,
                "throughput_rec_per_sec": round(cnt / max(0.01, elapsed), 1),
            }
        )
    s_vol.stop()

    return {
        "core_scaling": core_scaling,
        "volume_scaling": volume_scaling,
        "base_interaction_count": int(base_cnt),
    }
