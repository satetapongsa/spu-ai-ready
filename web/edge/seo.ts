/**
 * Edge SEO: before index.html goes out, ask the backend (/api/v1/seo) for this page's title, description,
 * canonical URL, Open Graph tags, JSON-LD and a plain HTML copy of the content, and write them into the page.
 * Search engines, AI crawlers and link previews then see real content without running JavaScript;
 * React replaces the plain copy when it starts. If the backend is slow (Render waking up) the page is sent
 * unchanged after SEO_TIMEOUT_MS, so visitors never wait on SEO.
 */

import { validBackend } from "./proxy";

export interface PageSeo {
  path: string; status: number; title: string; description: string; canonical: string; robots: string;
  og_type: string; site_name: string; locale: string; jsonld: string[]; body_html: string;
  image: string; image_alt: string; verification: Record<string, string>;
}

interface Assets { fetch: (request: Request) => Promise<Response> }
interface Ctx { waitUntil(promise: Promise<unknown>): void }

const SEO_TIMEOUT_MS = 2500;
const CACHE_S = 600;
const CACHE_VERSION = "v2"; // bump when PageSeo changes, so entries cached in the old shape are not reused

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

async function loadSeo(request: Request, path: string, backend: string, ctx: Ctx): Promise<PageSeo | null> {
  const origin = new URL(request.url).origin;
  const key = new Request(`${origin}/__seo/${CACHE_VERSION}${path}`);
  const cache = (caches as unknown as { default: Cache }).default;
  const hit = await cache.match(key);
  if (hit) return hit.json();
  try {
    const res = await fetch(`${backend}/api/v1/seo?path=${encodeURIComponent(path)}`, {
      headers: { "X-Forwarded-For": request.headers.get("cf-connecting-ip") ?? "", Accept: "application/json" },
      signal: AbortSignal.timeout(SEO_TIMEOUT_MS),
    });
    if (!res.ok) return null;
    const data = (await res.json()) as PageSeo;
    ctx.waitUntil(cache.put(key, new Response(JSON.stringify(data), {
      headers: { "Content-Type": "application/json", "Cache-Control": `public, max-age=${CACHE_S}` },
    })));
    return data;
  } catch {
    return null; // backend asleep or slow: send the plain app shell
  }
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

export async function renderPage(request: Request, assets: Assets, backendUrl: string | undefined,
  ctx: Ctx): Promise<Response> {
  const url = new URL(request.url);
  const path = url.pathname.replace(/\/+$/, "") || "/";
  // one address per page: /programs/ and /programs are the same page, so send the trailing-slash form away
  if (path !== url.pathname) return Response.redirect(new URL(path + url.search, url).toString(), 301);
  const backend = (backendUrl || "").replace(/\/+$/, "");
  const [shell, seo] = await Promise.all([
    assets.fetch(new Request(new URL("/", url), { headers: request.headers })),
    validBackend(backend) ? loadSeo(request, path, backend, ctx) : Promise.resolve(null),
  ]);
  const headers = new Headers(shell.headers);
  Object.entries(SECURITY_HEADERS).forEach(([k, v]) => headers.set(k, v));
  headers.set("Content-Type", "text/html; charset=utf-8");
  headers.set("Cache-Control", "public, max-age=0, must-revalidate");
  headers.delete("Content-Length");
  headers.delete("ETag");
  if (!seo || !shell.ok || typeof seo.title !== "string") {
    return new Response(shell.body, { status: shell.status, headers });
  }

  const page = new HTMLRewriter()
    .on("title", { element: (e) => { e.setInnerContent(seo.title); } })
    .on('meta[name="description"]', { element: (e) => { e.setAttribute("content", seo.description ?? ""); } })
    .on('meta[property="og:image"]', { element: (e) => { if (seo.image) e.setAttribute("content", seo.image); } })
    .on("head", { element: (e) => { e.append(headTags(seo), { html: true }); } })
    .on("div#root", { element: (e) => { e.setInnerContent(`<div class="wrap prerender">${seo.body_html ?? ""}</div>`, { html: true }); } })
    .transform(new Response(shell.body, { headers }));
  return new Response(page.body, { status: seo.status === 404 ? 404 : 200, headers });
}
