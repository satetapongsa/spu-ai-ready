/**
 * Cloudflare Pages Function (when the site is deployed with Pages instead of Workers).
 * The paths in public/_routes.json reach this function: API and AEO files go to the backend,
 * app pages get their SEO tags written in (edge/seo.ts); files are served by Pages directly.
 */
import { isProxied, proxy, SEO_FILES, seoFile } from "../edge/proxy";
import { isPage, renderPage } from "../edge/seo";

interface Env {
  BACKEND_URL: string;
  EDGE_KEY?: string; // secret shared with the backend (wrangler secret put EDGE_KEY); proves the client IP header // e.g. https://spu-web-xxxx.onrender.com (Pages > Settings > Variables)
  GOOGLE_SITE_VERIFICATION?: string;
  ASSETS: { fetch: (request: Request) => Promise<Response> };
}

export const onRequest: PagesFunction<Env> = ({ request, env, waitUntil }) => {
  const path = new URL(request.url).pathname;
  if (SEO_FILES.includes(path)) return seoFile(request, env.BACKEND_URL, { waitUntil }, env.ASSETS);
  if (isProxied(path)) return proxy(request, env.BACKEND_URL, env.EDGE_KEY);
  if (isPage(request, path)) return renderPage(request, env.ASSETS, env.BACKEND_URL, { waitUntil },
    { googleVerification: env.GOOGLE_SITE_VERIFICATION });
  return env.ASSETS.fetch(request);
};
