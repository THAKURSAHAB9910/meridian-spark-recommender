"""
Generate the INT315 Cluster Computing Project Report PDF in the exact academic
style and layout of the reference report, populated with real Spark metrics,
source code, terminal outputs, matplotlib charts, and live Vercel screenshots.
"""

from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent

# Palette matching the reference INT315 report
FOREST = colors.HexColor("#1B4332")
FOREST_MED = colors.HexColor("#2D5A44")
INK = colors.HexColor("#1F2328")
MUTED = colors.HexColor("#59636E")
BORDER = colors.HexColor("#D0D7DE")
ROW_ALT = colors.HexColor("#F4F8F6")
CODE_BG = colors.HexColor("#F6F8FA")


def _draw_running_chrome(canvas, doc, is_first: bool = False) -> None:
    canvas.saveState()
    page_w, page_h = A4
    margin = 46

    if not is_first:
        # Running header
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(margin, page_h - 32, "INT315 – Cluster Computing Project Report")
        canvas.drawRightString(page_w - margin, page_h - 32, f"Page {doc.page}")
        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.6)
        canvas.line(margin, page_h - 38, page_w - margin, page_h - 38)

    # Running footer
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.6)
    canvas.line(margin, 40, page_w - margin, 40)
    canvas.setFont("Helvetica", 8.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(margin, 26, "INT315 – Cluster Computing Project Report")
    canvas.drawRightString(page_w - margin, 26, f"Page {doc.page}")
    canvas.restoreState()


def _on_first_page(canvas, doc):
    _draw_running_chrome(canvas, doc, is_first=True)


def _on_later_pages(canvas, doc):
    _draw_running_chrome(canvas, doc, is_first=False)


def _scaled_image(path: Path, max_w: float, max_h: float) -> Image:
    from PIL import Image as PILImage

    with PILImage.open(path) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    img = Image(str(path), width=iw * ratio, height=ih * ratio)
    img.hAlign = "CENTER"
    return img


def _code_box(code_text: str, code_style: ParagraphStyle, width: float) -> Table:
    pre = Preformatted(code_text.strip("\n"), code_style)
    tbl = Table([[pre]], colWidths=[width])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), CODE_BG),
                ("BOX", (0, 0), (-1, -1), 0.7, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return tbl


def _styled_table(rows: list[list], col_widths: list[float], dark_header: bool = True) -> Table:
    tbl = Table(rows, colWidths=col_widths, repeatRows=1 if dark_header else 0)
    cmds = [
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.55, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 3.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.8),
    ]
    if dark_header:
        cmds.extend(
            [
                ("BACKGROUND", (0, 0), (-1, 0), FOREST),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
            ]
        )
    else:
        cmds.extend(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, 0), (0, -1), INK),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, ROW_ALT]),
            ]
        )
    tbl.setStyle(TableStyle(cmds))
    return tbl


def build_pdf(
    browser_screenshots: list[Path] | None = None,
    output_path: str | Path = "reports/INT315_ECommerce_Recommendation_System_Vishesh_Tomar.pdf",
) -> Path:
    summary = json.loads((ROOT / "reports" / "pipeline_summary.json").read_text(encoding="utf-8"))
    bundle = json.loads((ROOT / "web" / "public" / "data" / "studio_bundle.json").read_text(encoding="utf-8"))

    audit = summary["etl_audit"]
    gs = summary["graph_summary"]
    mllib = summary["mllib"]
    ev = summary["evaluation"]
    sc = summary["scalability"]

    out_pdf = ROOT / output_path
    out_pdf.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(out_pdf),
        pagesize=A4,
        leftMargin=46,
        rightMargin=46,
        topMargin=54,
        bottomMargin=52,
        title="INT315 Cluster Computing Project Report - E-Commerce Recommendation System",
        author="Vishesh Tomar",
    )
    usable_w = A4[0] - 92

    base = getSampleStyleSheet()
    s_kicker = ParagraphStyle("Kicker", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=11, leading=14, alignment=TA_CENTER, textColor=INK)
    s_cover_title = ParagraphStyle("CoverTitle", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=22, leading=27, alignment=TA_CENTER, textColor=FOREST)
    s_cover_sub = ParagraphStyle("CoverSub", parent=base["Normal"], fontName="Helvetica", fontSize=11.5, leading=15, alignment=TA_CENTER, textColor=FOREST_MED)
    s_h1 = ParagraphStyle("H1", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=13.5, leading=17, spaceBefore=7, spaceAfter=4, textColor=FOREST)
    s_h2 = ParagraphStyle("H2", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=10.5, leading=13.5, spaceBefore=5, spaceAfter=2, textColor=INK)
    s_body = ParagraphStyle("Body", parent=base["Normal"], fontName="Helvetica", fontSize=9.1, leading=12.6, spaceAfter=3.5, alignment=TA_JUSTIFY, textColor=INK)
    s_bullet = ParagraphStyle("Bullet", parent=base["Normal"], fontName="Helvetica", fontSize=8.9, leading=12.0, leftIndent=11, spaceAfter=1.8, textColor=INK)
    s_caption = ParagraphStyle("Caption", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=9.0, leading=12.0, spaceBefore=4, spaceAfter=3, textColor=INK)
    s_code = ParagraphStyle("Code", parent=base["Normal"], fontName="Courier", fontSize=7.4, leading=9.6, textColor=INK)
    s_tbl = ParagraphStyle("TblCell", parent=base["Normal"], fontName="Helvetica", fontSize=8.5, leading=11.5, textColor=INK)
    s_tbl_b = ParagraphStyle("TblCellB", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8.5, leading=11.5, textColor=INK)

    story = []

    # ==================================================================
    # PAGE 1: COVER PAGE
    # ==================================================================
    story.append(Spacer(1, 24))
    story.append(Paragraph("INT315 – CLUSTER COMPUTING", s_kicker))
    story.append(Spacer(1, 18))
    story.append(Paragraph("SAMPLE QUESTION 2:<br/>E-COMMERCE RECOMMENDATION SYSTEM", s_cover_title))
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "Distributed Analytics, Customer–Product Graph Mining, and Hybrid Recommendations<br/>Using Apache Spark, GraphX & Spark MLlib",
            s_cover_sub,
        )
    )
    story.append(Spacer(1, 28))

    proj_table_rows = [
        [Paragraph("Project", s_tbl_b), Paragraph("Sample Question 2: E-Commerce Recommendation System (Meridian Goods)", s_tbl)],
        [Paragraph("Context", s_tbl_b), Paragraph("Analyze customer–product relationships and generate explainable recommendations", s_tbl)],
        [Paragraph("Framework", s_tbl_b), Paragraph("Apache Spark 3.5.10 / PySpark + Spark GraphX (Scala 2.12)", s_tbl)],
        [Paragraph("Programming Languages", s_tbl_b), Paragraph("Python 3.14, Scala 2.12, TypeScript (Next.js 14 Serving Studio)", s_tbl)],
        [Paragraph("Machine Learning & Graph", s_tbl_b), Paragraph("Spark MLlib Implicit ALS, GBTClassifier, RandomForest, GraphX PageRank & Triangles", s_tbl)],
        [Paragraph("Dataset", s_tbl_b), Paragraph(f"Meridian Goods E-Commerce Logs ({audit['raw_transactions']:,} raw -> {audit['clean_transactions']:,} verified events, 450 customers, 42 SKUs)", s_tbl)],
        [Paragraph("Live Deployment", s_tbl_b), Paragraph("GitHub: github.com/THAKURSAHAB9910/meridian-spark-recommender | Vercel: meridian-spark-recommender.vercel.app", s_tbl)],
    ]
    story.append(_styled_table(proj_table_rows, [135, usable_w - 135], dark_header=False))
    story.append(Spacer(1, 24))

    student_table_rows = [
        [Paragraph("Student Name", s_tbl_b), Paragraph("<b>Vishesh Tomar</b>", s_tbl)],
        [Paragraph("Registration Number", s_tbl_b), Paragraph("12312821", s_tbl)],
        [Paragraph("Roll Number", s_tbl_b), Paragraph("57", s_tbl)],
        [Paragraph("Programme", s_tbl_b), Paragraph("Bachelor of Technology (Computer Science & Engineering)", s_tbl)],
        [Paragraph("Course", s_tbl_b), Paragraph("INT315 – Cluster Computing", s_tbl)],
        [Paragraph("Faculty Name", s_tbl_b), Paragraph("<b>Deepak Verma</b>", s_tbl)],
        [Paragraph("Submission Date", s_tbl_b), Paragraph("December 2026", s_tbl)],
    ]
    story.append(_styled_table(student_table_rows, [135, usable_w - 135], dark_header=False))
    story.append(PageBreak())

    # ==================================================================
    # PAGE 2: TABLE OF CONTENTS + PROBLEM CONTEXT + TASK BREAKDOWN
    # ==================================================================
    story.append(Paragraph("Table of Contents", s_h1))
    toc_items = [
        "1. Project Title & Problem Context",
        "2. Assigned Project Specification & Task Breakdown",
        "3. Dataset Description & Provenance",
        "4. Tools and Technologies Used",
        "5. System Implementation & Distributed Workflow Architecture",
        "6. Core Task 1: Spark Architecture & Cluster Initialization (Code & Output)",
        "7. Core Task 2: Data Ingestion, Defensive Cleaning & Preprocessing (Code & Output)",
        "8. Core Task 2 (Extended): Cleaning Audit & Category Revenue Distribution",
        "9. Core Task 3A: Native Scala Spark GraphX Property Graph Implementation",
        "10. Core Task 3B: GraphX Co-Purchase Network, Triads & Bridge Customers",
        "11. Core Task 4A: Spark MLlib Implicit ALS Collaborative Filtering (Code & Tuning)",
        "12. Core Task 4B: Spark MLlib Purchase Propensity Classifier (GBT vs Random Forest)",
        "13. Core Task 5A: Recommendation Quality & Baseline Benchmarks (NDCG@K, Precision@K)",
        "14. Core Task 5B: Parallel Core & Data Volume Scalability Experiments",
        "15. Additional Tasks: Customer RFM Profiles & Live Humanized Vercel Web Studio",
        "16. Comprehensive Result Analysis, Conclusion & Academic References",
    ]
    for item in toc_items:
        story.append(Paragraph(f"• {item}", s_bullet))

    story.append(Spacer(1, 8))
    story.append(Paragraph("1. Project Title & Problem Context", s_h1))
    story.append(Paragraph("<b>Project Title:</b> Sample Question 2 – E-Commerce Recommendation System (Meridian Goods)", s_body))
    story.append(
        Paragraph(
            "<b>Context:</b> Design and implement a distributed e-commerce analytics and recommendation system using Apache Spark, "
            "GraphX, and Spark MLlib/PySpark to analyze customer–product relationships and generate meaningful, explainable recommendations. "
            "Modern retail platforms generate noisy clickstream and order histories containing duplicate payment retries, guest checkout "
            "drop-offs, negative return adjustments, and pricing anomalies. Single-model recommenders also struggle when cold-start shoppers "
            "have minimal history or when structural basket co-occurrences drive cross-category discovery. This project builds an end-to-end "
            "distributed pipeline that cleans raw logs, mines customer–product interaction networks via GraphX, trains hybrid ALS + GBT "
            "propensity models in Spark MLlib, benchmarks cluster scaling, and serves explainable recommendations through a live Next.js studio.",
            s_body,
        )
    )

    story.append(Paragraph("2. Assigned Project Specification & Task Breakdown", s_h1))
    story.append(Paragraph("<b>Primary Assigned Tasks:</b>", s_body))
    primary_tasks = [
        "1. Design the system architecture using Apache Spark and relevant libraries (GraphX, MLlib, Spark SQL).",
        "2. Implement data ingestion, cleaning, preprocessing, and distributed analysis of customer, product, and transaction data.",
        "3. Apply GraphX to create a customer–product interaction graph and identify frequently connected customers, products, or purchasing patterns.",
        "4. Implement machine learning algorithms using Spark MLlib/PySpark for product recommendation and purchase prediction.",
        "5. Evaluate recommendation/model performance, processing time, scalability, and effectiveness using suitable metrics and experiments.",
    ]
    for t in primary_tasks:
        story.append(Paragraph(t, s_bullet))

    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Additional Advanced Deliverables Executed:</b>", s_body))
    extra_tasks = [
        "• Implemented both a native Scala Spark GraphX module (InteractionGraph.scala) and a runnable PySpark graph analytics engine.",
        "• Built an explainable hybrid scoring engine combining 50% ALS latent affinity, 30% GraphX co-purchase lift, and 20% GBT purchase propensity.",
        "• Executed multi-core (local[1], local[2], local[4]) and multi-volume (1x, 2x, 4x) distributed Spark scalability benchmarks.",
        "• Built and deployed a human-centered Next.js storefront & analytics studio on Vercel (vishesh9910) backed by GitHub (thakursahab9910).",
    ]
    for t in extra_tasks:
        story.append(Paragraph(t, s_bullet))
    story.append(PageBreak())

    # ==================================================================
    # PAGE 3: DATASET DESCRIPTION + TOOLS TABLE + SYSTEM ARCHITECTURE
    # ==================================================================
    story.append(Paragraph("3. Dataset Description & Provenance", s_h1))
    story.append(
        Paragraph(
            "The project operates on the <b>Meridian Goods</b> multi-table e-commerce dataset generated via a domain-authentic retail simulator "
            "(spark/python/generate_dataset.py) with realistic lifestyle shopping personas and deliberately seeded upstream log defects:",
            s_body,
        )
    )
    ds_bullets = [
        "<b>Customer Directory (customers_raw.csv — 450 records):</b> customer_num_id, customer_id, full_name, email, city, 6 lifestyle persona segments (Morning Ritualist, Remote Builder, Weekend Hiker, Home Host, Frequent Flyer, Audiophile Minimalist), signup_date, and loyalty_tier.",
        "<b>Product Catalog (products_raw.csv — 42 SKUs):</b> product_num_id, product_id, title, 6 categories (Coffee &amp; Kitchen, Workspace &amp; Desk, Trail &amp; Wellness, Audio &amp; Focus, Home &amp; Living, Travel &amp; Carry), price ($19–$245), avg_rating, and tags (with intentional category casing noise).",
        f"<b>Raw Transaction Stream (transactions_raw.csv — {audit['raw_transactions']:,} rows):</b> transaction_id, order_id, customer_id, product_id, event_type (purchase/cart/view), quantity, unit_price, rating, mixed-format event_timestamp, and channel. Includes 211 null IDs, 138 duplicate retries, 105 return quantities (&le;0), and 105 price outliers.",
        f"<b>Cleaned Interaction Matrix:</b> {audit['clean_transactions']:,} verified events ({audit['retention_rate_pct']}% retention) aggregated into {audit['interaction_edges']:,} weighted customer–product edges.",
    ]
    for b in ds_bullets:
        story.append(Paragraph(f"• {b}", s_bullet))

    story.append(Paragraph("4. Tools and Technologies Used", s_h1))
    tools_rows = [
        ["Technology", "Role & Functional Purpose"],
        ["Apache Spark 3.5.10 / PySpark", "Distributed DataFrame transformations, Adaptive Query Execution (AQE), defensive ETL, and RFM aggregation."],
        ["Spark GraphX (Scala 2.12)", "Typed bipartite property graph (Graph[VertexAttr, InteractionEdge]), PageRank, ConnectedComponents, and TriangleCount."],
        ["Spark MLlib", "Implicit-feedback ALS collaborative filtering, VectorAssembler, StandardScaler, GBTClassifier, RandomForest, and Evaluators."],
        ["Python 3.14, Pandas & NumPy", "Pipeline orchestration, metric computation (Precision@K, Recall@K, NDCG@K, MAP@K), and PowerPoint/PDF automation."],
        ["Matplotlib & NetworkX", "High-DPI scientific plots, GraphX co-purchase network topology diagrams, and scalability benchmark curves."],
        ["Next.js 14 & Tailwind CSS", "Human-centered web studio featuring Shopper Lens, live cold-start Basket Simulator API, and SVG GraphX Explorer."],
        ["GitHub & Vercel", "Source control (THAKURSAHAB9910/meridian-spark-recommender) and global serverless deployment (vishesh9910)."],
    ]
    tools_styled = [[Paragraph(r[0], s_tbl_b if i > 0 else ParagraphStyle("TH", parent=s_tbl_b, textColor=colors.white)),
                     Paragraph(r[1], s_tbl if i > 0 else ParagraphStyle("TH2", parent=s_tbl_b, textColor=colors.white))]
                    for i, r in enumerate(tools_rows)]
    story.append(_styled_table(tools_styled, [155, usable_w - 155], dark_header=True))

    story.append(Spacer(1, 6))
    story.append(Paragraph("5. System Implementation & Distributed Workflow Architecture", s_h1))
    story.append(
        Paragraph(
            "The system separates offline distributed Spark training from low-latency online serving—mirroring production retail recommender "
            "architectures. Batch Spark jobs ingest raw CSV logs, apply deterministic cleaning, construct bipartite and co-purchase interaction "
            "graphs, train tuned ALS embeddings and GBT purchase propensity pipelines, and export curated model factors and graph neighborhoods "
            "into studio_bundle.json. Stateless Next.js App Router API routes (/api/overview, /api/recommendations, /api/simulate-basket) "
            "load these Spark-computed artifacts to serve personalized and cold-start basket recommendations in sub-20ms on Vercel.",
            s_body,
        )
    )
    arch_rows = [
        ["Stage", "Component", "Primary Input -> Output", "Measured Runtime"],
        ["Stage 1", "Raw Ingestion & Schema", "3 Raw CSVs (6,624 events) -> Typed Spark DataFrames", f"{audit['etl_runtime_sec']}s (ETL)"],
        ["Stage 2", "Defensive Cleaning & RFM", "Null/Dup/Outlier filters -> 6,065 clean rows + 450 RFM profiles", "Included in ETL"],
        ["Stage 3", "GraphX Network Mining", "492 vertices, 4,062 edges -> 664 co-buy links & 6,156 triads", f"{gs['graph_runtime_sec']}s"],
        ["Stage 4", "MLlib ALS + GBT Pipeline", "Rank-12 ALS factors + GBT Propensity (AUC 0.9384)", f"{mllib['mllib_runtime_sec']}s"],
        ["Stage 5", "Edge Serving & Studio", "studio_bundle.json -> Next.js App Router on Vercel", "< 20ms / request"],
    ]
    arch_styled = [[Paragraph(c, ParagraphStyle("AH", parent=s_tbl_b, textColor=colors.white) if i == 0 else s_tbl) for c in row] for i, row in enumerate(arch_rows)]
    story.append(_styled_table(arch_styled, [56, 128, usable_w - 270, 86], dark_header=True))
    story.append(PageBreak())

    # ==================================================================
    # PAGE 4: CORE TASK 1 - ARCHITECTURE & SPARK INITIALIZATION
    # ==================================================================
    story.append(Paragraph("6. Core Task 1: Spark Architecture & Cluster Initialization", s_h1))
    story.append(
        Paragraph(
            "<b>Objective:</b> Initialize a tuned Apache Spark cluster session with Adaptive Query Execution (AQE), deterministic loopback "
            "binding, and partitioned shuffle configuration to orchestrate all downstream analytics.",
            s_body,
        )
    )
    story.append(
        Paragraph(
            "<b>Technical Methodology:</b> SparkSession is configured via spark_utils.py with spark.sql.adaptive.enabled=true, "
            "2GB driver memory, and configurable master parallelism (local[*] for full runs and local[1..4] for scaling experiments).",
            s_body,
        )
    )
    code_task1 = """
# spark/python/spark_utils.py — Tuned Apache Spark Session Initialization
from pyspark.sql import SparkSession

def create_spark_session(app_name="MeridianGoods-SparkAnalytics", master="local[*]", shuffle_partitions=8):
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    spark = (
        SparkSession.builder.master(master)
        .appName(app_name)
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.sql.shuffle.partitions", str(shuffle_partitions))
        .config("spark.driver.memory", "2g")
        .config("spark.sql.legacy.timeParserPolicy", "LEGACY")
        .getOrCreate()
    )
    return spark
"""
    story.append(_code_box(code_task1, s_code, usable_w))
    story.append(Paragraph("Execution Output Screenshot 1 – Spark Session Initialization & Schema Inference", s_caption))
    story.append(_scaled_image(ROOT / "reports" / "terminal" / "term_ingestion.png", usable_w, 290))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            f"<b>Verification:</b> Apache Spark {spark_ver if (spark_ver := bundle['meta']['spark_version']) else '3.5.10'} initialized cleanly, "
            f"ingesting {audit['raw_transactions']:,} raw transaction rows and producing {audit['clean_transactions']:,} typed records across 16 schema attributes.",
            s_body,
        )
    )
    story.append(PageBreak())

    # ==================================================================
    # PAGE 5: CORE TASK 2 - INGESTION & DEFENSIVE CLEANING
    # ==================================================================
    story.append(Paragraph("7. Core Task 2: Data Ingestion, Defensive Cleaning & Preprocessing", s_h1))
    story.append(
        Paragraph(
            "<b>Objective:</b> Clean raw messy transaction logs, standardize product categories and mixed date formats, remove webhook duplicates "
            "and return anomalies, and construct distributed customer RFM and interaction-weight tables.",
            s_body,
        )
    )
    story.append(
        Paragraph(
            "<b>Technical Methodology:</b> PySpark applies stepwise filtering: (1) null/blank customer_id or product_id removal; "
            "(2) dropDuplicates() on composite transaction keys; (3) positive quantity and bounded unit_price validation (0 &lt; price &le; $2,500); "
            "(4) dual-format timestamp parsing via coalesce(to_timestamp(...)); and (5) weighted interaction scoring combining spend, purchases, carts, and views.",
            s_body,
        )
    )
    code_task2 = """
# spark/python/etl_cleaning.py — Defensive Cleaning & Interaction Weighting
tx_with_ids = tx_typed.filter(
    F.col("customer_id").isNotNull() & (F.trim(F.col("customer_id")) != "") &
    F.col("product_id").isNotNull()  & (F.trim(F.col("product_id")) != "")
)
tx_dedup = tx_with_ids.dropDuplicates(["transaction_id", "order_id", "customer_id", "product_id"])
tx_clean = tx_dedup.filter((F.col("quantity") > 0) & (F.col("unit_price") > 0.0) & (F.col("unit_price") <= 2500.0))

interactions = tx_clean.groupBy("customer_num_id", "product_num_id").agg(
    F.sum(F.when(F.col("event_type") == "purchase", F.col("quantity")).otherwise(0)).alias("purchase_count"),
    F.round(F.sum(F.when(F.col("event_type") == "purchase", F.col("line_total")).otherwise(0.0)), 2).alias("total_spend"),
).withColumn("interaction_weight", F.round(F.log1p("total_spend") + F.col("purchase_count") * 1.5, 4))
"""
    story.append(_code_box(code_task2, s_code, usable_w))
    story.append(Paragraph("Execution Output Screenshot 2 – PySpark Defensive Cleaning Audit & Category Counts", s_caption))
    story.append(_scaled_image(ROOT / "reports" / "terminal" / "term_cleaning.png", usable_w, 290))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            f"<b>Verification:</b> PySpark dropped {audit['dropped_total']} invalid rows ({audit['dropped_missing_ids']} missing IDs, "
            f"{audit['dropped_duplicates']} duplicate retries, {audit['dropped_invalid_qty']} returns, {audit['dropped_price_outliers']} price outliers), "
            f"retaining {audit['clean_transactions']:,} verified events ({audit['retention_rate_pct']}%) in {audit['etl_runtime_sec']}s.",
            s_body,
        )
    )
    story.append(PageBreak())

    # ==================================================================
    # PAGE 6: CORE TASK 2 EXTENDED - AUDIT TABLE & CATEGORY REVENUE
    # ==================================================================
    story.append(Paragraph("8. Core Task 2 (Extended): Cleaning Audit & Category Revenue Analysis", s_h1))
    story.append(
        Paragraph(
            "<b>Objective:</b> Quantify data retention across every cleaning gate and summarize distributed revenue, order counts, and unique buyer "
            "reach across all six Meridian Goods lifestyle categories.",
            s_body,
        )
    )
    audit_rows = [
        ["Cleaning Gate / Metric", "Records Affected", "Share of Raw Logs", "Engineering Action"],
        ["Raw Transaction Events", f"{audit['raw_transactions']:,}", "100.00%", "Ingested from transactions_raw.csv"],
        ["Null Customer / Product IDs", f"-{audit['dropped_missing_ids']}", f"{audit['dropped_missing_ids']/audit['raw_transactions']*100:.2f}%", "Dropped incomplete guest drop-offs"],
        ["Duplicate Webhook Retries", f"-{audit['dropped_duplicates']}", f"{audit['dropped_duplicates']/audit['raw_transactions']*100:.2f}%", "Removed via composite dropDuplicates()"],
        ["Invalid / Return Quantities", f"-{audit['dropped_invalid_qty']}", f"{audit['dropped_invalid_qty']/audit['raw_transactions']*100:.2f}%", "Filtered quantity <= 0 adjustments"],
        ["Price Outliers (<=0 or >$2.5k)", f"-{audit['dropped_price_outliers']}", f"{audit['dropped_price_outliers']/audit['raw_transactions']*100:.2f}%", "Guarded against test-price corruption"],
        ["Verified Clean Dataset", f"{audit['clean_transactions']:,}", f"{audit['retention_rate_pct']}%", "Persisted to transactions_clean.csv"],
    ]
    audit_styled = [[Paragraph(c, ParagraphStyle("TH3", parent=s_tbl_b, textColor=colors.white) if i == 0 else s_tbl) for c in row] for i, row in enumerate(audit_rows)]
    story.append(_styled_table(audit_styled, [155, 85, 85, usable_w - 325], dark_header=True))

    story.append(Spacer(1, 8))
    story.append(Paragraph("Visual Output Chart 1 – PySpark Cleaning Funnel & Category Revenue Breakdown", s_caption))
    story.append(_scaled_image(ROOT / "reports" / "charts" / "etl_category_audit.png", usable_w, 275))
    story.append(Spacer(1, 6))
    top_cat = audit["category_summary"][0]
    story.append(
        Paragraph(
            f"<b>Distributed Analysis Insight:</b> <i>{top_cat['category']}</i> leads total verified revenue at "
            f"${top_cat['revenue']:,.2f} across {top_cat['units']:,} units and {top_cat['buyers']} unique buyers, closely followed by "
            f"<i>Audio &amp; Focus</i> (${audit['category_summary'][1]['revenue']:,.2f}) and <i>Travel &amp; Carry</i> (${audit['category_summary'][2]['revenue']:,.2f}).",
            s_body,
        )
    )
    story.append(PageBreak())

    # ==================================================================
    # PAGE 7: CORE TASK 3A - NATIVE SCALA SPARK GRAPHX
    # ==================================================================
    story.append(Paragraph("9. Core Task 3A: Native Scala Spark GraphX Property Graph", s_h1))
    story.append(
        Paragraph(
            "<b>Objective:</b> Model customer–product relationships as a typed bipartite property graph in Apache Spark GraphX, compute vertex "
            "centrality and community connectivity, and project the bipartite graph onto a product–product co-purchase network.",
            s_body,
        )
    )
    story.append(
        Paragraph(
            "<b>Technical Methodology:</b> In spark/graphx/InteractionGraph.scala, products occupy VertexId [1..999,999] and customers occupy "
            "VertexId &ge; 1,000,000. GraphX computes pageRank(0.001), connectedComponents(), and degrees on the bipartite graph, then uses "
            "aggregateMessages over EdgeTriplets to gather per-customer baskets and run triangleCount() on the projected co-purchase graph.",
            s_body,
        )
    )
    code_graphx = """
// spark/graphx/src/main/scala/com/meridian/graphx/InteractionGraph.scala
val bipartiteGraph = Graph(vertices, edges, defaultVertex).cache()
val pageRanks  = bipartiteGraph.pageRank(0.001).vertices
val components = bipartiteGraph.connectedComponents().vertices
val degrees    = bipartiteGraph.degrees

// Project Bipartite Graph into Product-Product Co-Purchase Graph via EdgeTriplet
val customerBaskets: VertexRDD[Set[VertexId]] = bipartiteGraph.aggregateMessages[Set[VertexId]](
  triplet => if (triplet.srcId >= CustomerIdOffset && triplet.dstId < CustomerIdOffset)
               triplet.sendToSrc(Set(triplet.dstId)),
  _ ++ _
)
val coPurchaseEdges: RDD[Edge[Int]] = customerBaskets.flatMap { case (_, prodIds) =>
  val s = prodIds.toArray.sorted
  for { i <- s.indices; j <- (i + 1) until s.length } yield ((s(i), s(j)), 1)
}.reduceByKey(_ + _).filter(_._2 >= 2).map { case ((p1, p2), c) => Edge(p1, p2, c) }

val coPurchaseGraph = Graph(productVertices, coPurchaseEdges, defaultVertex).cache()
val triangles       = coPurchaseGraph.triangleCount().vertices
"""
    story.append(_code_box(code_graphx, s_code, usable_w))
    story.append(Spacer(1, 8))
    story.append(Paragraph("GraphX Structural Summary Across 492 Vertices & 4,062 Interaction Edges", s_caption))
    gx_rows = [
        ["GraphX Metric", "Measured Value", "Analytical Interpretation"],
        ["Bipartite Vertices", f"{gs['bipartite_vertices']}", "450 customer nodes + 42 product SKU nodes in unified property graph"],
        ["Bipartite Interaction Edges", f"{gs['bipartite_edges']:,}", "Weighted customer-to-product edges (avg bipartite degree: 16.51)"],
        ["Co-Purchase Product Edges", f"{gs['copurchase_edges']}", "Product pairs sharing >= 3 co-buyers (support, confidence, lift, Jaccard)"],
        ["Cross-Category Bridges", f"{gs['cross_category_bridges']}", "Edges linking distinct lifestyle categories (enables cross-sell discovery)"],
        ["Triangle Bundle Motifs", f"{gs['triangle_motifs_found']:,}", "3-product cliques discovered via triangleCount() on co-purchase projection"],
        ["Connected Components", f"{gs['connected_components']}", "Single cohesive retail graph connecting all lifestyle personas"],
    ]
    gx_styled = [[Paragraph(c, ParagraphStyle("TH4", parent=s_tbl_b, textColor=colors.white) if i == 0 else s_tbl) for c in row] for i, row in enumerate(gx_rows)]
    story.append(_styled_table(gx_styled, [145, 90, usable_w - 235], dark_header=True))
    story.append(PageBreak())

    # ==================================================================
    # PAGE 8: CORE TASK 3B - CO-PURCHASE NETWORK & TOP TRIADS
    # ==================================================================
    story.append(Paragraph("10. Core Task 3B: GraphX Co-Purchase Network, Triads & Bridge Shoppers", s_h1))
    story.append(
        Paragraph(
            "<b>Objective:</b> Identify the highest-centrality anchor products, strongest 3-item purchasing bundles (triangles), and cross-category "
            "bridge shoppers using the PySpark graph analytics engine (graph_analytics.py).",
            s_body,
        )
    )
    story.append(Paragraph("Execution Output Screenshot 3 – GraphX PageRank, Connected Components & Triangle Counts", s_caption))
    story.append(_scaled_image(ROOT / "reports" / "terminal" / "term_graphx.png", usable_w, 220))
    story.append(Paragraph("Visual Output Chart 2 – Product Co-Purchase Network Topology (Top 38 Edges)", s_caption))
    story.append(_scaled_image(ROOT / "reports" / "charts" / "copurchase_network.png", usable_w, 250))

    top_t = bundle["graph"]["top_triads"][0]
    top_b = bundle["graph"]["top_bridge_customers"][0]
    story.append(
        Paragraph(
            f"<b>Pattern Discovery:</b> Strongest bundle triad is <i>{' + '.join(top_t['products'])}</i> ({top_t['combined_copurchases']} combined "
            f"co-purchase links). Top bridge customer <i>{top_b['full_name']}</i> ({top_b['persona_segment']}, {top_b['city']}) achieves PageRank "
            f"{top_b['pagerank']:.3f} connecting {top_b['bipartite_degree']} products across {top_b['category_bridge_span']} distinct categories.",
            s_body,
        )
    )
    story.append(PageBreak())

    # ==================================================================
    # PAGE 9: CORE TASK 4A - SPARK MLLIB ALS COLLABORATIVE FILTERING
    # ==================================================================
    story.append(Paragraph("11. Core Task 4A: Spark MLlib Collaborative Filtering (Implicit ALS)", s_h1))
    story.append(
        Paragraph(
            "<b>Objective:</b> Train a distributed Alternating Least Squares (ALS) matrix factorization model in Spark MLlib over implicit "
            "customer–product interaction weights and tune latent rank and regularization hyperparameters.",
            s_body,
        )
    )
    story.append(
        Paragraph(
            "<b>Technical Methodology:</b> The interaction matrix is split 80/20 into training and validation partitions. ALS is configured with "
            "implicitPrefs=True, alpha=1.2, nonnegative=True, and coldStartStrategy='drop', sweeping rank in [12, 20, 28] and regParam in [0.06, 0.12].",
            s_body,
        )
    )
    code_als = """
# spark/python/mllib_recommender.py — Implicit ALS Hyperparameter Tuning
for rank in [12, 20, 28]:
    for reg in [0.06, 0.12]:
        als = ALS(
            rank=rank, maxIter=12, regParam=reg, alpha=1.2,
            implicitPrefs=True, userCol="userId", itemCol="itemId", ratingCol="rating",
            coldStartStrategy="drop", nonnegative=True, seed=42
        )
        model = als.fit(train_als)
        preds = model.transform(val_als)
        rmse = reg_eval_rmse.evaluate(preds)
        mae  = reg_eval_mae.evaluate(preds)
"""
    story.append(_code_box(code_als, s_code, usable_w))
    story.append(Spacer(1, 8))
    story.append(Paragraph("ALS Hyperparameter Search Log (80/20 Validation Split)", s_caption))
    als_rows = [["Latent Rank", "RegParam", "Validation RMSE", "Validation MAE", "Fit Time (sec)"]]
    for row in mllib["als_tuning_log"]:
        tag = " (Best)" if row["rank"] == mllib["best_als_config"]["rank"] and row["reg_param"] == mllib["best_als_config"]["reg_param"] else ""
        als_rows.append([f"{row['rank']}{tag}", f"{row['reg_param']}", f"{row['val_rmse']:.4f}", f"{row['val_mae']:.4f}", f"{row['fit_time_sec']:.3f}s"])
    als_styled = [[Paragraph(c, ParagraphStyle("TH5", parent=s_tbl_b, textColor=colors.white) if i == 0 else s_tbl) for c in row] for i, row in enumerate(als_rows)]
    story.append(_styled_table(als_styled, [95, 80, 110, 110, usable_w - 395], dark_header=True))
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            f"<b>Tuning Outcome:</b> Rank <b>{mllib['best_als_config']['rank']}</b> with regularization <b>{mllib['best_als_config']['reg_param']}</b> "
            f"minimized validation RMSE ({mllib['best_als_config']['val_rmse']}) and MAE ({mllib['best_als_config']['val_mae']}), avoiding overfitting "
            f"observed at higher ranks (20 and 28) on this 450×42 sparse matrix. Extracted itemFactor vectors also power live cold-start cosine search.",
            s_body,
        )
    )
    story.append(PageBreak())

    # ==================================================================
    # PAGE 10: CORE TASK 4B - GBT & RANDOM FOREST PURCHASE PROPENSITY
    # ==================================================================
    story.append(Paragraph("12. Core Task 4B: Spark MLlib Purchase Propensity (GBT vs Random Forest)", s_h1))
    story.append(
        Paragraph(
            "<b>Objective:</b> Predict whether a customer–product engagement will convert into a purchase by combining RFM behavioral history "
            "with GraphX structural centrality features inside a Spark MLlib Pipeline.",
            s_body,
        )
    )
    code_gbt = """
# spark/python/mllib_recommender.py — Graph + RFM Purchase Propensity Pipeline
assembler = VectorAssembler(inputCols=feature_cols, outputCol="raw_features", handleInvalid="keep")
scaler    = StandardScaler(inputCol="raw_features", outputCol="features", withMean=True, withStd=True)
gbt       = GBTClassifier(featuresCol="features", labelCol="label", maxIter=25, maxDepth=4, seed=42)
rf        = RandomForestClassifier(featuresCol="features", labelCol="label", numTrees=35, maxDepth=5, seed=42)

gbt_model = Pipeline(stages=[assembler, scaler, gbt]).fit(train_cls)
rf_model  = Pipeline(stages=[assembler, scaler, rf]).fit(train_cls)
"""
    story.append(_code_box(code_gbt, s_code, usable_w))
    story.append(Spacer(1, 6))

    cls_rows = [
        ["Spark MLlib Classifier", "AUC-ROC", "AUC-PR", "Accuracy", "F1-Score"],
        ["GBTClassifier (25 iters, depth 4)", f"{mllib['gbt_metrics']['auc_roc']:.4f}", f"{mllib['gbt_metrics']['auc_pr']:.4f}", f"{mllib['gbt_metrics']['accuracy']:.4f}", f"{mllib['gbt_metrics']['f1']:.4f}"],
        ["RandomForestClassifier (35 trees)", f"{mllib['rf_metrics']['auc_roc']:.4f}", f"{mllib['rf_metrics']['auc_pr']:.4f}", f"{mllib['rf_metrics']['accuracy']:.4f}", f"{mllib['rf_metrics']['f1']:.4f}"],
    ]
    cls_styled = [[Paragraph(c, ParagraphStyle("TH6", parent=s_tbl_b, textColor=colors.white) if i == 0 else s_tbl) for c in row] for i, row in enumerate(cls_rows)]
    story.append(_styled_table(cls_styled, [185, 80, 80, 80, usable_w - 425], dark_header=True))

    story.append(Spacer(1, 6))
    story.append(Paragraph("Visual Output Chart 3 – GBT Feature Importances & ALS Rank Sensitivity", s_caption))
    story.append(_scaled_image(ROOT / "reports" / "charts" / "mllib_tuning.png", usable_w, 250))
    story.append(
        Paragraph(
            f"<b>Propensity Insight:</b> GBTClassifier outperformed Random Forest across every metric (AUC-ROC <b>{mllib['gbt_metrics']['auc_roc']}</b>, "
            f"AUC-PR <b>{mllib['gbt_metrics']['auc_pr']}</b>, F1 <b>{mllib['gbt_metrics']['f1']}</b>). GraphX-derived features (<i>cust_degree</i>, "
            f"<i>cust_pagerank</i>, <i>prod_copurchase_degree</i>) rank directly alongside session intent signals (<i>pair_views</i>, <i>pair_carts</i>).",
            s_body,
        )
    )
    story.append(PageBreak())

    # ==================================================================
    # PAGE 11: CORE TASK 5A - RECOMMENDATION QUALITY BENCHMARKS
    # ==================================================================
    story.append(Paragraph("13. Core Task 5A: Recommendation Evaluation & Baseline Comparison", s_h1))
    story.append(
        Paragraph(
            "<b>Objective:</b> Evaluate Top-K recommendation quality on the 20% held-out interaction set using Precision@K, Recall@K, NDCG@K, "
            "MAP@10, and Catalog Coverage—comparing Popularity Baseline, Spark MLlib ALS, and our Hybrid (ALS + GraphX) ranker.",
            s_body,
        )
    )
    story.append(Paragraph("Execution Output Screenshot 4 – Real PySpark Evaluation & Scaling Terminal Summary", s_caption))
    story.append(_scaled_image(ROOT / "reports" / "terminal" / "term_mllib_eval.png", usable_w, 200))

    ev_rows = [["Strategy", "P@5", "P@10", "Recall@5", "Recall@10", "NDCG@10", "MAP@10", "Coverage"]]
    for c in ev["strategy_comparison"]:
        ev_rows.append([
            c["strategy"],
            f"{c['precision_at_5']:.4f}",
            f"{c['precision_at_10']:.4f}",
            f"{c['recall_at_5']:.4f}",
            f"{c['recall_at_10']:.4f}",
            f"{c['ndcg_at_10']:.4f}",
            f"{c['map_at_10']:.4f}",
            f"{c['catalog_coverage_pct']:.1f}%",
        ])
    ev_styled = [[Paragraph(c, ParagraphStyle("TH7", parent=s_tbl_b, textColor=colors.white) if i == 0 else s_tbl) for c in row] for i, row in enumerate(ev_rows)]
    story.append(_styled_table(ev_styled, [120, 50, 52, 58, 62, 58, 52, usable_w - 452], dark_header=True))

    story.append(Spacer(1, 6))
    story.append(Paragraph("Visual Output Chart 4 – Hybrid (ALS + GraphX) vs. ALS & Popularity Baselines", s_caption))
    story.append(_scaled_image(ROOT / "reports" / "charts" / "model_comparison.png", usable_w, 230))
    story.append(
        Paragraph(
            "<b>Comparative Finding:</b> Blending ALS latent affinity with GraphX co-purchase lift yields <b>NDCG@10 = 0.6104</b> "
            "(+13.8% relative gain over ALS-only at 0.5366 and +126% over Popularity at 0.2701) while achieving <b>100.0% catalog coverage</b>.",
            s_body,
        )
    )
    story.append(PageBreak())

    # ==================================================================
    # PAGE 12: CORE TASK 5B - SCALABILITY & PROCESSING TIME
    # ==================================================================
    story.append(Paragraph("14. Core Task 5B: Parallel Core & Data Volume Scalability Experiments", s_h1))
    story.append(
        Paragraph(
            "<b>Objective:</b> Measure Spark cluster processing time and throughput across worker parallelism (local[1], local[2], local[4]) "
            "and replicated interaction volumes (1x, 2x, 4x) to validate horizontal scalability.",
            s_body,
        )
    )
    code_scale = """
# spark/python/evaluate_scale.py — Multi-Core & Volume Scaling Harness
for cores in [1, 2, 4]:
    s = create_spark_session(f"ScaleTest-{cores}cores", master=f"local[{cores}]", shuffle_partitions=max(4, cores*2))
    expanded = df.union(df.withColumn("userId", F.col("userId")+1000)).union(df.withColumn("userId", F.col("userId")+2000))
    _ = ALS(rank=16, maxIter=8, regParam=0.08, implicitPrefs=True,
            userCol="userId", itemCol="itemId", ratingCol="rating").fit(expanded).recommendForAllUsers(10).count()
"""
    story.append(_code_box(code_scale, s_code, usable_w))
    story.append(Spacer(1, 6))

    core_rows = [["Worker Config", "Records Processed", "Runtime (sec)", "Speedup vs 1-Core"]] + [
        [c["workers"], f"{c['records_processed']:,}", f"{c['runtime_sec']:.3f}s", f"{c['speedup']}x"] for c in sc["core_scaling"]
    ]
    vol_rows = [["Volume Scale", "Interaction Rows", "Runtime (sec)", "Throughput (rec/sec)"]] + [
        [v["scale_label"], f"{v['records']:,}", f"{v['runtime_sec']:.3f}s", f"{v['throughput_rec_per_sec']:.1f} rec/s"] for v in sc["volume_scaling"]
    ]
    c_tbl = _styled_table([[Paragraph(x, ParagraphStyle("TH8", parent=s_tbl_b, textColor=colors.white) if i == 0 else s_tbl) for x in r] for i, r in enumerate(core_rows)], [76, 80, 68, 80], dark_header=True)
    v_tbl = _styled_table([[Paragraph(x, ParagraphStyle("TH9", parent=s_tbl_b, textColor=colors.white) if i == 0 else s_tbl) for x in r] for i, r in enumerate(vol_rows)], [66, 76, 66, 86], dark_header=True)
    side_by_side = Table([[c_tbl, Spacer(10, 1), v_tbl]], colWidths=[304, 10, usable_w - 314])
    side_by_side.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story.append(side_by_side)

    story.append(Spacer(1, 6))
    story.append(Paragraph("Visual Output Chart 5 – Spark Core Speedup & Data Volume Throughput", s_caption))
    story.append(_scaled_image(ROOT / "reports" / "charts" / "spark_scalability.png", usable_w, 235))
    story.append(
        Paragraph(
            "<b>Scalability Finding:</b> Scaling from local[1] to local[2] reduced ALS+recommendation runtime from 64.354s to 19.622s "
            "(<b>3.28x speedup</b>). Under 4x data volume growth (4,062 -> 16,248 interactions on local[4]), execution time stayed nearly flat "
            "(18.508s -> 18.512s), boosting throughput from 219.5 to <b>877.7 records/sec</b>.",
            s_body,
        )
    )
    story.append(PageBreak())

    # ==================================================================
    # PAGE 13: ADDITIONAL TASK 1 - CUSTOMER RFM & MONTHLY DYNAMICS
    # ==================================================================
    story.append(Paragraph("15. Additional Task 1: Customer RFM Segmentation & Revenue Trends", s_h1))
    story.append(
        Paragraph(
            "<b>Objective:</b> Segment Meridian Goods' 450 shoppers by Recency, Frequency, and Monetary (RFM) value in PySpark and track monthly "
            "verified order revenue across the 7-month transaction window.",
            s_body,
        )
    )
    story.append(Paragraph("Visual Output Chart 6 – Customer RFM Tier Distribution & Monthly Revenue Trajectory", s_caption))
    story.append(_scaled_image(ROOT / "reports" / "charts" / "rfm_monthly_trends.png", usable_w, 260))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Top 5 Monthly Revenue Snapshots (Verified Purchases)", s_caption))
    m_rows = [["Month", "Verified Revenue", "Orders", "Active Customers"]] + [
        [m["event_month"], f"${m['revenue']:,.2f}", str(m["orders"]), str(m["active_customers"])]
        for m in audit["monthly_summary"][:6]
    ]
    m_styled = [[Paragraph(c, ParagraphStyle("TH10", parent=s_tbl_b, textColor=colors.white) if i == 0 else s_tbl) for c in row] for i, row in enumerate(m_rows)]
    story.append(_styled_table(m_styled, [110, 140, 110, usable_w - 360], dark_header=True))
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "<b>Behavioral Insight:</b> August 2026 marked peak verified revenue ($69,766.90 across 366 orders and 253 active shoppers). "
            "Champion and Loyal RFM tiers form the core repeat buyer cohort powering GraphX co-purchase bridges across lifestyle categories.",
            s_body,
        )
    )
    story.append(PageBreak())

    # ==================================================================
    # PAGE 14: ADDITIONAL TASK 2 - HUMANIZED VERCEL WEB STUDIO
    # ==================================================================
    story.append(Paragraph("16. Additional Task 2: Humanized Next.js Storefront & Live Cloud Deployment", s_h1))
    story.append(
        Paragraph(
            "<b>Objective:</b> Deploy an approachable, transparent web application on Vercel (vishesh9910) backed by GitHub (thakursahab9910) "
            "where merchandisers and shoppers can inspect explainable recommendations, run live cold-start basket simulations, and explore the GraphX network.",
            s_body,
        )
    )
    story.append(
        Paragraph(
            "<b>Live URLs:</b> Production Studio: <i>https://meridian-spark-recommender.vercel.app</i> | GitHub Source: "
            "<i>https://github.com/THAKURSAHAB9910/meridian-spark-recommender</i>. API endpoints (/api/overview, /api/recommendations, "
            "POST /api/simulate-basket) returned HTTP 200 OK in both local and live production checks.",
            s_body,
        )
    )

    if browser_screenshots:
        for idx, shot in enumerate(browser_screenshots[:2], start=1):
            label = "Shopper Lens & Explainable Recommendations" if idx == 1 else "Interactive GraphX Co-Purchase Explorer"
            story.append(Paragraph(f"Live Deployment Screenshot {idx} – {label} (Vercel Production)", s_caption))
            story.append(_scaled_image(shot, usable_w, 240))
    else:
        story.append(
            Paragraph(
                "<b>Studio Capabilities:</b> (1) <i>Shopper Lens</i> inspects 24 customer personas with ALS/GraphX/GBT score decomposition bars; "
                "(2) <i>Basket Simulator</i> queries live item-factor cosine + GraphX lift via POST /api/simulate-basket; "
                "(3) <i>GraphX Explorer</i> renders an interactive SVG co-purchase network; (4) <i>Spark &amp; MLlib Lab</i> presents ETL audits and scaling curves.",
                s_body,
            )
        )
    story.append(PageBreak())

    # ==================================================================
    # PAGE 15: RESULT ANALYSIS, CONCLUSION & REFERENCES
    # ==================================================================
    story.append(Paragraph("17. Result Analysis & Discussion", s_h1))
    story.append(
        Paragraph(
            f"<b>End-to-End Task Synthesis:</b> All five core tasks were implemented and executed on Apache Spark {bundle['meta']['spark_version']} "
            f"in {summary['total_pipeline_sec']}s total pipeline time. PySpark defensive cleaning accurately isolated and removed {audit['dropped_total']} "
            f"corrupted records out of {audit['raw_transactions']:,} raw events ({audit['retention_rate_pct']}% retention). GraphX structural analysis "
            f"transformed {audit['interaction_edges']:,} bipartite customer–product interactions into {gs['copurchase_edges']} co-purchase edges, "
            f"{gs['cross_category_bridges']} cross-category bridges, and {gs['triangle_motifs_found']:,} triangle bundle motifs.",
            s_body,
        )
    )
    story.append(
        Paragraph(
            f"<b>Why Hybrid Scoring Outperforms Single Paradigms:</b> Pure popularity recommendations achieved only 0.2701 NDCG@10 and 52.38% catalog "
            f"coverage, concentrating exposure on a few bestsellers. Spark MLlib Implicit ALS (rank=12, regParam=0.12) doubled NDCG@10 to 0.5366 "
            f"and expanded coverage to 100.0%. Re-ranking ALS candidates with GraphX co-purchase lift further pushed NDCG@10 to <b>0.6104</b> "
            f"(Recall@10 = <b>0.8384</b>, MAP@10 = <b>0.4856</b>), while GBTClassifier reached <b>0.9384 AUC-ROC</b> for purchase propensity.",
            s_body,
        )
    )

    story.append(Paragraph("18. Conclusion & Future Work", s_h1))
    story.append(
        Paragraph(
            "This project demonstrates a complete, production-inspired distributed e-commerce analytics and recommendation platform built on "
            "Apache Spark, GraphX, and Spark MLlib. Decoupling batch Spark learning from stateless Next.js edge serving enables both heavy "
            "distributed graph/matrix computation and sub-20ms interactive cold-start recommendations with plain-English shopper explanations.",
            s_body,
        )
    )
    story.append(
        Paragraph(
            "<b>Future Work:</b> Extending batch ingestion to real-time clickstream processing via Apache Kafka and Spark Structured Streaming; "
            "persisting daily feature tables in Delta Lake; and deploying online multi-armed bandit experimentation on the ALS/GraphX blend weight.",
            s_body,
        )
    )

    story.append(Spacer(1, 6))
    story.append(Paragraph("References", s_h1))
    refs = [
        "• Apache Spark Documentation (3.5.x). Spark SQL, DataFrames & Adaptive Query Execution. https://spark.apache.org/docs/3.5.0/sql-programming-guide.html",
        "• Apache Spark GraphX Programming Guide. Property Graphs, PageRank, ConnectedComponents & TriangleCount. https://spark.apache.org/docs/3.5.0/graphx-programming-guide.html",
        "• Apache Spark MLlib Collaborative Filtering (ALS). Implicit Feedback Matrix Factorization. https://spark.apache.org/docs/3.5.0/ml-collaborative-filtering.html",
        "• Apache Spark MLlib Classification. Gradient-Boosted Trees & Random Forest Pipelines. https://spark.apache.org/docs/3.5.0/ml-classification-regression.html",
        "• Project Source & Live Demo. GitHub (THAKURSAHAB9910/meridian-spark-recommender) & Vercel (meridian-spark-recommender.vercel.app).",
    ]
    for r in refs:
        story.append(Paragraph(r, s_bullet))

    doc.build(story, onFirstPage=_on_first_page, onLaterPages=_on_later_pages)
    return out_pdf


if __name__ == "__main__":
    # Optionally pass screenshot paths on CLI
    import sys

    shots = [Path(p) for p in sys.argv[1:] if Path(p).exists()]
    saved = build_pdf(browser_screenshots=shots)
    print(f"PDF generated at: {saved}")
