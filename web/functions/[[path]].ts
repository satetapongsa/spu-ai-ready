/**
 * Cloudflare Pages Function (when the site is deployed with Pages instead of Workers).
 * Only the paths listed in public/_routes.json reach this function; everything else is the static React app.
 */
import { proxy } from "../edge/proxy";

interface Env {
  BACKEND_URL: string; // e.g. https://spu-web-xxxx.onrender.com (Pages > Settings > Variables)
}

export const onRequest: PagesFunction<Env> = ({ request, env }) => proxy(request, env.BACKEND_URL);
