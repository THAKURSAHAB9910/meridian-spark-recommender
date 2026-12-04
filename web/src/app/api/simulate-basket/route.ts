import { NextRequest, NextResponse } from "next/server";
import { loadStudioBundle, recommendForBasket } from "@/lib/studio-data";

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const productIds = Array.isArray(body?.productIds)
      ? body.productIds.filter((x: unknown): x is string => typeof x === "string")
      : [];
    const alsWeight = typeof body?.alsWeight === "number" ? body.alsWeight : 0.55;
    const bundle = loadStudioBundle();
    const recommendations = recommendForBasket(bundle, productIds, alsWeight, 6);

    return NextResponse.json({
      basket_size: productIds.length,
      als_weight: alsWeight,
      graph_weight: Number((1 - alsWeight).toFixed(2)),
      recommendations,
    });
  } catch {
    return NextResponse.json({ error: "Invalid request payload" }, { status: 400 });
  }
}
