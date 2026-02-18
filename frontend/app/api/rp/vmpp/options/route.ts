import { NextResponse } from "next/server";

export async function GET(req: Request) {
  const base = process.env.DJANGO_API_BASE_URL;
  if (!base) {
    return NextResponse.json(
      { error: "DJANGO_API_BASE_URL not set" },
      { status: 500 }
    );
  }

  const { searchParams } = new URL(req.url);
  const qs = searchParams.toString(); // forwards q, limit, etc.

  const url = `${base}/api/rp/vmpp/options/${qs ? `?${qs}` : ""}`;
  const res = await fetch(url, { cache: "no-store" });
  const text = await res.text();

  return new NextResponse(text, {
    status: res.status,
    headers: {
      "content-type": res.headers.get("content-type") ?? "application/json",
    },
  });
}
