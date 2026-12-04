"""
Task 3: Customer-Product Interaction Graph & Co-Purchase Pattern Mining.

Mirrors the native Scala GraphX job (spark/graphx/InteractionGraph.scala) in PySpark
so the full pipeline runs end-to-end in Python:
  1. Bipartite Customer-Product graph (degrees, weighted PageRank, connected components)
  2. Product-Product Co-Purchase graph projection with lift, confidence & Jaccard similarity
  3. Triangle motif discovery (3-product bundle patterns)
  4. Bridge customer & anchor product identification
"""

from __future__ import annotations

import time
from collections import defaultdict
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession, functions as F

from spark_utils import write_dataframe_csv


def _compute_bipartite_pagerank(
    customer_ids: list[int],
    product_ids: list[int],
    edges: list[tuple[int, int, float]],
    damping: float = 0.85,
    iterations: int = 20,
) -> tuple[dict[str, float], dict[str, int], dict[str, int]]:
    """
    Compute undirected weighted PageRank, degrees, and connected components
    on the bipartite customer-product interaction graph.
    Customer node keys use prefix 'C:<id>', Product node keys use 'P:<id>'.
    """
    adj: dict[str, list[tuple[str, float]]] = defaultdict(list)
    all_nodes: set[str] = {f"C:{cid}" for cid in customer_ids} | {f"P:{pid}" for pid in product_ids}

    for cid, pid, w in edges:
        ck = f"C:{cid}"
        pk = f"P:{pid}"
        weight = max(0.01, float(w))
        adj[ck].append((pk, weight))
        adj[pk].append((ck, weight))

    n = max(1, len(all_nodes))
    ranks = {node: 1.0 / n for node in all_nodes}
    out_weights = {node: sum(w for _, w in adj[node]) for node in all_nodes}

    for _ in range(iterations):
        next_ranks = {node: (1.0 - damping) / n for node in all_nodes}
        dangling_mass = sum(ranks[node] for node in all_nodes if out_weights[node] == 0.0)
        dangling_share = damping * dangling_mass / n
        for node in all_nodes:
            next_ranks[node] += dangling_share
            denom = out_weights[node]
            if denom > 0.0:
                share = damping * ranks[node] / denom
                for nbr, w in adj[node]:
                    next_ranks[nbr] += share * w
        ranks = next_ranks

    # Normalize PageRank so average score = 1.0 (matches GraphX convention)
    mean_pr = sum(ranks.values()) / n if n > 0 else 1.0
    norm_ranks = {k: round(v / max(mean_pr, 1e-12), 5) for k, v in ranks.items()}

    # Connected components via BFS
    comp_map: dict[str, int] = {}
    comp_idx = 0
    for node in sorted(all_nodes):
        if node in comp_map:
            continue
        comp_idx += 1
        stack = [node]
        comp_map[node] = comp_idx
        while stack:
            curr = stack.pop()
            for nbr, _ in adj[curr]:
                if nbr not in comp_map:
                    comp_map[nbr] = comp_idx
                    stack.append(nbr)

    degrees = {node: len(adj[node]) for node in all_nodes}
    return norm_ranks, degrees, comp_map


def run_graph_analytics(
    spark: SparkSession,
    interactions: DataFrame,
    customers_clean: DataFrame,
    products_clean: DataFrame,
    processed_dir: str | Path = "data/processed",
) -> dict:
    t0 = time.perf_counter()
    proc_path = Path(processed_dir)

    # 1. Spark-distributed Co-Purchase Projection (Product <-> Product via shared Customers)
    prod_edges = interactions.select(
        F.col("customer_num_id"),
        F.col("product_num_id"),
        F.col("interaction_weight"),
        F.col("purchase_count"),
    ).cache()

    total_customers = max(1, customers_clean.count())

    product_buyer_counts = (
        prod_edges.groupBy("product_num_id")
        .agg(F.countDistinct("customer_num_id").alias("buyer_count"))
        .cache()
    )

    left = prod_edges.alias("a")
    right = prod_edges.alias("b")

    copurchase_spark = (
        left.join(
            right,
            (F.col("a.customer_num_id") == F.col("b.customer_num_id"))
            & (F.col("a.product_num_id") < F.col("b.product_num_id")),
            how="inner",
        )
        .groupBy(
            F.col("a.product_num_id").alias("src_prod_id"),
            F.col("b.product_num_id").alias("dst_prod_id"),
        )
        .agg(
            F.countDistinct("a.customer_num_id").alias("co_purchase_count"),
            F.round(F.sum(F.least(F.col("a.interaction_weight"), F.col("b.interaction_weight"))), 3).alias(
                "shared_affinity_sum"
            ),
        )
        .filter(F.col("co_purchase_count") >= 3)
        .join(
            product_buyer_counts.withColumnRenamed("product_num_id", "src_prod_id").withColumnRenamed(
                "buyer_count", "src_buyers"
            ),
            on="src_prod_id",
            how="inner",
        )
        .join(
            product_buyer_counts.withColumnRenamed("product_num_id", "dst_prod_id").withColumnRenamed(
                "buyer_count", "dst_buyers"
            ),
            on="dst_prod_id",
            how="inner",
        )
        .withColumn("support", F.round(F.col("co_purchase_count") / F.lit(float(total_customers)), 4))
        .withColumn(
            "confidence_src_to_dst",
            F.round(F.col("co_purchase_count") / F.greatest(F.lit(1), F.col("src_buyers")), 4),
        )
        .withColumn(
            "confidence_dst_to_src",
            F.round(F.col("co_purchase_count") / F.greatest(F.lit(1), F.col("dst_buyers")), 4),
        )
        .withColumn(
            "lift",
            F.round(
                (F.col("co_purchase_count") * F.lit(float(total_customers)))
                / F.greatest(F.lit(1.0), F.col("src_buyers") * F.col("dst_buyers")),
                3,
            ),
        )
        .withColumn(
            "jaccard",
            F.round(
                F.col("co_purchase_count")
                / F.greatest(F.lit(1), F.col("src_buyers") + F.col("dst_buyers") - F.col("co_purchase_count")),
                4,
            ),
        )
        .orderBy(F.desc("co_purchase_count"), F.desc("lift"))
        .cache()
    )

    # Collect compact graph edges to compute PageRank, Components, and Triangle Motifs
    cust_ids = [r["customer_num_id"] for r in customers_clean.select("customer_num_id").collect()]
    prod_rows = products_clean.select("product_num_id", "product_id", "title", "category", "price").collect()
    prod_lookup = {r["product_num_id"]: r.asDict() for r in prod_rows}

    bip_edges = [
        (int(r["customer_num_id"]), int(r["product_num_id"]), float(r["interaction_weight"]))
        for r in prod_edges.select("customer_num_id", "product_num_id", "interaction_weight").collect()
    ]

    ranks, degrees, comp_map = _compute_bipartite_pagerank(
        cust_ids, list(prod_lookup.keys()), bip_edges
    )

    # Product co-purchase adjacency for triangle motifs & graph communities
    cop_rows = [r.asDict() for r in copurchase_spark.collect()]
    cop_adj: dict[int, dict[int, dict]] = defaultdict(dict)
    for row in cop_rows:
        u = int(row["src_prod_id"])
        v = int(row["dst_prod_id"])
        cop_adj[u][v] = row
        cop_adj[v][u] = row

    # Discover top 3-product bundle triangles (GraphX triangleCount analog)
    triangle_counts: dict[int, int] = defaultdict(int)
    triads = []
    prod_ids_sorted = sorted(prod_lookup.keys())
    for i, u in enumerate(prod_ids_sorted):
        nbrs_u = sorted(v for v in cop_adj[u] if v > u)
        for j, v in enumerate(nbrs_u):
            for w in nbrs_u[j + 1 :]:
                if w in cop_adj[v]:
                    triangle_counts[u] += 1
                    triangle_counts[v] += 1
                    triangle_counts[w] += 1
                    tri_strength = (
                        cop_adj[u][v]["co_purchase_count"]
                        + cop_adj[u][w]["co_purchase_count"]
                        + cop_adj[v][w]["co_purchase_count"]
                    )
                    triads.append(
                        {
                            "products": [
                                prod_lookup[u]["title"],
                                prod_lookup[v]["title"],
                                prod_lookup[w]["title"],
                            ],
                            "product_ids": [
                                prod_lookup[u]["product_id"],
                                prod_lookup[v]["product_id"],
                                prod_lookup[w]["product_id"],
                            ],
                            "categories": sorted(
                                {
                                    prod_lookup[u]["category"],
                                    prod_lookup[v]["category"],
                                    prod_lookup[w]["category"],
                                }
                            ),
                            "combined_copurchases": int(tri_strength),
                        }
                    )

    triads.sort(key=lambda x: x["combined_copurchases"], reverse=True)

    # Build product graph nodes table
    product_graph_rows = []
    for pid_num, info in prod_lookup.items():
        key = f"P:{pid_num}"
        product_graph_rows.append(
            {
                "product_num_id": pid_num,
                "product_id": info["product_id"],
                "title": info["title"],
                "category": info["category"],
                "price": float(info["price"]),
                "pagerank": ranks.get(key, 0.0),
                "bipartite_degree": degrees.get(key, 0),
                "copurchase_degree": len(cop_adj[pid_num]),
                "triangle_count": int(triangle_counts.get(pid_num, 0)),
                "component_id": int(comp_map.get(key, 1)),
            }
        )
    product_graph_rows.sort(key=lambda r: r["pagerank"], reverse=True)

    # Customer centrality & bridge score (diversity of categories * degree)
    cust_cat_diversity = {
        r["customer_num_id"]: int(r["cat_count"])
        for r in interactions.join(products_clean.select("product_num_id", "category"), on="product_num_id")
        .groupBy("customer_num_id")
        .agg(F.countDistinct("category").alias("cat_count"))
        .collect()
    }
    cust_rows = customers_clean.select(
        "customer_num_id", "customer_id", "full_name", "persona_segment", "city", "loyalty_tier"
    ).collect()
    customer_graph_rows = []
    for r in cust_rows:
        cid_num = int(r["customer_num_id"])
        key = f"C:{cid_num}"
        deg = degrees.get(key, 0)
        cat_div = cust_cat_diversity.get(cid_num, 0)
        customer_graph_rows.append(
            {
                "customer_num_id": cid_num,
                "customer_id": r["customer_id"],
                "full_name": r["full_name"],
                "persona_segment": r["persona_segment"],
                "city": r["city"],
                "loyalty_tier": r["loyalty_tier"],
                "pagerank": ranks.get(key, 0.0),
                "bipartite_degree": deg,
                "category_bridge_span": cat_div,
                "component_id": int(comp_map.get(key, 1)),
            }
        )
    customer_graph_rows.sort(key=lambda r: r["pagerank"], reverse=True)

    # Persist Spark graph tables via JVM-native CSV read (avoids cloudpickle on Python 3.14)
    import pandas as pd

    prod_csv = proc_path / "graph_product_metrics.csv"
    cust_csv = proc_path / "graph_customer_metrics.csv"
    pd.DataFrame(product_graph_rows).to_csv(prod_csv, index=False, encoding="utf-8")
    pd.DataFrame(customer_graph_rows).to_csv(cust_csv, index=False, encoding="utf-8")
    write_dataframe_csv(copurchase_spark, proc_path / "graph_copurchase_edges.csv")

    prod_graph_df = spark.read.option("header", "true").option("inferSchema", "true").csv(str(prod_csv)).cache()
    cust_graph_df = spark.read.option("header", "true").option("inferSchema", "true").csv(str(cust_csv)).cache()

    elapsed = round(time.perf_counter() - t0, 3)

    # Enrich co-purchase edges with product titles for frontend GraphX Explorer
    enriched_edges = []
    for row in cop_rows:
        s = prod_lookup[int(row["src_prod_id"])]
        t = prod_lookup[int(row["dst_prod_id"])]
        enriched_edges.append(
            {
                "source": s["product_id"],
                "target": t["product_id"],
                "source_num_id": int(row["src_prod_id"]),
                "target_num_id": int(row["dst_prod_id"]),
                "source_title": s["title"],
                "target_title": t["title"],
                "source_category": s["category"],
                "target_category": t["category"],
                "co_purchase_count": int(row["co_purchase_count"]),
                "support": float(row["support"]),
                "confidence": float(row["confidence_src_to_dst"]),
                "lift": float(row["lift"]),
                "jaccard": float(row["jaccard"]),
                "cross_category": s["category"] != t["category"],
            }
        )

    num_components = len(set(comp_map.values()))
    avg_degree = round(sum(degrees.values()) / max(1, len(degrees)), 2)

    return {
        "summary": {
            "bipartite_vertices": len(degrees),
            "bipartite_edges": len(bip_edges),
            "copurchase_edges": len(enriched_edges),
            "connected_components": num_components,
            "avg_bipartite_degree": avg_degree,
            "triangle_motifs_found": len(triads),
            "cross_category_bridges": sum(1 for e in enriched_edges if e["cross_category"]),
            "graph_runtime_sec": elapsed,
        },
        "product_nodes": product_graph_rows,
        "customer_nodes": customer_graph_rows,
        "copurchase_edges": enriched_edges,
        "top_triads": triads[:15],
        "product_graph_df": prod_graph_df,
        "customer_graph_df": cust_graph_df,
    }
