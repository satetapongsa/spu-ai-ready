// Thin client for the backend JSON API (/api/v1). Same origin: Vite proxy in dev, Pages Function in production.

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

let csrf = "";
export const setCsrf = (t: string) => { csrf = t; };

// The backend sleeps on the free plan; tell the layout when a request is slow so it can explain the wait.
let pending = 0;
const emit = (slow: boolean) => window.dispatchEvent(new CustomEvent("api-slow", { detail: slow }));

function messageOf(body: unknown, status: number): string {
  const b = body as { error?: { message?: string }; detail?: unknown } | null;
  if (b?.error?.message) return b.error.message;
  if (typeof b?.detail === "string") return b.detail;
  if (status === 422) return "ข้อมูลที่กรอกไม่ถูกต้อง";
  if (status === 429) return "ส่งคำขอถี่เกินไป กรุณารอสักครู่";
  return "ระบบขัดข้อง กรุณาลองใหม่อีกครั้ง";
}

export async function api<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  const method = init.method ?? (init.body === undefined ? "GET" : "POST");
  const headers: Record<string, string> = { Accept: "application/json" };
  if (method !== "GET") {
    headers["Content-Type"] = "application/json";
    headers["X-CSRF-Token"] = csrf;
  }
  pending += 1;
  const timer = window.setTimeout(() => emit(true), 2500);
  try {
    const res = await fetch(path, {
      method,
      headers,
      credentials: "same-origin",
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
    });
    const body = res.headers.get("content-type")?.includes("json") ? await res.json() : null;
    if (!res.ok) throw new ApiError(res.status, messageOf(body, res.status));
    return body as T;
  } catch (e) {
    if (e instanceof ApiError) throw e;
    throw new ApiError(0, "เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ ตรวจสอบอินเทอร์เน็ตแล้วลองใหม่");
  } finally {
    window.clearTimeout(timer);
    pending -= 1;
    if (pending === 0) emit(false);
  }
}

// ---- types (snake_case, as the API returns them) ----
export interface User { id: number; email: string; full_name: string; role: "applicant" | "staff" | "admin" }
export interface Session { user: User | null; csrf: string; consent: boolean; console_url: string | null }
export interface Program {
  id: number; slug: string; name_th: string; name_en: string; faculty: string; degree: string; years: number;
  tuition_per_term_thb: number; summary: string; careers: string; skills: string[]; is_open: boolean; url: string;
}
export interface Faculty { slug: string; name_th: string; name_en: string; summary: string; programs: Program[] }
export interface Round {
  id: number; name: string; year: number; open_at: string; close_at: string;
  state: "open" | "upcoming" | "closed"; requirements: string;
}
export interface Hit { title: string; url: string; text: string; score: number; kind: string }
export interface Recommendation { program_id: number; slug: string; name_th: string; faculty: string; score: number; reasons: string[] }
export interface Application {
  id: number; program: string; program_slug: string; round: string; status: string; status_th: string;
  note: string; reference: string | null; created_at: string;
}
