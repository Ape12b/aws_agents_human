import { NextRequest, NextResponse } from "next/server";

export function proxy(request: NextRequest) {
  const cutoff = process.env.DEMO_EXPIRES_AT;
  if (!cutoff || request.nextUrl.pathname === "/health") return NextResponse.next();
  const expires = Date.parse(cutoff);
  if (!Number.isFinite(expires) || Date.now() >= expires) {
    return new NextResponse("This reviewer demo has expired. Thank you for trying SignFlow.", {
      status: 410,
      headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
    });
  }
  const response = NextResponse.next();
  response.headers.set("Cache-Control", "no-store");
  return response;
}
