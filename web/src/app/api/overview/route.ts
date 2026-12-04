import { NextResponse } from "next/server";
import { loadStudioBundle } from "@/lib/studio-data";

export async function GET() {
  const bundle = loadStudioBundle();
  return NextResponse.json({
    meta: bundle.meta,
    etl_audit: bundle.etl_audit,
    graph: bundle.graph,
    mllib: bundle.mllib,
    evaluation: bundle.evaluation,
    scalability: bundle.scalability,
    catalog: bundle.catalog.map(({ item_factor: _omit, ...rest }) => rest),
    shoppers: bundle.shoppers,
  });
}
