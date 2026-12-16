/**
 * Shared edge proxy: forwards API calls and AEO files to the backend on Render.
 * Used by the Cloudflare Worker (worker.ts) and the Pages Function (functions/[[path]].ts).
 * Same-origin forwarding keeps the session cookie first-party, so the backend needs no CORS.
 */
export const PROXIED = ["/api/", "/llms.txt", "/llms-full.txt", "/robots.txt", "/sitemap.xml", "/ai-index.json"];

export const isProxied = (path: string) => PROXIED.some((p) => (p.endsWith("/") ? path.startsWith(p) : path === p));

const DROP = ["connection", "keep-alive", "transfer-encoding", "upgrade", "host", "cf-connecting-ip",
  "x-forwarded-for", "x-forwarded-proto", "x-real-ip", "x-spu-edge-key", "x-spu-client-ip"];

/** Header where the backend says which site address it writes into links (its SITE_URL). */
export const SITE_HEADER = "x-spu-site-url";
const SITE = /^https?:\/\/[a-z0-9.-]+(:\d+)?$/i;
const TEXT = /^(application\/(json|xml|ld\+json)|text\/)/i;

/**
 * The backend writes links with its own SITE_URL. This worker may answer on another domain (a new workers.dev
 * name, a bought domain, a university subdomain), so links are switched to the domain the visitor actually used.
 */
export function siteSwap(from: string | null | undefined, to: string): (s: string) => string {
  const f = (from || "").replace(/\/+$/, "");
  if (!SITE.test(f) || !SITE.test(to) || f === to) return (s) => s;
  return (s) => s.split(f).join(to);
}

/** https backends only; plain http just for a backend on this machine (wrangler dev). */
export const validBackend = (url: string) =>
  /^https:\/\/[a-z0-9.-]+$/i.test(url) || /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(url);

/**
 * edgeKey (secret EDGE_KEY, same value on the backend) lets the backend trust X-SPU-Client-IP: Cloudflare in front
 * of Render sets CF-Connecting-IP to this worker's address, so without it every visitor would share one rate limit.
 */
export async function proxy(request: Request, backendUrl: string | undefined, edgeKey?: string): Promise<Response> {
  const backend = (backendUrl || "").replace(/\/+$/, "");
  if (!validBackend(backend)) {
    return Response.json({ error: { code: 500, message: "BACKEND_URL is not configured" } }, { status: 500 });
  }
  const url = new URL(request.url);
  const headers = new Headers(request.headers);
  DROP.forEach((h) => headers.delete(h));
  // the client address comes from Cloudflare, never from a header the browser sent
  const clientIp = request.headers.get("cf-connecting-ip") ?? "";
  headers.set("X-Forwarded-For", clientIp);
  headers.set("X-Forwarded-Proto", "https");
  if (edgeKey && edgeKey.length >= 32 && clientIp) {
    headers.set("X-SPU-Edge-Key", edgeKey);
    headers.set("X-SPU-Client-IP", clientIp);
  }
  const res = await fetch(backend + url.pathname + url.search, {
    method: request.method,
    headers,
    body: ["GET", "HEAD"].includes(request.method) ? undefined : request.body,
    redirect: "manual",
  });
  const out = new Headers(res.headers);
  const site = out.get(SITE_HEADER);
  out.delete(SITE_HEADER);
  const swap = siteSwap(site, url.origin);
  const location = out.get("location");
  if (location) out.set("location", swap(location));
  if (site && request.method !== "HEAD" && TEXT.test(out.get("content-type") ?? "") && swap(site) !== site) {
    out.delete("content-length");
    out.delete("content-encoding");
    return new Response(swap(await res.text()), { status: res.status, statusText: res.statusText, headers: out });
  }
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers: out });
}

/** Files search engines fetch on their own schedule; they must answer even while Render is asleep. */
export const SEO_FILES = ["/robots.txt", "/sitemap.xml", "/llms.txt", "/llms-full.txt", "/ai-index.json"];

const FILE_FRESH_MS = 10 * 60 * 1000;
const FILE_TIMEOUT_MS = 25_000; // long enough for Render to wake up
const files = new Map<string, { at: number; body: string; type: string; site: string | null }>();

/**
 * GET and HEAD for the SEO files: the last good copy in this worker answers at once, a stale copy is refreshed
 * in the background, and with no copy at all the crawler gets 503 + Retry-After instead of a timeout.
 * HEAD is sent to the backend as GET (FastAPI answers HEAD with 405) and returns no body.
 */
export async function seoFile(request: Request, backendUrl: string | undefined,
  ctx: { waitUntil(p: Promise<unknown>): void }): Promise<Response> {
  const path = new URL(request.url).pathname;
  if (!["GET", "HEAD"].includes(request.method)) return new Response(null, { status: 405, headers: { Allow: "GET, HEAD" } });
  const backend = (backendUrl || "").replace(/\/+$/, "");
  const load = async () => {
    if (!validBackend(backend)) return null;
    try {
      const res = await fetch(backend + path, { signal: AbortSignal.timeout(FILE_TIMEOUT_MS) });
      if (!res.ok) return null;
      const kept = { at: Date.now(), body: await res.text(), type: res.headers.get("Content-Type") ?? "text/plain",
        site: res.headers.get(SITE_HEADER) };
      files.set(path, kept);
      return kept;
    } catch {
      return null;
    }
  };
  let file = files.get(path) ?? null;
  if (file && Date.now() - file.at > FILE_FRESH_MS) ctx.waitUntil(load());
  if (!file) file = await load();
  if (!file) {
    return new Response(request.method === "HEAD" ? null : "Temporarily unavailable, try again shortly.",
      { status: 503, headers: { "Retry-After": "120", "Content-Type": "text/plain; charset=utf-8" } });
  }
  const body = siteSwap(file.site, new URL(request.url).origin)(file.body);
  return new Response(request.method === "HEAD" ? null : body, {
    headers: { "Content-Type": file.type, "Cache-Control": "public, max-age=600", "X-Content-Type-Options": "nosniff" },
  });
}
