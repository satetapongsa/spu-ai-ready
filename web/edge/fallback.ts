/**
 * Backend down (suspended, crashed, unreachable): public read-only API calls are answered from the saved copies in
 * _snapshot/api (scripts/snapshot-seo.mjs), everything else gets a plain JSON message. Nothing here can sign in,
 * submit or store anything.
 */
import { AnswerError, evaluate, questions } from "./quiz";
import { snapshotName, snapshotPage } from "./snapshot";

export const FALLBACK_HEADER = "x-spu-fallback";
const PUBLIC = /^\/api\/v1\/(home|admissions|connect|(programs|faculties|pages)\/[^/]+)$/;
const DOWN = "ขออภัยในความไม่สะดวก บริการส่วนนี้อยู่ระหว่างปรับปรุงระบบ ท่านยังดูข้อมูลหลักสูตร ค่าเล่าเรียน และรอบรับสมัครได้ตามปกติ";
const MAX_BODY = 4096;

interface Assets { fetch: (request: Request) => Promise<Response> }

/** True for answers that come from the host, not the application: 502 and up, or a 429 that is not the
 *  application's own (its rate limit answers in JSON; Render's for a stopped service does not). */
export const isDown = (res: Response) =>
  res.status >= 502 || (res.status === 429 && !(res.headers.get("content-type") ?? "").includes("json"));

export async function fallback(request: Request, assets: Assets | undefined): Promise<Response> {
  const url = new URL(request.url);
  const headers = { "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" };
  if (request.method === "POST" && url.pathname === "/api/v1/match") {
    try {
      const text = await request.text();
      if (text.length > MAX_BODY) throw new AnswerError("รูปแบบคำตอบไม่ถูกต้อง");
      const body = JSON.parse(text) as { answers?: unknown; program?: unknown } | null;
      return Response.json(evaluate(body?.answers, body?.program), { headers });
    } catch (e) {
      const message = e instanceof AnswerError ? e.message : "รูปแบบคำตอบไม่ถูกต้อง";
      return Response.json({ error: { code: 400, message } }, { status: 400, headers });
    }
  }
  if (request.method === "GET") {
    if (url.pathname === "/api/v1/match/questions") return Response.json(questions(), { headers });
    if (url.pathname === "/api/v1/session") {
      return Response.json({ user: null, csrf: "", consent: false, console_url: null }, { headers });
    }
    const name = PUBLIC.test(url.pathname) ? snapshotName(url.pathname.slice("/api/v1".length)) : null;
    const saved = name ? await snapshotPage<{ saved_at: string; data: unknown }>(assets, url.origin, `/api/${name}`) : null;
    if (saved) return Response.json(saved.data, { headers: { ...headers, [FALLBACK_HEADER]: saved.saved_at } });
  }
  return Response.json({ error: { code: 503, message: DOWN } }, { status: 503, headers });
}
