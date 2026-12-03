/**
 * Shared edge proxy: forwards API calls and AEO files to the backend on Render.
 * Used by the Cloudflare Worker (worker.ts) and the Pages Function (functions/[[path]].ts).
 * Same-origin forwarding keeps the session cookie first-party, so the backend needs no CORS.
 */
export const PROXIED = ["/api/", "/llms.txt", "/llms-full.txt", "/robots.txt", "/sitemap.xml"];

export const isProxied = (path: string) => PROXIED.some((p) => (p.endsWith("/") ? path.startsWith(p) : path === p));

const DROP = ["connection", "keep-alive", "transfer-encoding", "upgrade", "host", "cf-connecting-ip",
  "x-forwarded-for", "x-forwarded-proto", "x-real-ip"];

/** https backends only; plain http just for a backend on this machine (wrangler dev). */
export const validBackend = (url: string) =>
  /^https:\/\/[a-z0-9.-]+$/i.test(url) || /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(url);

export async function proxy(request: Request, backendUrl: string | undefined): Promise<Response> {
  const backend = (backendUrl || "").replace(/\/+$/, "");
  if (!validBackend(backend)) {
    return Response.json({ error: { code: 500, message: "BACKEND_URL is not configured" } }, { status: 500 });
  }
  const url = new URL(request.url);
  const headers = new Headers(request.headers);
  DROP.forEach((h) => headers.delete(h));
  // the client address comes from Cloudflare, never from a header the browser sent
  headers.set("X-Forwarded-For", request.headers.get("cf-connecting-ip") ?? "");
  headers.set("X-Forwarded-Proto", "https");
  const res = await fetch(backend + url.pathname + url.search, {
    method: request.method,
    headers,
    body: ["GET", "HEAD"].includes(request.method) ? undefined : request.body,
    redirect: "manual",
  });
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers: res.headers });
}
