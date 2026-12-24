// Thin client for the backend JSON API (/api/v1). Same origin: Vite proxy in dev, Pages Function in production.

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

let csrf = "";
export const setCsrf = (t: string) => { csrf = t; };

/** The session's CSRF token; a POST sent before the layout loaded the session (a shared link) fetches it first. */
async function csrfToken(): Promise<string> {
  if (!csrf) {
    try {
      const res = await fetch("/api/v1/session", { headers: { Accept: "application/json" }, credentials: "same-origin" });
      if (res.ok) csrf = ((await res.json()) as { csrf?: string }).csrf ?? "";
    } catch { /* the request below reports the network error */ }
  }
  return csrf;
}

// The backend sleeps on the free plan; tell the layout when a request is slow so it can explain the wait.
let pending = 0;
const emit = (slow: boolean) => window.dispatchEvent(new CustomEvent("api-slow", { detail: slow }));

function messageOf(body: unknown, status: number): string {
  const b = body as { error?: { message?: string }; detail?: unknown } | null;
  if (b?.error?.message) return b.error.message;
  if (typeof b?.detail === "string") return b.detail;
  if (status === 422) return "ข้อมูลที่กรอกไม่ถูกต้อง";
  if (status === 429) return "ขณะนี้มีผู้ใช้งานจำนวนมาก กรุณาลองใหม่อีกครั้งในอีกสักครู่";
  return "ขออภัยในความไม่สะดวก ระบบยังไม่สามารถดำเนินการได้ กรุณาลองใหม่อีกครั้ง";
}

export async function api<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  try {
    return await send<T>(path, init);
  } catch (e) {
    // the token came from a session that was replaced meanwhile (two first visits at once): get a fresh one, once
    if (!(e instanceof ApiError) || e.status !== 403 || !e.message.startsWith("CSRF")) throw e;
    csrf = "";
    return send<T>(path, init);
  }
}

async function send<T>(path: string, init: { method?: string; body?: unknown }): Promise<T> {
  const method = init.method ?? (init.body === undefined ? "GET" : "POST");
  const headers: Record<string, string> = { Accept: "application/json" };
  if (method !== "GET") {
    headers["Content-Type"] = "application/json";
    headers["X-CSRF-Token"] = await csrfToken();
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
    const savedAt = res.headers.get("x-spu-fallback"); // the edge worker answered from its saved copy
    if (savedAt) window.dispatchEvent(new CustomEvent("api-fallback", { detail: savedAt }));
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

/** multipart upload (files); the browser sets the boundary, the CSRF header is added here */
export async function apiForm<T>(path: string, form: FormData): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, { method: "POST", headers: { Accept: "application/json", "X-CSRF-Token": await csrfToken() },
      credentials: "same-origin", body: form });
  } catch {
    throw new ApiError(0, "เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ ตรวจสอบอินเทอร์เน็ตแล้วลองใหม่");
  }
  const body = res.headers.get("content-type")?.includes("json") ? await res.json() : null;
  if (!res.ok) throw new ApiError(res.status, messageOf(body, res.status));
  return body as T;
}

// ---- types (snake_case, as the API returns them) ----
export interface User {
  id: number; email: string; full_name: string; role: "applicant" | "staff" | "executive" | "admin";
  email_verified: boolean;
}
export interface Session { user: User | null; csrf: string; consent: boolean; console_url: string | null; can_manage?: boolean }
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
export interface DocSlot {
  kind: string; kind_th: string; uploaded: boolean; required?: boolean; pdf_only?: boolean;
  file?: { id: number; filename: string; size: number; content_type: string; uploaded_at: string };
}
export interface Application {
  id: number; program: string; program_slug: string; round: string; status: string; status_th: string;
  note: string; reference: string | null; created_at: string; program_id?: number; round_id?: number;
  documents?: DocSlot[]; stage?: number | null; missing?: string[]; submitted_at?: string | null; updated_at?: string;
}

// ---- the application form (same definition as the chat form) ----
export interface FormField {
  key: string; label: string; type: "text" | "tel" | "email" | "date" | "number" | "select" | "radio" | "check";
  req?: boolean; max?: number; opts?: string[]; w?: 1 | 2 | 4; hint?: string; ph?: string; pattern?: string;
  show_if?: Record<string, string>;
}
export interface FormSchema {
  sections: { id: string; title: string; fields: FormField[] }[];
  defaults: Record<string, string | boolean>; stages?: string[];
}
export type FormValues = Record<string, string | boolean | undefined>;
export interface QuizOption { id: string; label: string }
export interface QuizQuestion {
  id: string; type: "single" | "multi" | "grades" | "number"; required: boolean; question: string;
  options?: QuizOption[]; subjects?: QuizOption[]; scale?: number[]; max?: number;
}
export interface Match { program_id: number; slug: string; name_th: string; faculty: string; fit: number; reasons: string[]; url: string }
export interface QuizResult {
  assessment_id: string; created_at: string; summary: string; result_url: string; interests?: string[];
  scores: { domain: string; label: string; short?: string; score: number }[]; top: Match[]; also: Match[];
}

export interface SkillGap { skill: string; label: string; score: number; need: number; gap: number; tip: string }

// ---- find-my-faculty quiz (/quiz): likes + quick skill challenges ----
export interface MatchQuestion {
  id: string; part: "vibe" | "skill"; question: string; skill?: string; skill_label?: string;
  options: { id: string; label: string }[];
}
export interface MatchFit {
  program_id: number; slug: string; name_th: string; faculty: string; match: number; like: number; ready: number;
  reasons: string[]; gaps: SkillGap[];
}
export interface MatchResult {
  type: { id: string; name: string; about: string };
  likes: string[];
  skills: { id: string; label: string; score: number; tip: string }[];
  correct: number; total: number; top: MatchFit[]; target: MatchFit | null; note: string;
}
