"""
Task 4: Spark MLlib Recommendation & Purchase Propensity Models.

Implements two complementary Spark MLlib pipelines:
  1. Implicit-Feedback Alternating Least Squares (ALS) with hyperparameter search
     over latent rank & regularization, producing user/item factor embeddings.
  2. Gradient-Boosted Trees (GBTClassifier) inside a Spark ML Pipeline combining
     customer RFM metrics + GraphX centrality + product popularity to predict
     purchase conversion propensity.
"""

from __future__ import annotations

import time
from pathlib import Path

from pyspark.ml import Pipeline
from pyspark.ml.classification import GBTClassifier, RandomForestClassifier
from pyspark.ml.evaluation import BinaryClassificationEvaluator, MulticlassClassificationEvaluator, RegressionEvaluator
from pyspark.ml.feature import StandardScaler, VectorAssembler
from pyspark.ml.recommendation import ALS
from pyspark.sql import DataFrame, SparkSession, functions as F


def train_mllib_models(
    spark: SparkSession,
    interactions: DataFrame,
    tx_clean: DataFrame,
    customer_rfm: DataFrame,
    product_stats: DataFrame,
    product_graph_df: DataFrame,
    customer_graph_df: DataFrame,
) -> dict:
    t0 = time.perf_counter()

    # ------------------------------------------------------------------
    # Part A: ALS Collaborative Filtering (Implicit Feedback)
    # ------------------------------------------------------------------
    als_df = interactions.select(
        F.col("customer_num_id").alias("userId"),
        F.col("product_num_id").alias("itemId"),
        F.col("interaction_weight").alias("rating"),
    ).cache()

    train_als, val_als = als_df.randomSplit([0.8, 0.2], seed=42)
    train_als.cache()
    val_als.cache()

    reg_eval_rmse = RegressionEvaluator(metricName="rmse", labelCol="rating", predictionCol="prediction")
    reg_eval_mae = RegressionEvaluator(metricName="mae", labelCol="rating", predictionCol="prediction")

    best_als_model = None
    best_cfg = None
    best_rmse = float("inf")
    als_tuning_log = []

    for rank in [12, 20, 28]:
        for reg in [0.06, 0.12]:
            t_fit = time.perf_counter()
            als = ALS(
                rank=rank,
                maxIter=12,
                regParam=reg,
                alpha=1.2,
                implicitPrefs=True,
                userCol="userId",
                itemCol="itemId",
                ratingCol="rating",
                coldStartStrategy="drop",
                nonnegative=True,
                seed=42,
            )
            model = als.fit(train_als)
            preds = model.transform(val_als)
            rmse = float(reg_eval_rmse.evaluate(preds))
            mae = float(reg_eval_mae.evaluate(preds))
            fit_sec = round(time.perf_counter() - t_fit, 3)

            als_tuning_log.append(
                {
                    "rank": rank,
                    "reg_param": reg,
                    "val_rmse": round(rmse, 4),
                    "val_mae": round(mae, 4),
                    "fit_time_sec": fit_sec,
                }
            )
            if rmse < best_rmse:
                best_rmse = rmse
                best_als_model = model
                best_cfg = {"rank": rank, "reg_param": reg, "val_rmse": round(rmse, 4), "val_mae": round(mae, 4)}

    # Refit best ALS on full interaction matrix for serving embeddings
    final_als = ALS(
        rank=best_cfg["rank"],
        maxIter=14,
        regParam=best_cfg["reg_param"],
        alpha=1.2,
        implicitPrefs=True,
        userCol="userId",
        itemCol="itemId",
        ratingCol="rating",
        coldStartStrategy="drop",
        nonnegative=True,
        seed=42,
    ).fit(als_df)

    # Extract latent vectors cleanly via Spark DataFrames
    user_factors = {
        int(r["id"]): [round(float(x), 5) for x in r["features"]]
        for r in final_als.userFactors.collect()
    }
    item_factors = {
        int(r["id"]): [round(float(x), 5) for x in r["features"]]
        for r in final_als.itemFactors.collect()
    }

    # Generate top-12 ALS recommendations per user directly in Spark
    top_recs_df = final_als.recommendForAllUsers(12)
    als_user_recs = {}
    for row in top_recs_df.collect():
        uid = int(row["userId"])
        als_user_recs[uid] = [
            {"product_num_id": int(rec["itemId"]), "als_score": round(float(rec["rating"]), 5)}
            for rec in row["recommendations"]
        ]

    # ------------------------------------------------------------------
    # Part B: Spark MLlib Purchase Propensity Classifier (GBT + RF)
    # ------------------------------------------------------------------
    # Label: 1 if customer actually purchased the product, 0 if only viewed/carted without buying
    pair_labels = (
        tx_clean.groupBy("customer_num_id", "product_num_id")
        .agg(
            F.max(F.when(F.col("event_type") == "purchase", 1.0).otherwise(0.0)).alias("label"),
            F.sum(F.when(F.col("event_type") == "view", 1).otherwise(0)).alias("pair_views"),
            F.sum(F.when(F.col("event_type") == "cart", 1).otherwise(0)).alias("pair_carts"),
        )
    )

    feature_df = (
        pair_labels.join(
            customer_rfm.select(
                "customer_num_id", "recency_days", "frequency", "monetary", "avg_order_value", "distinct_products"
            ),
            on="customer_num_id",
            how="inner",
        )
        .join(
            customer_graph_df.select(
                "customer_num_id",
                F.col("pagerank").alias("cust_pagerank"),
                F.col("bipartite_degree").alias("cust_degree"),
                F.col("category_bridge_span"),
            ),
            on="customer_num_id",
            how="inner",
        )
        .join(
            product_stats.select("product_num_id", "price", "avg_rating", "units_sold", "purchase_share"),
            on="product_num_id",
            how="inner",
        )
        .join(
            product_graph_df.select(
                "product_num_id",
                F.col("pagerank").alias("prod_pagerank"),
                F.col("copurchase_degree").alias("prod_copurchase_degree"),
                F.col("triangle_count").alias("prod_triangles"),
            ),
            on="product_num_id",
            how="inner",
        )
        .fillna(0.0)
        .cache()
    )

    feature_cols = [
        "recency_days",
        "frequency",
        "monetary",
        "avg_order_value",
        "distinct_products",
        "cust_pagerank",
        "cust_degree",
        "category_bridge_span",
        "price",
        "avg_rating",
        "units_sold",
        "purchase_share",
        "prod_pagerank",
        "prod_copurchase_degree",
        "prod_triangles",
        "pair_views",
        "pair_carts",
    ]

    train_cls, test_cls = feature_df.randomSplit([0.8, 0.2], seed=42)
    train_cls.cache()
    test_cls.cache()

    assembler = VectorAssembler(inputCols=feature_cols, outputCol="raw_features", handleInvalid="keep")
    scaler = StandardScaler(inputCol="raw_features", outputCol="features", withMean=True, withStd=True)

    gbt = GBTClassifier(featuresCol="features", labelCol="label", maxIter=25, maxDepth=4, seed=42)
    rf = RandomForestClassifier(featuresCol="features", labelCol="label", numTrees=35, maxDepth=5, seed=42)

    gbt_pipeline = Pipeline(stages=[assembler, scaler, gbt])
    rf_pipeline = Pipeline(stages=[assembler, scaler, rf])

    gbt_model = gbt_pipeline.fit(train_cls)
    rf_model = rf_pipeline.fit(train_cls)

    gbt_preds = gbt_model.transform(test_cls).cache()
    rf_preds = rf_model.transform(test_cls).cache()

    auc_roc_eval = BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderROC")
    auc_pr_eval = BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderPR")
    acc_eval = MulticlassClassificationEvaluator(labelCol="label", predictionCol="prediction", metricName="accuracy")
    f1_eval = MulticlassClassificationEvaluator(labelCol="label", predictionCol="prediction", metricName="f1")

    gbt_metrics = {
        "model": "GBTClassifier",
        "auc_roc": round(float(auc_roc_eval.evaluate(gbt_preds)), 4),
        "auc_pr": round(float(auc_pr_eval.evaluate(gbt_preds)), 4),
        "accuracy": round(float(acc_eval.evaluate(gbt_preds)), 4),
        "f1": round(float(f1_eval.evaluate(gbt_preds)), 4),
    }
    rf_metrics = {
        "model": "RandomForestClassifier",
        "auc_roc": round(float(auc_roc_eval.evaluate(rf_preds)), 4),
        "auc_pr": round(float(auc_pr_eval.evaluate(rf_preds)), 4),
        "accuracy": round(float(acc_eval.evaluate(rf_preds)), 4),
        "f1": round(float(f1_eval.evaluate(rf_preds)), 4),
    }

    # Feature importances from GBT stage
    gbt_stage = gbt_model.stages[-1]
    importances = [
        {"feature": col, "importance": round(float(imp), 4)}
        for col, imp in zip(feature_cols, gbt_stage.featureImportances.toArray())
    ]
    importances.sort(key=lambda x: x["importance"], reverse=True)

    # Customer-level average purchase propensity score using trained GBT
    all_scored = gbt_model.transform(feature_df)
    # Extract probability of class 1 without Python UDF via vector_to_array
    from pyspark.ml.functions import vector_to_array

    cust_propensity_rows = (
        all_scored.withColumn("prob_arr", vector_to_array(F.col("probability")))
        .withColumn("propensity", F.col("prob_arr")[1])
        .groupBy("customer_num_id")
        .agg(F.round(F.avg("propensity"), 4).alias("avg_purchase_propensity"))
        .collect()
    )
    customer_propensity = {int(r["customer_num_id"]): float(r["avg_purchase_propensity"]) for r in cust_propensity_rows}

    elapsed = round(time.perf_counter() - t0, 3)

    return {
        "best_als_config": best_cfg,
        "als_tuning_log": als_tuning_log,
        "train_als": train_als,
        "val_als": val_als,
        "best_als_model": best_als_model,
        "final_als_model": final_als,
        "user_factors": user_factors,
        "item_factors": item_factors,
        "als_user_recs": als_user_recs,
        "gbt_metrics": gbt_metrics,
        "rf_metrics": rf_metrics,
        "feature_importances": importances[:10],
        "customer_propensity": customer_propensity,
        "mllib_runtime_sec": elapsed,
    }
