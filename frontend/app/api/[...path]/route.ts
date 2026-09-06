import { NextRequest } from "next/server";

const API_INTERNAL_URL = process.env.API_INTERNAL_URL ?? "http://api:8080";

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const baseUrl = API_INTERNAL_URL.endsWith("/") ? API_INTERNAL_URL : `${API_INTERNAL_URL}/`;
  const upstream = new URL(path.join("/"), baseUrl);
  upstream.search = request.nextUrl.search;

  const response = await fetch(upstream, {
    method: request.method,
    headers: { "Content-Type": request.headers.get("Content-Type") ?? "application/json" },
    body: ["GET", "HEAD"].includes(request.method) ? undefined : await request.arrayBuffer(),
    cache: "no-store",
  });
  return new Response(response.body, {
    status: response.status,
    headers: { "Content-Type": response.headers.get("Content-Type") ?? "application/json" },
  });
}

export const GET = proxy;
export const POST = proxy;
export const PATCH = proxy;
