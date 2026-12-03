/**
 * Cloudflare Worker entry (wrangler.jsonc at the repo root). API calls and AEO files are forwarded to the
 * backend on Render; app pages get their SEO tags written in at the edge (seo.ts); files come from static assets.
 */
import { isProxied, proxy, SEO_FILES, seoFile } from "./proxy";
import { isPage, renderPage } from "./seo";

interface Env {
  BACKEND_URL: string;
  GOOGLE_SITE_VERIFICATION?: string; // Search Console "HTML tag" code (public value)
  INDEXNOW_KEY?: string; // IndexNow key for Bing and other engines (public value, also set on the backend)
  ASSETS: { fetch: (request: Request) => Promise<Response> };
}

export default {
  async fetch(request: Request, env: Env, ctx: { waitUntil(p: Promise<unknown>): void }): Promise<Response> {
    const path = new URL(request.url).pathname;
    if (SEO_FILES.includes(path)) return seoFile(request, env.BACKEND_URL, ctx);
    if (isProxied(path)) return proxy(request, env.BACKEND_URL);
    // IndexNow proves the site owns the key by serving it at /<key>.txt
    if (env.INDEXNOW_KEY && /^[a-f0-9]{32}$/.test(env.INDEXNOW_KEY) && path === `/${env.INDEXNOW_KEY}.txt`) {
      return new Response(env.INDEXNOW_KEY, { headers: { "Content-Type": "text/plain; charset=utf-8" } });
    }
    if (isPage(request, path)) {
      return renderPage(request, env.ASSETS, env.BACKEND_URL, ctx, { googleVerification: env.GOOGLE_SITE_VERIFICATION });
    }
    return env.ASSETS.fetch(request);
  },
};
