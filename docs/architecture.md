# System Architecture — Meridian Goods Distributed Analytics & Recommendation Engine

## 1. Design Principles

1. **Separation of Batch Learning and Online Serving**
   Apache Spark excels at wide-table joins, iterative graph algorithms (GraphX), and distributed matrix factorization (ALS). Serving HTTP requests directly from a JVM Spark driver would add cold-start latency and memory overhead. Instead, Spark persists curated latent item/user factors, graph neighborhoods, and propensity scores into a compact serving bundle consumed by stateless Next.js API routes.

2. **Hybrid Scoring (Collaborative + Graph + Propensity)**
   A single recommender family leaves blind spots:
   - **ALS** captures latent taste across sparse customer–product histories, but struggles with cold-start baskets.
   - **GraphX Co-Purchase & PageRank** surfaces strong structural pairings (`Pour-Over Kettle` -> `Burr Grinder`, `Trail Shoes` -> `Merino Socks`) and influential hub products.
   - **MLlib GBT Propensity** estimates near-term purchase likelihood from RFM recency/frequency/spend and customer/product graph centrality.

   For returning customers, the hybrid score blends normalized ALS affinity (`0.50`), GraphX co-purchase lift (`0.30`), and MLlib purchase propensity (`0.20`). For anonymous or cold-start sessions, the `/api/simulate-basket` endpoint falls back smoothly to item-factor cosine similarity + GraphX co-purchase transition weights.

## 2. Data Flow Across Tasks

### Task 1 — Distributed Infrastructure
- **Compute**: Apache Spark 3.5 (`SparkSession` configured with Adaptive Query Execution `spark.sql.adaptive.enabled=true` and Kryo serialization for GraphX).
- **Storage Layout**: Partitioned columnar datasets (`data/raw` -> `data/processed` -> `web/public/data`).

### Task 2 — Ingestion & Cleaning
- Raw transaction logs intentionally include realistic data quality defects:
  - Null `customer_id` or `product_id` guest drop-offs
  - Negative/zero `quantity` values from cancelled returns
  - Exact duplicate event retries (`event_id` / timestamp collisions)
  - Price outliers and unstandardized casing/whitespace in categories
- PySpark applies deterministic schema casting, deduplication, anomaly filtering, category normalization, and computes customer **RFM (Recency, Frequency, Monetary)** and product velocity aggregates.

### Task 3 — GraphX Customer–Product Interaction Graph
- **Scala GraphX (`InteractionGraph.scala`)**:
  - Encodes customers (`id >= 1_000_000L`) and products (`id < 1_000_000L`) as typed `VertexAttr` nodes in a single property graph `Graph[VertexAttr, InteractionEdge]`.
  - Computes `inDegrees`, `outDegrees`, `pageRank(0.001)`, and `connectedComponents()`.
  - Uses `aggregateMessages` over `EdgeTriplet`s to construct the weighted **Product–Product Co-Purchase Graph**, then runs `triangleCount()` to extract tightly coupled 3-item purchasing motifs.
- **PySpark Graph Engine (`graph_analytics.py`)**:
  - Executes the exact same bipartite projection, iterative power-iteration PageRank, union-find connected components, triangle motif mining, and association lift (`support`, `confidence`, `lift`) directly inside PySpark SQL / RDDs so the pipeline runs seamlessly anywhere PySpark is installed.

### Task 4 — Spark MLlib Models
- **ALS Collaborative Filtering (`pyspark.ml.recommendation.ALS`)**:
  - Implicit feedback formulation (`implicitPrefs=True`) over weighted interaction strength (`log1p(spend) + 1.5 * purchases + 0.5 * views`).
  - Cross-validated across ranks (`[12, 20, 32]`) and regularization (`[0.05, 0.1]`).
- **Purchase Propensity (`pyspark.ml.classification.GBTClassifier`)**:
  - Assembled via `VectorAssembler` + `StandardScaler` inside a Spark `Pipeline` combining customer RFM, customer PageRank, product PageRank, product popularity, and category affinity.

### Task 5 — Evaluation & Scalability Benchmarks
- **Ranking & Error Metrics**: RMSE, MAE, Precision@5/10, Recall@5/10, NDCG@5/10, MAP@10, Catalog Coverage.
- **Classification Metrics**: AUC-ROC, AUC-PR, Accuracy, F1.
- **Scalability Tests**: Benchmarks Spark wall-clock latency across worker parallelism (`local[1]`, `local[2]`, `local[4]`) and dataset scale factors (`1x`, `2x`, `4x`).
