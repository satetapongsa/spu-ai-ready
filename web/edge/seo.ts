/**
 * Edge SEO: before index.html goes out, ask the backend (/api/v1/seo) for this page's title, description,
 * canonical URL, Open Graph tags, JSON-LD and a plain HTML copy of the content, and write them into the page.
 * Search engines, AI crawlers and link previews then see real content without running JavaScript;
 * React replaces the plain copy when it starts. If the backend is slow (Render waking up) the page is sent
 * unchanged after SEO_TIMEOUT_MS, so visitors never wait on SEO.
 */

import { SITE_HEADER, siteSwap, validBackend } from "./proxy";
import { snapshotPage } from "./snapshot";

export interface PageSeo {
  path: string; status: number; title: string; description: string; canonical: string; robots: string;
  og_type: string; site_name: string; locale: string; jsonld: string[]; body_html: string;
  image: string; image_alt: string; verification: Record<string, string>;
  location?: string; // with status 301: the page that replaced this address
  site_url?: string | null; // the backend's SITE_URL, from its response header; swapped for this domain when served
}

interface Assets { fetch: (request: Request) => Promise<Response> }
interface Ctx { waitUntil(promise: Promise<unknown>): void }

const SEO_TIMEOUT_MS = 2500;
const WAKE_TIMEOUT_MS = 25_000; // background refresh while Render wakes up
const CACHE_S = 600;
const CACHE_VERSION = "v4"; // bump when PageSeo changes, so entries cached in the old shape are not reused

/** Files (anything with an extension) are served as they are; every other GET is an app page. */
export const isPage = (request: Request, path: string) =>
  request.method === "GET" && !/\.[a-z0-9]+$/i.test(path) && !path.startsWith("/assets/");

const SECURITY_HEADERS: Record<string, string> = {
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "same-origin",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
  "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
    + "font-src 'self'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
};

const esc = (s: unknown) =>
  String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

// Last good answer per path in this worker instance. The Cache API does nothing on *.workers.dev, so this
// keeps pages full of content (for Googlebot too) when Render is asleep and answers too slowly.
const memory = new Map<string, { at: number; seo: PageSeo }>();
const MEMORY_MAX = 300;

// /quiz?code=1B2A3C...: the answers of the faculty quiz; that page then shows the result in plain HTML
const QUIZ_CODE = /^[0-9A-Fa-f?\-\s.:)=]{1,200}$/;
export const quizCode = (path: string, url: URL): string | null => {
  const code = path === "/quiz" ? url.searchParams.get("code") : null;
  return code && QUIZ_CODE.test(code) ? code : null;
};

async function fetchSeo(request: Request, path: string, backend: string, code: string | null = null,
  timeout = SEO_TIMEOUT_MS): Promise<PageSeo | null> {
  try {
    const query = `path=${encodeURIComponent(path)}${code ? `&code=${encodeURIComponent(code)}` : ""}`;
    const res = await fetch(`${backend}/api/v1/seo?${query}`, {
      headers: { "X-Forwarded-For": request.headers.get("cf-connecting-ip") ?? "", Accept: "application/json" },
      signal: AbortSignal.timeout(timeout),
    });
    if (!res.ok) return null;
    const seo = { ...((await res.json()) as PageSeo), site_url: res.headers.get(SITE_HEADER) };
    if (code) return seo; // one person's result: never kept for other visitors
    if (memory.size >= MEMORY_MAX) memory.delete(memory.keys().next().value as string);
    memory.set(path, { at: Date.now(), seo });
    return seo;
  } catch {
    return null; // backend asleep or slow
  }
}

async function loadSeo(request: Request, path: string, backend: string, ctx: Ctx, assets?: Assets)
  : Promise<PageSeo | null> {
  const origin = new URL(request.url).origin;
  const key = new Request(`${origin}/__seo/${CACHE_VERSION}${path}`);
  const cache = (caches as unknown as { default: Cache }).default;
  const hit = await cache.match(key);
  if (hit) return hit.json();
  const kept = memory.get(path);
  if (kept && Date.now() - kept.at < CACHE_S * 1000) return kept.seo;
  if (kept) { // stale: answer now with the old copy and refresh in the background
    ctx.waitUntil(fetchSeo(request, path, backend, null, WAKE_TIMEOUT_MS));
    return kept.seo;
  }
  const seo = await fetchSeo(request, path, backend);
  if (!seo) {
    // Render asleep: answer with the copy shipped with the site, so crawlers still see the full page, and keep
    // waking the backend so the next visitor gets a fresh one
    ctx.waitUntil(fetchSeo(request, path, backend, null, WAKE_TIMEOUT_MS));
    return snapshotPage<PageSeo>(assets, origin, path);
  }
  ctx.waitUntil(cache.put(key, new Response(JSON.stringify(seo), {
    headers: { "Content-Type": "application/json", "Cache-Control": `public, max-age=${CACHE_S}` },
  })));
  return seo;
}

function headTags(seo: PageSeo): string {
  const meta = (attr: string, name: string, content: string) => `<meta ${attr}="${name}" content="${esc(content)}">`;
  return [
    `<link rel="canonical" href="${esc(seo.canonical)}">`,
    meta("name", "robots", seo.robots),
    meta("property", "og:type", seo.og_type),
    meta("property", "og:site_name", seo.site_name),
    meta("property", "og:locale", seo.locale),
    meta("property", "og:title", seo.title),
    meta("property", "og:description", seo.description),
    meta("property", "og:url", seo.canonical),
    meta("property", "og:image:alt", seo.image_alt),
    meta("name", "twitter:title", seo.title),
    meta("name", "twitter:description", seo.description),
    meta("name", "twitter:image", seo.image),
    ...Object.entries(seo.verification ?? {}).map(([name, code]) => meta("name", name, code)),
    // jsonld strings come from the backend with "<" already escaped, so they cannot close the script tag
    ...(seo.jsonld ?? []).map((j) => `<script type="application/ld+json">${j.replace(/</g, "\\u003c")}</script>`),
  ].join("");
}

export interface SiteOptions { googleVerification?: string }

const VERIFY_CODE = /^[A-Za-z0-9_-]{8,100}$/;

export async function renderPage(request: Request, assets: Assets, backendUrl: string | undefined,
  ctx: Ctx, site: SiteOptions = {}): Promise<Response> {
  const url = new URL(request.url);
  const path = url.pathname.replace(/\/+$/, "") || "/";
  // one address per page: /programs/ and /programs are the same page, so send the trailing-slash form away
  if (path !== url.pathname) return Response.redirect(new URL(path + url.search, url).toString(), 301);
  const backend = (backendUrl || "").replace(/\/+$/, "");
  const [shell, raw] = await Promise.all([
    assets.fetch(new Request(new URL("/", url), { headers: request.headers })),
    !validBackend(backend) ? Promise.resolve(null)
      : quizCode(path, url) ? fetchSeo(request, path, backend, quizCode(path, url))
      : loadSeo(request, path, backend, ctx, assets),
  ]);
  // links, canonical, og:image and JSON-LD follow the domain this page was opened on
  const seo: PageSeo | null = raw ? JSON.parse(siteSwap(raw.site_url, url.origin)(JSON.stringify(raw))) : null;
  const headers = new Headers(shell.headers);
  Object.entries(SECURITY_HEADERS).forEach(([k, v]) => headers.set(k, v));
  headers.set("Content-Type", "text/html; charset=utf-8");
  headers.set("Cache-Control", "public, max-age=0, must-revalidate");
  headers.delete("Content-Length");
  headers.delete("ETag");
  // Search Console ownership tag on the home page, from the worker config so it is there even without the backend
  const google = path === "/" && VERIFY_CODE.test(site.googleVerification ?? "") ? site.googleVerification : "";
  const verify = new HTMLRewriter().on('meta[property="og:image"]', { element: (e) => {
    const src = e.getAttribute("content") ?? "";
    if (src.startsWith("/") && !src.startsWith("//")) e.setAttribute("content", url.origin + src);
  } }).on("head", { element: (e) => {
    if (google && !seo?.verification?.["google-site-verification"]) {
      e.append(`<meta name="google-site-verification" content="${esc(google)}">`, { html: true });
    }
  } });
  // an old address whose page moved: send people and crawlers to the new one. Only the path of the location is
  // used, on this site's own origin, so a bad value can never redirect anywhere else.
  if (seo?.status === 301 && typeof seo.location === "string") {
    const to = new URL(seo.location, url).pathname;
    if (to.startsWith("/") && !to.startsWith("//") && to !== path) return Response.redirect(new URL(to, url).toString(), 301);
  }
  if (!seo || !shell.ok || typeof seo.title !== "string") {
    return verify.transform(new Response(shell.body, { status: shell.status, headers }));
  }

  const page = verify
    .on("title", { element: (e) => { e.setInnerContent(seo.title); } })
    .on('meta[name="description"]', { element: (e) => { e.setAttribute("content", seo.description ?? ""); } })
    .on('meta[property="og:image"]', { element: (e) => { if (seo.image) e.setAttribute("content", seo.image); } })
    .on("head", { element: (e) => { e.append(headTags(seo), { html: true }); } })
    .on("div#root", { element: (e) => { e.setInnerContent(`<div class="wrap prerender">${seo.body_html ?? ""}</div>`, { html: true }); } })
    .transform(new Response(shell.body, { headers }));
  return new Response(page.body, { status: seo.status === 404 ? 404 : 200, headers });
}
