/**
 * Cloudflare Worker entry (wrangler.jsonc at the repo root). API calls and AEO files are forwarded to the
 * backend on Render; app pages get their SEO tags written in at the edge (seo.ts); files come from static assets.
 */
import { isProxied, proxy } from "./proxy";
import { isPage, renderPage } from "./seo";

interface Env {
  BACKEND_URL: string;
  ASSETS: { fetch: (request: Request) => Promise<Response> };
}

export default {
  async fetch(request: Request, env: Env, ctx: { waitUntil(p: Promise<unknown>): void }): Promise<Response> {
    const path = new URL(request.url).pathname;
    if (isProxied(path)) return proxy(request, env.BACKEND_URL);
    if (isPage(request, path)) return renderPage(request, env.ASSETS, env.BACKEND_URL, ctx);
    return env.ASSETS.fetch(request);
  },
};
