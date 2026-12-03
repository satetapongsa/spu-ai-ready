/**
 * Cloudflare Pages Function (when the site is deployed with Pages instead of Workers).
 * The paths in public/_routes.json reach this function: API and AEO files go to the backend,
 * app pages get their SEO tags written in (edge/seo.ts); files are served by Pages directly.
 */
import { isProxied, proxy } from "../edge/proxy";
import { isPage, renderPage } from "../edge/seo";

interface Env {
  BACKEND_URL: string; // e.g. https://spu-web-xxxx.onrender.com (Pages > Settings > Variables)
  ASSETS: { fetch: (request: Request) => Promise<Response> };
}

export const onRequest: PagesFunction<Env> = ({ request, env, waitUntil }) => {
  const path = new URL(request.url).pathname;
  if (isProxied(path)) return proxy(request, env.BACKEND_URL);
  if (isPage(request, path)) return renderPage(request, env.ASSETS, env.BACKEND_URL, { waitUntil });
  return env.ASSETS.fetch(request);
};
