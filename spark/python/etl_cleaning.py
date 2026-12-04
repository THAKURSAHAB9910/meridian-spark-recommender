"""
Task 2: Distributed Data Ingestion, Cleaning, Preprocessing & Analysis (PySpark).

Reads raw customer, product, and messy transaction logs into Spark DataFrames,
executes defensive data-quality filters, normalizes timestamps & categories,
computes RFM customer metrics + product velocity, and exports a detailed cleaning audit.
"""

from __future__ import annotations

import time
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession, functions as F
from pyspark.sql.types import DoubleType, IntegerType

from spark_utils import write_dataframe_csv


def run_etl_cleaning(
    spark: SparkSession,
    raw_dir: str | Path = "data/raw",
    processed_dir: str | Path = "data/processed",
) -> dict:
    t0 = time.perf_counter()
    raw_path = Path(raw_dir)
    proc_path = Path(processed_dir)
    proc_path.mkdir(parents=True, exist_ok=True)

    # 1. Ingest raw CSVs
    customers_raw = spark.read.option("header", "true").csv(str(raw_path / "customers_raw.csv"))
    products_raw = spark.read.option("header", "true").csv(str(raw_path / "products_raw.csv"))
    tx_raw = spark.read.option("header", "true").csv(str(raw_path / "transactions_raw.csv"))

    raw_tx_count = tx_raw.count()

    # 2. Clean products (normalize category casing & whitespace, cast numeric columns)
    category_map = F.create_map(
        F.lit("coffee & kitchen"), F.lit("Coffee & Kitchen"),
        F.lit("workspace & desk"), F.lit("Workspace & Desk"),
        F.lit("trail & wellness"), F.lit("Trail & Wellness"),
        F.lit("audio & focus"), F.lit("Audio & Focus"),
        F.lit("home & living"), F.lit("Home & Living"),
        F.lit("travel & carry"), F.lit("Travel & Carry"),
    )

    products_clean = (
        products_raw.withColumn("product_num_id", F.col("product_num_id").cast(IntegerType()))
        .withColumn("price", F.col("price").cast(DoubleType()))
        .withColumn("avg_rating", F.col("avg_rating").cast(DoubleType()))
        .withColumn("cat_norm", F.lower(F.trim(F.col("category"))))
        .withColumn(
            "category",
            F.coalesce(category_map[F.col("cat_norm")], F.initcap(F.trim(F.col("category")))),
        )
        .drop("cat_norm")
        .cache()
    )

    # 3. Clean customers
    customers_clean = (
        customers_raw.withColumn("customer_num_id", F.col("customer_num_id").cast(IntegerType()))
        .withColumn("full_name", F.trim(F.col("full_name")))
        .withColumn("city", F.trim(F.col("city")))
        .withColumn("signup_date", F.to_date(F.col("signup_date"), "yyyy-MM-dd"))
        .cache()
    )

    # 4. Clean transactions with stepwise audit tracking
    tx_typed = (
        tx_raw.withColumn("quantity", F.col("quantity").cast(IntegerType()))
        .withColumn("unit_price", F.col("unit_price").cast(DoubleType()))
        .withColumn("rating", F.col("rating").cast(DoubleType()))
        .withColumn(
            "parsed_ts",
            F.coalesce(
                F.to_timestamp(F.col("event_timestamp"), "yyyy-MM-dd HH:mm:ss"),
                F.to_timestamp(F.col("event_timestamp"), "dd/MM/yyyy HH:mm"),
            ),
        )
        .cache()
    )

    missing_ids_df = tx_typed.filter(
        F.col("customer_id").isNull()
        | (F.trim(F.col("customer_id")) == "")
        | F.col("product_id").isNull()
        | (F.trim(F.col("product_id")) == "")
    )
    dropped_missing_ids = missing_ids_df.count()

    tx_with_ids = tx_typed.filter(
        F.col("customer_id").isNotNull()
        & (F.trim(F.col("customer_id")) != "")
        & F.col("product_id").isNotNull()
        & (F.trim(F.col("product_id")) != "")
    )

    count_after_nulls = tx_with_ids.count()
    tx_dedup = tx_with_ids.dropDuplicates(["transaction_id", "order_id", "customer_id", "product_id"])
    count_after_dedup = tx_dedup.count()
    dropped_duplicates = count_after_nulls - count_after_dedup

    tx_valid_qty = tx_dedup.filter(F.col("quantity") > 0)
    count_after_qty = tx_valid_qty.count()
    dropped_invalid_qty = count_after_dedup - count_after_qty

    tx_valid_price = tx_valid_qty.filter((F.col("unit_price") > 0.0) & (F.col("unit_price") <= 2500.0))
    count_after_price = tx_valid_price.count()
    dropped_price_outliers = count_after_qty - count_after_price

    # Join numeric IDs & category metadata in Spark
    tx_clean = (
        tx_valid_price.join(
            customers_clean.select("customer_id", "customer_num_id", "persona_segment", "loyalty_tier"),
            on="customer_id",
            how="inner",
        )
        .join(
            products_clean.select("product_id", "product_num_id", "title", "category"),
            on="product_id",
            how="inner",
        )
        .withColumn("line_total", F.round(F.col("quantity") * F.col("unit_price"), 2))
        .withColumn("event_month", F.date_format(F.col("parsed_ts"), "yyyy-MM"))
        .cache()
    )
    clean_tx_count = tx_clean.count()

    # 5. Build Customer-Product Interaction Matrix for GraphX & ALS
    interactions = (
        tx_clean.groupBy("customer_num_id", "customer_id", "product_num_id", "product_id")
        .agg(
            F.sum(F.when(F.col("event_type") == "purchase", F.col("quantity")).otherwise(0)).alias("purchase_count"),
            F.sum(F.when(F.col("event_type") == "cart", 1).otherwise(0)).alias("cart_count"),
            F.sum(F.when(F.col("event_type") == "view", 1).otherwise(0)).alias("view_count"),
            F.round(
                F.sum(F.when(F.col("event_type") == "purchase", F.col("line_total")).otherwise(0.0)),
                2,
            ).alias("total_spend"),
            F.round(F.avg("rating"), 2).alias("avg_given_rating"),
            F.max("parsed_ts").alias("last_interaction_ts"),
        )
        .withColumn(
            "interaction_weight",
            F.round(
                F.log1p(F.col("total_spend"))
                + (F.col("purchase_count") * 1.5)
                + (F.col("cart_count") * 0.6)
                + (F.col("view_count") * 0.2),
                4,
            ),
        )
        .filter(F.col("interaction_weight") > 0)
        .cache()
    )

    # 6. Distributed RFM Analysis per Customer
    max_ts_row = tx_clean.agg(F.max("parsed_ts").alias("max_ts")).collect()[0]
    ref_ts = max_ts_row["max_ts"]

    purchases_only = tx_clean.filter(F.col("event_type") == "purchase")
    customer_rfm = (
        customers_clean.join(
            purchases_only.groupBy("customer_num_id").agg(
                F.countDistinct("order_id").alias("frequency"),
                F.round(F.sum("line_total"), 2).alias("monetary"),
                F.sum("quantity").alias("total_units"),
                F.countDistinct("product_id").alias("distinct_products"),
                F.max("parsed_ts").alias("last_purchase_ts"),
            ),
            on="customer_num_id",
            how="left",
        )
        .fillna({"frequency": 0, "monetary": 0.0, "total_units": 0, "distinct_products": 0})
        .withColumn(
            "recency_days",
            F.coalesce(F.datediff(F.lit(ref_ts), F.col("last_purchase_ts")), F.lit(200)),
        )
        .withColumn(
            "avg_order_value",
            F.when(F.col("frequency") > 0, F.round(F.col("monetary") / F.col("frequency"), 2)).otherwise(0.0),
        )
        .withColumn(
            "rfm_tier",
            F.when((F.col("recency_days") <= 35) & (F.col("monetary") >= 450), F.lit("Champion"))
            .when((F.col("frequency") >= 4) & (F.col("monetary") >= 250), F.lit("Loyal"))
            .when(F.col("recency_days") <= 45, F.lit("Active"))
            .otherwise(F.lit("At-Risk")),
        )
        .cache()
    )

    # 7. Distributed Product Velocity & Conversion Metrics
    product_stats = (
        products_clean.join(
            tx_clean.groupBy("product_num_id").agg(
                F.sum(F.when(F.col("event_type") == "purchase", F.col("quantity")).otherwise(0)).alias("units_sold"),
                F.round(
                    F.sum(F.when(F.col("event_type") == "purchase", F.col("line_total")).otherwise(0.0)),
                    2,
                ).alias("total_revenue"),
                F.countDistinct(
                    F.when(F.col("event_type") == "purchase", F.col("customer_id"))
                ).alias("unique_buyers"),
                F.sum(F.when(F.col("event_type") == "view", 1).otherwise(0)).alias("views"),
                F.sum(F.when(F.col("event_type") == "cart", 1).otherwise(0)).alias("carts"),
                F.sum(F.when(F.col("event_type") == "purchase", 1).otherwise(0)).alias("purchases"),
            ),
            on="product_num_id",
            how="left",
        )
        .fillna({"units_sold": 0, "total_revenue": 0.0, "unique_buyers": 0, "views": 0, "carts": 0, "purchases": 0})
        .withColumn(
            "purchase_share",
            F.round(
                F.col("purchases") / F.greatest(F.lit(1), F.col("views") + F.col("carts") + F.col("purchases")),
                4,
            ),
        )
        .cache()
    )

    # 8. Category & Monthly aggregations for analytics views
    category_summary = (
        purchases_only.groupBy("category")
        .agg(
            F.round(F.sum("line_total"), 2).alias("revenue"),
            F.sum("quantity").alias("units"),
            F.countDistinct("customer_id").alias("buyers"),
            F.countDistinct("order_id").alias("orders"),
        )
        .orderBy(F.desc("revenue"))
        .toPandas()
        .to_dict(orient="records")
    )

    monthly_summary = (
        purchases_only.groupBy("event_month")
        .agg(
            F.round(F.sum("line_total"), 2).alias("revenue"),
            F.countDistinct("order_id").alias("orders"),
            F.countDistinct("customer_id").alias("active_customers"),
        )
        .orderBy("event_month")
        .toPandas()
        .to_dict(orient="records")
    )

    # Persist cleaned tables
    write_dataframe_csv(customers_clean, proc_path / "customers_clean.csv")
    write_dataframe_csv(products_clean, proc_path / "products_clean.csv")
    write_dataframe_csv(tx_clean, proc_path / "transactions_clean.csv")
    write_dataframe_csv(interactions, proc_path / "interactions_clean.csv")
    write_dataframe_csv(customer_rfm, proc_path / "customer_rfm.csv")
    write_dataframe_csv(product_stats, proc_path / "product_stats.csv")

    elapsed = round(time.perf_counter() - t0, 3)

    audit = {
        "raw_transactions": int(raw_tx_count),
        "clean_transactions": int(clean_tx_count),
        "dropped_total": int(raw_tx_count - clean_tx_count),
        "dropped_missing_ids": int(dropped_missing_ids),
        "dropped_duplicates": int(dropped_duplicates),
        "dropped_invalid_qty": int(dropped_invalid_qty),
        "dropped_price_outliers": int(dropped_price_outliers),
        "retention_rate_pct": round((clean_tx_count / max(1, raw_tx_count)) * 100.0, 2),
        "unique_customers": int(customers_clean.count()),
        "unique_products": int(products_clean.count()),
        "interaction_edges": int(interactions.count()),
        "category_summary": category_summary,
        "monthly_summary": monthly_summary,
        "etl_runtime_sec": elapsed,
    }
    return {
        "audit": audit,
        "customers_clean": customers_clean,
        "products_clean": products_clean,
        "tx_clean": tx_clean,
        "interactions": interactions,
        "customer_rfm": customer_rfm,
        "product_stats": product_stats,
    }
