/**
 * Wake-up pinger: Render free services sleep after 15 minutes idle, so the Worker's cron (every 5 minutes, see
 * wrangler.jsonc "triggers") calls /healthz on each service while people are likely to visit.
 *
 * Settings live in the Cloudflare dashboard (Worker > Settings > Variables and Secrets), so they change without a
 * code change; "keep_vars" in wrangler.jsonc stops a deploy from removing them. Every setting is optional:
 *   WAKE_ENABLED   "on" | "off"                            default on
 *   WAKE_URLS      service addresses, comma separated      default BACKEND_URL
 *   WAKE_HOURS     Thai time, "8-17" or "0-24" (all day)   default 8-17
 *   WAKE_DAYS      "all" | "weekdays" | "mon,tue,..."      default all
 *   WAKE_EVERY_MIN 5, 10 or 15 (Render sleeps after 15)    default 10
 */
import { validBackend } from "./proxy";

export interface WakeEnv {
  BACKEND_URL?: string;
  WAKE_ENABLED?: string; WAKE_URLS?: string; WAKE_HOURS?: string; WAKE_DAYS?: string; WAKE_EVERY_MIN?: string;
}

export interface WakePlan { enabled: boolean; urls: string[]; from: number; to: number; days: number[]; every: number }

const MAX_URLS = 5;
const DAY_NAMES = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
const THAI_OFFSET_MS = 7 * 3600 * 1000;
const TIMEOUT_MS = 60_000; // a sleeping Render service needs 30-60 s to start

/** Reads the settings; anything malformed falls back to its default instead of stopping the pinger. */
export function wakePlan(env: WakeEnv): WakePlan {
  const enabled = (env.WAKE_ENABLED ?? "on").trim().toLowerCase() !== "off";
  const urls = (env.WAKE_URLS?.trim() ? env.WAKE_URLS : env.BACKEND_URL ?? "")
    .split(",").map((u) => u.trim().replace(/\/+$/, "")).filter(validBackend).slice(0, MAX_URLS);
  const h = /^(\d{1,2})\s*-\s*(\d{1,2})$/.exec(env.WAKE_HOURS?.trim() ?? "");
  const [from, to] = h && +h[1] < +h[2] && +h[2] <= 24 ? [+h[1], +h[2]] : [8, 17];
  const d = (env.WAKE_DAYS ?? "all").trim().toLowerCase();
  let days = d === "weekdays" ? [1, 2, 3, 4, 5]
    : d === "all" || !d ? [0, 1, 2, 3, 4, 5, 6] : d.split(",").map((x) => DAY_NAMES.indexOf(x.trim().slice(0, 3)));
  days = days.filter((x) => x >= 0);
  if (!days.length) days = [0, 1, 2, 3, 4, 5, 6];
  const every = [5, 10, 15].includes(Number(env.WAKE_EVERY_MIN)) ? Number(env.WAKE_EVERY_MIN) : 10;
  return { enabled, urls, from, to, days, every };
}

/** True when this cron tick (UTC time) should ping. */
export function shouldWake(plan: WakePlan, now: Date): boolean {
  const thai = new Date(now.getTime() + THAI_OFFSET_MS);
  const hour = thai.getUTCHours();
  return plan.enabled && plan.urls.length > 0 && plan.days.includes(thai.getUTCDay())
    && hour >= plan.from && hour < plan.to && thai.getUTCMinutes() % plan.every < 5;
}

export async function wake(env: WakeEnv, now = new Date()): Promise<void> {
  const plan = wakePlan(env);
  if (!shouldWake(plan, now)) return;
  const results = await Promise.all(plan.urls.map(async (url) => {
    const started = Date.now();
    try {
      const res = await fetch(`${url}/healthz`, { signal: AbortSignal.timeout(TIMEOUT_MS) });
      return `${url} ${res.status} ${Date.now() - started}ms`;
    } catch {
      return `${url} no answer`;
    }
  }));
  console.log("wake", results.join(" | "));
}
