# Meridian Goods — Distributed E-Commerce Analytics & Recommendation Engine

A distributed analytics, graph intelligence, and hybrid recommendation system built on **Apache Spark**, **Spark GraphX**, **Spark MLlib (PySpark)**, and a human-centered **Next.js** storefront & analytics studio.

---

## Why This Architecture?

Most demo recommenders treat shoppers like anonymous IDs (`user_42` -> `item_19`) inside a single Python notebook. In real retail systems, recommendations only earn trust when:

1. **Data ingestion is defensive** — real clickstream and order logs contain cancelled returns, duplicate webhook retries, negative quantities, missing category tags, and price anomalies.
2. **Relationships matter as much as ratings** — two products bought together in the same basket or connected through a tight customer community carry structural signal that matrix factorization alone misses.
3. **Recommendations feel explainable** — shoppers and merchandisers should see *why* a product was surfaced (collaborative latent affinity + co-purchase graph strength + predicted repurchase propensity).
4. **Batch intelligence powers low-latency serving** — Spark crunches historical transactions offline on distributed partitions, while a lightweight web API serves precomputed latent factors, graph neighborhoods, and real-time cold-start basket matching in milliseconds.

---

## System Architecture

```
+-----------------------------------------------------------------------------+
|                        1. RAW DATA & INGESTION LAYER                        |
|   customers.csv  |  products.csv  |  transactions_raw.csv (dirty/messy)     |
+--------------------------------------+--------------------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
|                2. SPARK CLEANING & DISTRIBUTED ETL (PySpark)                |
|  - Schema enforcement & timestamp normalization                             |
|  - Deduplication by order_id + customer_id + product_id                     |
|  - Return/outlier filtering, null imputation, RFM feature aggregation       |
+-------------------+--------------------------------------+------------------+
                    |                                      |
                    v                                      v
+---------------------------------------+  +----------------------------------+
|     3. GRAPHX INTERACTION GRAPH       |  |    4. SPARK MLlib PIPELINES      |
|  - Bipartite Customer-Product Graph   |  |  - Implicit ALS (Rank/Reg tuned) |
|  - PageRank & Degree Centrality       |  |  - GBT Purchase Propensity Model |
|  - Connected Components & Triangles   |  |  - RFM + Graph Feature Vectors   |
|  - Co-Purchase Product Projection     |  |  - Precision@K, NDCG@K, AUC-ROC  |
+-------------------+-------------------+  +----------------+-----------------+
                    |                                       |
                    +-------------------+-------------------+
                                        |
                                        v
+-----------------------------------------------------------------------------+
|              5. CURATED SERVING ARTIFACTS & SCALABILITY BENCHMARKS          |
|    web/public/data/studio_bundle.json  |  reports/metrics & benchmarks      |
+--------------------------------------+--------------------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
|              6. HUMANIZED STOREFRONT & ANALYTICS STUDIO (Next.js)           |
|  - Shopper Lens: Personalized picks with human-readable explanations        |
|  - GraphX Explorer: Interactive co-purchase clusters & centrality inspector |
|  - Spark Lab: Data cleaning audit, MLlib metrics & core scaling charts      |
|  - Live Basket Simulator: Real-time cold-start item-factor + graph engine   |
+-----------------------------------------------------------------------------+
```

---

## Repository Structure

```text
cluster315/
├── data/
│   ├── raw/                     # Generated messy e-commerce CSVs (customers, products, orders)
│   └── processed/               # Cleaned Spark outputs & RFM / audit summaries
├── spark/
│   ├── graphx/                  # Native Scala Apache Spark GraphX project
│   │   ├── build.sbt
│   │   └── src/main/scala/com/meridian/graphx/InteractionGraph.scala
│   └── python/                  # Runnable PySpark pipeline & benchmark suite
│       ├── generate_dataset.py  # Realistic synthetic catalog, personas & messy logs
│       ├── etl_cleaning.py      # Task 2: Ingestion, cleaning, preprocessing & RFM
│       ├── graph_analytics.py   # Task 3: Bipartite & co-purchase graph analytics (PySpark)
│       ├── mllib_recommender.py # Task 4: Spark MLlib ALS + GBT Purchase Propensity
│       ├── evaluate_scale.py    # Task 5: Offline metrics + multi-partition scaling tests
│       └── run_pipeline.py      # End-to-end orchestrator exporting web + report bundles
├── reports/
│   ├── charts/                  # High-res matplotlib charts for docs & slides
│   └── pipeline_summary.json    # Measured Spark runtimes, cleaning audit & ML metrics
├── presentation/
│   ├── build_ppt.py             # Generates the executive PowerPoint deck
│   └── Meridian_Spark_Recommendation_System.pptx
├── web/                         # Humanized Next.js App Router storefront & analytics UI
│   ├── src/app/                 # Pages + /api/* serving routes
│   ├── src/components/          # Warm editorial UI, interactive GraphX & Spark charts
│   └── public/data/             # Curated Spark outputs loaded by API & UI
├── docs/
│   └── architecture.md          # Detailed system design & Spark tuning notes
└── tests/                       # Automated verification for Spark pipeline & serving logic
```

---

## Quick Start

### 1. Run the Apache Spark Pipeline (PySpark)

```bash
pip install -r requirements.txt
python spark/python/run_pipeline.py
```

This executes all 5 tasks end-to-end on local Spark:
- Generates realistic customer personas, curated product catalog, and raw dirty transaction logs.
- Cleans and preprocesses data in PySpark, logging every dropped/repaired anomaly.
- Builds the bipartite customer–product graph and product co-purchase projection (PageRank, degree centrality, connected components, triangle motifs, frequent patterns).
- Trains and tunes Spark MLlib **ALS** (collaborative filtering) and **GBTClassifier** (purchase propensity using RFM + graph features).
- Evaluates RMSE, MAE, Precision@K, Recall@K, NDCG@K, Catalog Coverage, AUC-ROC, and partition/worker scalability, exporting JSON bundles for the web app.

### 2. Run the Native Scala GraphX Job (Spark Submit)

```bash
cd spark/graphx
sbt package
spark-submit \
  --class com.meridian.graphx.InteractionGraph \
  --master "local[*]" \
  target/scala-2.12/meridian-graphx_2.12-1.0.0.jar \
  ../../data/processed ../../data/processed/graphx_scala_out
```

### 3. Generate the PowerPoint Presentation

```bash
python presentation/build_ppt.py
```

### 4. Run the Web Studio Locally

```bash
cd web
npm install
npm run dev
```

Open `http://localhost:3000`.
