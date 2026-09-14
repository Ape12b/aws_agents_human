import { NextRequest } from "next/server";

const API_INTERNAL_URL = process.env.API_INTERNAL_URL ?? "http://api:8080";

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const baseUrl = API_INTERNAL_URL.endsWith("/") ? API_INTERNAL_URL : `${API_INTERNAL_URL}/`;
  const upstream = new URL(path.join("/"), baseUrl);
  upstream.search = request.nextUrl.search;

  try {
    const response = await fetch(upstream, {
      method: request.method,
      headers: { "Content-Type": request.headers.get("Content-Type") ?? "application/json" },
      body: ["GET", "HEAD"].includes(request.method) ? undefined : await request.arrayBuffer(),
      cache: "no-store",
      signal: AbortSignal.timeout(210_000),
    });
    return new Response(response.status === 204 ? null : await response.arrayBuffer(), {
      status: response.status,
      headers: { "Content-Type": response.headers.get("Content-Type") ?? "application/json" },
    });
  } catch (error) {
    console.error("API proxy request failed", error);
    const timedOut = error instanceof Error && ["TimeoutError", "AbortError"].includes(error.name);
    return new Response(
      timedOut
        ? "The request timed out. Check the project list before submitting again."
        : "The application service is temporarily unreachable. Check the project list before retrying.",
      { status: timedOut ? 504 : 502, headers: { "Content-Type": "text/plain" } },
    );
  }
}

export const GET = proxy;
export const POST = proxy;
export const PATCH = proxy;

export const DELETE = proxy;
