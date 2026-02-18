import { NextResponse } from "next/server";

export function GET() {
  return NextResponse.json({ ok: true, where: "next-route-handler" });
}
