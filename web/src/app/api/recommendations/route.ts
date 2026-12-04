import { NextRequest, NextResponse } from "next/server";
import { loadStudioBundle } from "@/lib/studio-data";

export async function GET(req: NextRequest) {
  const bundle = loadStudioBundle();
  const customerId = req.nextUrl.searchParams.get("customerId");

  if (!customerId) {
    return NextResponse.json({ shoppers: bundle.shoppers });
  }

  const shopper = bundle.shoppers.find(
    (s) => s.customer_id.toLowerCase() === customerId.toLowerCase()
  );
  if (!shopper) {
    return NextResponse.json({ error: `Customer ${customerId} not found` }, { status: 404 });
  }

  return NextResponse.json({ shopper });
}
