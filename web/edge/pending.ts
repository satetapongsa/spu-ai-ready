/**
 * "Leave your details" while the backend is down: a short form saved straight into its own Neon table
 * (docs/pending-applications.sql). No account, ID number or files are taken. The database login behind
 * APPLY_DATABASE_URL can only insert, so nothing here can read what was saved.
 */
import { neon } from "@neondatabase/serverless";
import { snapshotPage } from "./snapshot";

export const PENDING_PATH = "/api/pending-application";
const MAX_BODY = 2048;

export interface PendingEnv {
  APPLY_DATABASE_URL?: string; // secret; without it the form says it is not open
  APPLY_LIMIT?: { limit: (o: { key: string }) => Promise<{ success: boolean }> };
  ASSETS: { fetch: (request: Request) => Promise<Response> };
}

export interface Pending { full_name: string; phone: string; email: string; program_slug: string }

const headers = { "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" };
const fail = (status: number, message: string) =>
  Response.json({ error: { code: status, message } }, { status, headers });

/** The cleaned values, or the message for the first field that is wrong. */
export function parsePending(body: unknown): Pending | string {
  const b = (body && typeof body === "object" ? body : {}) as Record<string, unknown>;
  const text = (key: string) => (typeof b[key] === "string" ? (b[key] as string).trim() : "");
  const full_name = text("full_name").replace(/\s+/g, " ");
  const phone = text("phone").replace(/[\s-]/g, "");
  const email = text("email").toLowerCase();
  const program_slug = text("program_slug");
  if (full_name.length < 2 || full_name.length > 100 || /[\p{Cc}<>]/u.test(full_name)) return "กรุณากรอกชื่อและนามสกุล";
  if (!/^0\d{8,9}$/.test(phone)) return "กรุณากรอกเบอร์โทรศัพท์ 9-10 หลัก";
  if (email.length > 254 || !/^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$/.test(email)) return "กรุณากรอกอีเมลให้ถูกต้อง";
  if (!/^[a-z0-9-]{1,120}$/.test(program_slug)) return "กรุณาเลือกสาขาวิชา";
  if (b.consent !== true) return "กรุณายินยอมให้เก็บข้อมูลเพื่อการรับสมัคร";
  return { full_name, phone, email, program_slug };
}

async function insert(url: string, p: Pending) {
  const sql = neon(url);
  // a second send for the same email and program is ignored, and answered the same way as the first
  await sql`insert into pending_applications (full_name, phone, email, program_slug)
    values (${p.full_name}, ${p.phone}, ${p.email}, ${p.program_slug}) on conflict do nothing`;
}

export async function pendingApplication(request: Request, env: PendingEnv, save = insert): Promise<Response> {
  const url = new URL(request.url);
  if (request.method === "GET") return Response.json({ enabled: !!env.APPLY_DATABASE_URL }, { headers });
  if (request.method !== "POST") return fail(405, "Method not allowed");
  // only this site's own page may send: blocks forms posted from other sites
  if (request.headers.get("origin") !== url.origin
    || !(request.headers.get("content-type") ?? "").startsWith("application/json")) return fail(403, "ไม่อนุญาต");
  if (!env.APPLY_DATABASE_URL) return fail(503, "ขณะนี้ยังไม่เปิดรับฝากข้อมูล กรุณากลับมาใหม่ภายหลัง");
  const key = request.headers.get("cf-connecting-ip") ?? "unknown";
  if (env.APPLY_LIMIT && !(await env.APPLY_LIMIT.limit({ key })).success) {
    return fail(429, "ส่งข้อมูลบ่อยเกินไป กรุณารอสักครู่แล้วลองใหม่");
  }
  let body: unknown = null;
  try {
    const raw = await request.text();
    if (raw.length <= MAX_BODY) body = JSON.parse(raw);
  } catch { /* reported as a missing field below */ }
  // hidden field that people never see; scripts that fill every field are dropped quietly
  if (body && (body as { website?: unknown }).website) return Response.json({ ok: true }, { headers });
  const parsed = parsePending(body);
  if (typeof parsed === "string") return fail(400, parsed);
  const home = await snapshotPage<{ data: { faculties: { programs: { slug: string }[] }[] } }>(
    env.ASSETS, url.origin, "/api/home");
  if (home && !home.data.faculties.some((f) => f.programs.some((p) => p.slug === parsed.program_slug))) {
    return fail(400, "กรุณาเลือกสาขาวิชา");
  }
  try {
    await save(env.APPLY_DATABASE_URL, parsed);
  } catch (e) {
    console.error("pending application not saved:", e instanceof Error ? e.name : "error"); // never the values
    return fail(503, "บันทึกข้อมูลไม่สำเร็จ กรุณาลองใหม่อีกครั้ง");
  }
  return Response.json({ ok: true }, { headers });
}
