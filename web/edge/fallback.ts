/**
 * Backend down (suspended, crashed, unreachable): public read-only API calls are answered from the saved copies in
 * _snapshot/api (scripts/snapshot-seo.mjs), everything else gets a plain JSON message. Nothing here can sign in,
 * submit or store anything.
 */
import { snapshotName, snapshotPage } from "./snapshot";

export const FALLBACK_HEADER = "x-spu-fallback";
const PUBLIC = /^\/api\/v1\/(home|admissions|connect|(programs|faculties|pages)\/[^/]+)$/;
const DOWN = "ระบบส่วนนี้หยุดให้บริการชั่วคราว ดูหลักสูตร ค่าเทอม และรอบรับสมัครได้ตามปกติ";

interface Assets { fetch: (request: Request) => Promise<Response> }

/** True for answers that come from the host, not the application: 5xx, or Render's own 429 for a stopped service. */
export const isDown = (res: Response) =>
  res.status >= 502 || (res.status === 429 && res.headers.has("x-render-routing"));

export async function fallback(request: Request, assets: Assets | undefined): Promise<Response> {
  const url = new URL(request.url);
  const headers = { "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" };
  if (request.method === "GET") {
    if (url.pathname === "/api/v1/session") {
      return Response.json({ user: null, csrf: "", consent: false, console_url: null }, { headers });
    }
    const name = PUBLIC.test(url.pathname) ? snapshotName(url.pathname.slice("/api/v1".length)) : null;
    const saved = name ? await snapshotPage<{ saved_at: string; data: unknown }>(assets, url.origin, `/api/${name}`) : null;
    if (saved) return Response.json(saved.data, { headers: { ...headers, [FALLBACK_HEADER]: saved.saved_at } });
  }
  return Response.json({ error: { code: 503, message: DOWN } }, { status: 503, headers });
}
