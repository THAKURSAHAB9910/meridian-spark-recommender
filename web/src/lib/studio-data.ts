import fs from "fs";
import path from "path";
import type { CatalogItem, CoPurchaseEdge, RecommendationItem, StudioBundle } from "@/types/studio";

let cachedBundle: StudioBundle | null = null;

export function loadStudioBundle(): StudioBundle {
  if (cachedBundle) {
    return cachedBundle;
  }
  const bundlePath = path.join(process.cwd(), "public", "data", "studio_bundle.json");
  const raw = fs.readFileSync(bundlePath, "utf-8");
  cachedBundle = JSON.parse(raw) as StudioBundle;
  return cachedBundle;
}

export function cosineSimilarity(a: number[], b: number[]): number {
  if (!a.length || !b.length || a.length !== b.length) return 0;
  let dot = 0;
  let normA = 0;
  let normB = 0;
  for (let i = 0; i < a.length; i++) {
    dot += a[i] * b[i];
    normA += a[i] * a[i];
    normB += b[i] * b[i];
  }
  const denom = Math.sqrt(normA) * Math.sqrt(normB);
  return denom > 0 ? dot / denom : 0;
}

/**
 * Real-time cold-start & live-basket hybrid recommender.
 * Blends Spark MLlib ALS item-factor centroid similarity with GraphX co-purchase lift.
 */
export function recommendForBasket(
  bundle: StudioBundle,
  basketProductIds: string[],
  alsWeight = 0.55,
  limit = 6
): RecommendationItem[] {
  const basketSet = new Set(basketProductIds);
  const selectedItems = bundle.catalog.filter((item) => basketSet.has(item.product_id));

  if (selectedItems.length === 0) {
    // Default cold-start fallback: top PageRank + velocity anchors
    return [...bundle.catalog]
      .sort((a, b) => b.pagerank - a.pagerank)
      .slice(0, limit)
      .map((item) => ({
        product_num_id: item.product_num_id,
        product_id: item.product_id,
        title: item.title,
        category: item.category,
        price: item.price,
        avg_rating: item.avg_rating,
        hybrid_score: Number(Math.min(0.95, item.pagerank / 2.2).toFixed(4)),
        als_component: 0,
        graph_component: Number(Math.min(1, item.pagerank / 2.0).toFixed(3)),
        propensity_component: 0.7,
        reason: `High-centrality catalog anchor in ${item.category} (${item.unique_buyers} verified buyers, PageRank ${item.pagerank.toFixed(2)}).`,
        signals: ["GraphX PageRank Anchor"],
      }));
  }

  // Average ALS item factor across current basket
  const dim = selectedItems[0].item_factor.length;
  const centroid = new Array<number>(dim).fill(0);
  if (dim > 0) {
    for (const item of selectedItems) {
      for (let i = 0; i < dim; i++) {
        centroid[i] += item.item_factor[i] ?? 0;
      }
    }
    for (let i = 0; i < dim; i++) {
      centroid[i] /= selectedItems.length;
    }
  }

  // Collect GraphX co-purchase strength from basket items
  const graphStrength = new Map<string, { score: number; anchorTitle: string; count: number; lift: number }>();
  for (const edge of bundle.graph.copurchase_edges) {
    const srcIn = basketSet.has(edge.source);
    const dstIn = basketSet.has(edge.target);
    if (srcIn && !dstIn) {
      const weight = edge.co_purchase_count * edge.lift;
      const prev = graphStrength.get(edge.target);
      if (!prev || weight > prev.score) {
        graphStrength.set(edge.target, {
          score: (prev?.score ?? 0) + weight,
          anchorTitle: edge.source_title,
          count: edge.co_purchase_count,
          lift: edge.lift,
        });
      } else {
        prev.score += weight;
      }
    } else if (dstIn && !srcIn) {
      const weight = edge.co_purchase_count * edge.lift;
      const prev = graphStrength.get(edge.source);
      if (!prev || weight > prev.score) {
        graphStrength.set(edge.source, {
          score: (prev?.score ?? 0) + weight,
          anchorTitle: edge.target_title,
          count: edge.co_purchase_count,
          lift: edge.lift,
        });
      } else {
        prev.score += weight;
      }
    }
  }

  const maxGraph = Math.max(1, ...Array.from(graphStrength.values()).map((v) => v.score));
  const clampedAlsWeight = Math.min(1, Math.max(0, alsWeight));
  const graphWeight = 1 - clampedAlsWeight;

  const candidates = bundle.catalog.filter((item) => !basketSet.has(item.product_id));
  const scored: RecommendationItem[] = candidates.map((item: CatalogItem) => {
    const rawCosine = dim > 0 ? cosineSimilarity(centroid, item.item_factor) : 0;
    const alsNorm = Number(Math.max(0, Math.min(1, (rawCosine + 0.1) / 1.1)).toFixed(3));
    const gInfo = graphStrength.get(item.product_id);
    const graphNorm = Number((gInfo ? Math.min(1, gInfo.score / maxGraph) : 0).toFixed(3));
    const propensity = Number(Math.min(0.96, 0.55 + item.pagerank * 0.18).toFixed(3));
    const hybrid = Number(
      (clampedAlsWeight * alsNorm + graphWeight * graphNorm + 0.08 * (item.pagerank / 2.2)).toFixed(4)
    );

    const signals: string[] = [];
    if (gInfo) signals.push("GraphX Co-Purchase");
    if (alsNorm >= 0.55) signals.push("ALS Factor Similarity");
    if (item.triangle_count >= 4) signals.push("Bundle Motif");
    if (!signals.length) signals.push("Catalog Discovery");

    let reason = "";
    if (gInfo) {
      reason = `Shoppers who picked ${gInfo.anchorTitle} frequently paired it with this item (${gInfo.count} co-orders, ${gInfo.lift.toFixed(1)}x lift).`;
    } else {
      reason = `Close latent embedding match (${Math.round(alsNorm * 100)}% ALS cosine) to your current basket in ${item.category}.`;
    }

    return {
      product_num_id: item.product_num_id,
      product_id: item.product_id,
      title: item.title,
      category: item.category,
      price: item.price,
      avg_rating: item.avg_rating,
      hybrid_score: hybrid,
      als_component: alsNorm,
      graph_component: graphNorm,
      propensity_component: propensity,
      reason,
      signals,
    };
  });

  scored.sort((a, b) => b.hybrid_score - a.hybrid_score);
  return scored.slice(0, limit);
}

export function getProductNeighbors(bundle: StudioBundle, productId: string): CoPurchaseEdge[] {
  return bundle.graph.copurchase_edges
    .filter((e) => e.source === productId || e.target === productId)
    .sort((a, b) => b.co_purchase_count - a.co_purchase_count);
}
