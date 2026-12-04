export interface CategoryMetric {
  category: string;
  revenue: number;
  units: number;
  buyers: number;
  orders: number;
}

export interface MonthlyMetric {
  event_month: string;
  revenue: number;
  orders: number;
  active_customers: number;
}

export interface EtlAudit {
  raw_transactions: number;
  clean_transactions: number;
  dropped_total: number;
  dropped_missing_ids: number;
  dropped_duplicates: number;
  dropped_invalid_qty: number;
  dropped_price_outliers: number;
  retention_rate_pct: number;
  unique_customers: number;
  unique_products: number;
  interaction_edges: number;
  category_summary: CategoryMetric[];
  monthly_summary: MonthlyMetric[];
  etl_runtime_sec: number;
}

export interface GraphSummary {
  bipartite_vertices: number;
  bipartite_edges: number;
  copurchase_edges: number;
  connected_components: number;
  avg_bipartite_degree: number;
  triangle_motifs_found: number;
  cross_category_bridges: number;
  graph_runtime_sec: number;
}

export interface CoPurchaseEdge {
  source: string;
  target: string;
  source_num_id: number;
  target_num_id: number;
  source_title: string;
  target_title: string;
  source_category: string;
  target_category: string;
  co_purchase_count: number;
  support: number;
  confidence: number;
  lift: number;
  jaccard: number;
  cross_category: boolean;
}

export interface ProductTriad {
  products: string[];
  product_ids: string[];
  categories: string[];
  combined_copurchases: number;
}

export interface BridgeCustomer {
  customer_num_id: number;
  customer_id: string;
  full_name: string;
  persona_segment: string;
  city: string;
  loyalty_tier: string;
  pagerank: number;
  bipartite_degree: number;
  category_bridge_span: number;
  component_id: number;
}

export interface StrategyMetric {
  strategy: string;
  precision_at_5: number;
  precision_at_10: number;
  recall_at_5: number;
  recall_at_10: number;
  ndcg_at_5: number;
  ndcg_at_10: number;
  map_at_10: number;
  catalog_coverage_pct: number;
}

export interface RankPoint {
  rank: number;
  rmse: number;
  precision_at_10: number;
  ndcg_at_10: number;
  fit_time_sec: number;
}

export interface CoreScalePoint {
  workers: string;
  cores: number;
  records_processed: number;
  runtime_sec: number;
  speedup: number;
}

export interface VolumeScalePoint {
  scale_label: string;
  records: number;
  runtime_sec: number;
  throughput_rec_per_sec: number;
}

export interface CatalogItem {
  product_num_id: number;
  product_id: string;
  title: string;
  category: string;
  price: number;
  avg_rating: number;
  tags: string;
  units_sold: number;
  total_revenue: number;
  unique_buyers: number;
  pagerank: number;
  bipartite_degree: number;
  copurchase_degree: number;
  triangle_count: number;
  component_id: number;
  item_factor: number[];
}

export interface PurchaseRecord {
  product_num_id: number;
  product_id: string;
  title: string;
  category: string;
  units: number;
  spend: number;
  last_bought: string;
}

export interface RecommendationItem {
  product_num_id: number;
  product_id: string;
  title: string;
  category: string;
  price: number;
  avg_rating: number;
  hybrid_score: number;
  als_component: number;
  graph_component: number;
  propensity_component: number;
  reason: string;
  signals: string[];
}

export interface ShopperProfile {
  customer_num_id: number;
  customer_id: string;
  full_name: string;
  city: string;
  persona_segment: string;
  loyalty_tier: string;
  rfm_tier: string;
  frequency: number;
  monetary: number;
  recency_days: number;
  avg_order_value: number;
  pagerank: number;
  bipartite_degree: number;
  category_bridge_span: number;
  purchase_propensity: number;
  purchase_history: PurchaseRecord[];
  recommendations: RecommendationItem[];
}

export interface StudioBundle {
  meta: {
    brand: string;
    subtitle: string;
    spark_version: string;
    generated_at: string;
    total_pipeline_sec: number;
  };
  etl_audit: EtlAudit;
  graph: {
    summary: GraphSummary;
    copurchase_edges: CoPurchaseEdge[];
    top_triads: ProductTriad[];
    top_bridge_customers: BridgeCustomer[];
  };
  mllib: {
    best_als_config: {
      rank: number;
      reg_param: number;
      val_rmse: number;
      val_mae: number;
    };
    als_tuning_log: Array<{
      rank: number;
      reg_param: number;
      val_rmse: number;
      val_mae: number;
      fit_time_sec: number;
    }>;
    gbt_metrics: {
      model: string;
      auc_roc: number;
      auc_pr: number;
      accuracy: number;
      f1: number;
    };
    rf_metrics: {
      model: string;
      auc_roc: number;
      auc_pr: number;
      accuracy: number;
      f1: number;
    };
    feature_importances: Array<{ feature: string; importance: number }>;
    mllib_runtime_sec: number;
  };
  evaluation: {
    strategy_comparison: StrategyMetric[];
    rank_sensitivity: RankPoint[];
  };
  scalability: {
    core_scaling: CoreScalePoint[];
    volume_scaling: VolumeScalePoint[];
    base_interaction_count: number;
  };
  catalog: CatalogItem[];
  shoppers: ShopperProfile[];
}
