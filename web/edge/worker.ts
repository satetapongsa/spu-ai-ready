/**
 * Cloudflare Worker entry (wrangler.jsonc at the repo root). API calls and AEO files are forwarded to the
 * backend on Render; app pages get their SEO tags written in at the edge (seo.ts); files come from static assets.
 */
import { fallback, isDown } from "./fallback";
import { geoBeacon } from "./geo";
import { PENDING_PATH, pendingApplication, type PendingEnv } from "./pending";
import { isProxied, proxy, SEO_FILES, seoFile } from "./proxy";
import { isPage, renderPage } from "./seo";
import { SNAPSHOT_PREFIX } from "./snapshot";
import { wake, type WakeEnv } from "./wake";

interface Env extends WakeEnv, PendingEnv {
  BACKEND_URL: string;
  EDGE_KEY?: string; // secret shared with the backend (wrangler secret put EDGE_KEY); proves the client IP header
  GOOGLE_SITE_VERIFICATION?: string; // Search Console "HTML tag" code (public value)
  INDEXNOW_KEY?: string; // IndexNow key for Bing and other engines (public value, also set on the backend)
  ASSETS: { fetch: (request: Request) => Promise<Response> };
}

export default {
  async fetch(request: Request, env: Env, ctx: { waitUntil(p: Promise<unknown>): void }): Promise<Response> {
    const path = new URL(request.url).pathname;
    // snapshots are read only by the worker itself (snapshot.ts), never served as pages
    if (path.startsWith(SNAPSHOT_PREFIX)) return new Response("Not found", { status: 404 });
    if (SEO_FILES.includes(path)) {
      geoBeacon(request, path, env.BACKEND_URL, env.EDGE_KEY, ctx);
      return seoFile(request, env.BACKEND_URL, ctx, env.ASSETS);
    }
    if (path === PENDING_PATH) return pendingApplication(request, env); // handled here, never forwarded
    if (isProxied(path)) {
      if (!path.startsWith("/api/")) return proxy(request, env.BACKEND_URL, env.EDGE_KEY);
      const copy = request.clone(); // proxy() uses up the body; the fallback may still need it
      try {
        const res = await proxy(request, env.BACKEND_URL, env.EDGE_KEY);
        return isDown(res) ? fallback(copy, env.ASSETS) : res;
      } catch {
        return fallback(copy, env.ASSETS);
      }
    }
    // IndexNow proves the site owns the key by serving it at /<key>.txt
    if (env.INDEXNOW_KEY && /^[a-f0-9]{32}$/.test(env.INDEXNOW_KEY) && path === `/${env.INDEXNOW_KEY}.txt`) {
      return new Response(env.INDEXNOW_KEY, { headers: { "Content-Type": "text/plain; charset=utf-8" } });
    }
    if (isPage(request, path)) {
      geoBeacon(request, path, env.BACKEND_URL, env.EDGE_KEY, ctx);
      return renderPage(request, env.ASSETS, env.BACKEND_URL, ctx, { googleVerification: env.GOOGLE_SITE_VERIFICATION });
    }
    return env.ASSETS.fetch(request);
  },

  // cron every 5 minutes (wrangler.jsonc "triggers"): wakes the Render services by the WAKE_* settings (wake.ts)
  async scheduled(event: { scheduledTime: number }, env: Env, ctx: { waitUntil(p: Promise<unknown>): void }) {
    ctx.waitUntil(wake(env, new Date(event.scheduledTime)));
  },
};
