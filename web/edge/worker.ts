/**
 * Cloudflare Worker entry (wrangler.jsonc at the repo root): the React build is served as static assets;
 * only the paths in run_worker_first reach this code and are forwarded to the backend.
 */
import { isProxied, proxy } from "./proxy";

interface Env {
  BACKEND_URL: string;
  ASSETS: { fetch: (request: Request) => Promise<Response> };
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const path = new URL(request.url).pathname;
    return isProxied(path) ? proxy(request, env.BACKEND_URL) : env.ASSETS.fetch(request);
  },
};
