package com.meridian.graphx

import org.apache.spark.graphx._
import org.apache.spark.rdd.RDD
import org.apache.spark.sql.{DataFrame, SparkSession}
import org.apache.spark.sql.functions._

/**
 * Native Apache Spark GraphX implementation for Meridian Goods.
 *
 * Models customer-product interactions as a typed bipartite property graph:
 *   - Product vertices:  VertexId in [1 .. 999_999]
 *   - Customer vertices: VertexId in [1_000_000 .. )
 *
 * Computes:
 *   1. Bipartite degree centrality & PageRank (identifying influential customers & anchor SKUs)
 *   2. Connected components (discovering isolated vs. cohesive shopping communities)
 *   3. Product-Product co-purchase projection via EdgeTriplet aggregation
 *   4. Triangle counting on the co-purchase graph to surface bundle motifs
 */
object InteractionGraph {

  sealed trait VertexAttr extends Serializable {
    def label: String
    def kind: String
  }

  case class CustomerVertex(
    customerCode: String,
    label: String,
    segment: String
  ) extends VertexAttr {
    override def kind: String = "customer"
  }

  case class ProductVertex(
    productCode: String,
    label: String,
    category: String,
    price: Double
  ) extends VertexAttr {
    override def kind: String = "product"
  }

  case class InteractionEdge(
    weight: Double,
    purchases: Int,
    totalSpend: Double
  ) extends Serializable

  val CustomerIdOffset: Long = 1000000L

  def main(args: Array[String]): Unit = {
    val inputDir  = if (args.length > 0) args(0) else "data/processed"
    val outputDir = if (args.length > 1) args(1) else "data/processed/graphx_scala_out"

    val spark = SparkSession.builder()
      .appName("MeridianGoods-GraphX-InteractionEngine")
      .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer")
      .getOrCreate()

    spark.sparkContext.setLogLevel("WARN")
    import spark.implicits._

    val customersDf = spark.read.option("header", "true").csv(s"$inputDir/customers_clean.csv")
    val productsDf  = spark.read.option("header", "true").csv(s"$inputDir/products_clean.csv")
    val edgesDf     = spark.read.option("header", "true").csv(s"$inputDir/interactions_clean.csv")

    // Map business codes to deterministic Long VertexIds required by GraphX
    val customerVertices: RDD[(VertexId, VertexAttr)] = customersDf.rdd.map { row =>
      val numId   = row.getAs[String]("customer_num_id").toLong + CustomerIdOffset
      val code    = row.getAs[String]("customer_id")
      val name    = row.getAs[String]("full_name")
      val segment = row.getAs[String]("persona_segment")
      (numId, CustomerVertex(code, name, segment))
    }

    val productVertices: RDD[(VertexId, VertexAttr)] = productsDf.rdd.map { row =>
      val numId    = row.getAs[String]("product_num_id").toLong
      val code     = row.getAs[String]("product_id")
      val title    = row.getAs[String]("title")
      val category = row.getAs[String]("category")
      val price    = row.getAs[String]("price").toDouble
      (numId, ProductVertex(code, title, category, price))
    }

    val vertices: RDD[(VertexId, VertexAttr)] = customerVertices.union(productVertices)

    // Directed customer -> product interaction edges weighted by purchase intensity
    val edges: RDD[Edge[InteractionEdge]] = edgesDf.rdd.map { row =>
      val custVid   = row.getAs[String]("customer_num_id").toLong + CustomerIdOffset
      val prodVid   = row.getAs[String]("product_num_id").toLong
      val weight    = row.getAs[String]("interaction_weight").toDouble
      val purchases = row.getAs[String]("purchase_count").toInt
      val spend     = row.getAs[String]("total_spend").toDouble
      Edge(custVid, prodVid, InteractionEdge(weight, purchases, spend))
    }

    val defaultVertex: VertexAttr = ProductVertex("UNKNOWN", "Unknown Item", "Misc", 0.0)
    val bipartiteGraph = Graph(vertices, edges, defaultVertex).cache()

    // 1. Centrality & Community Detection on Bipartite Graph
    val pageRanks   = bipartiteGraph.pageRank(0.001).vertices
    val components  = bipartiteGraph.connectedComponents().vertices
    val degrees     = bipartiteGraph.degrees

    val nodeMetricsDf = bipartiteGraph.vertices
      .leftJoin(pageRanks) { case (_, attr, prOpt) => (attr, prOpt.getOrElse(0.0)) }
      .leftJoin(components) { case (_, (attr, pr), ccOpt) => (attr, pr, ccOpt.getOrElse(-1L)) }
      .leftJoin(degrees) { case (_, (attr, pr, cc), degOpt) => (attr, pr, cc, degOpt.getOrElse(0)) }
      .map { case (vid, (attr, pr, cc, deg)) =>
        (vid, attr.kind, attr.label, pr, cc, deg)
      }
      .toDF("vertex_id", "node_type", "label", "pagerank", "component_id", "degree")

    nodeMetricsDf
      .orderBy(desc("pagerank"))
      .coalesce(1)
      .write.mode("overwrite").option("header", "true")
      .csv(s"$outputDir/bipartite_metrics")

    // 2. Project Bipartite Graph into Product-Product Co-Purchase Graph
    // Group products purchased by each customer using aggregateMessages
    val customerBaskets: VertexRDD[Set[VertexId]] = bipartiteGraph.aggregateMessages[Set[VertexId]](
      triplet => {
        if (triplet.srcId >= CustomerIdOffset && triplet.dstId < CustomerIdOffset) {
          triplet.sendToSrc(Set(triplet.dstId))
        }
      },
      _ ++ _
    )

    val coPurchaseEdges: RDD[Edge[Int]] = customerBaskets
      .flatMap { case (_, prodIds) =>
        val sorted = prodIds.toArray.sorted
        for {
          i <- sorted.indices
          j <- (i + 1) until sorted.length
        } yield ((sorted(i), sorted(j)), 1)
      }
      .reduceByKey(_ + _)
      .filter(_._2 >= 2)
      .map { case ((p1, p2), count) => Edge(p1, p2, count) }

    val coPurchaseGraph = Graph(productVertices, coPurchaseEdges, defaultVertex).cache()
    val triangles       = coPurchaseGraph.triangleCount().vertices

    val coPurchaseSummaryDf: DataFrame = coPurchaseGraph.triplets
      .map { t =>
        (t.srcAttr.label, t.dstAttr.label, t.attr)
      }
      .toDF("source_product", "target_product", "co_purchase_count")
      .orderBy(desc("co_purchase_count"))

    coPurchaseSummaryDf
      .coalesce(1)
      .write.mode("overwrite").option("header", "true")
      .csv(s"$outputDir/copurchase_edges")

    val productTrianglesDf = productVertices
      .leftJoin(triangles) { case (_, attr, triOpt) => (attr.label, triOpt.getOrElse(0)) }
      .map { case (vid, (label, tri)) => (vid, label, tri) }
      .toDF("product_vid", "product_title", "triangle_count")
      .orderBy(desc("triangle_count"))

    productTrianglesDf
      .coalesce(1)
      .write.mode("overwrite").option("header", "true")
      .csv(s"$outputDir/product_triangles")

    println(s"[GraphX] Bipartite Vertices=${bipartiteGraph.numVertices}, Edges=${bipartiteGraph.numEdges}")
    println(s"[GraphX] Co-Purchase Edges=${coPurchaseGraph.numEdges}")

    spark.stop()
  }
}
