import { NextResponse } from "next/server";

export async function GET(
  _req: Request,
  { params }: { params: { vppid: string } }
) {
  const base = process.env.DJANGO_API_BASE_URL;

  if (!base) {
    return NextResponse.json(
      { error: "DJANGO_API_BASE_URL not set" },
      { status: 500 }
    );
  }

  const url = `${base}/api/rp/vmpp/${encodeURIComponent(params.vppid)}/top5/`;

  const res = await fetch(url, { cache: "no-store" });
  const text = await res.text();

  return new NextResponse(text, {
    status: res.status,
    headers: { "content-type": res.headers.get("content-type") ?? "application/json" },
  });
}