#!/usr/bin/env node
/**
 * Writes the edge snapshots (web/public/_snapshot) from the backend: the SEO files (robots.txt, sitemap.xml,
 * llms.txt, llms-full.txt, ai-index.json) and the /api/v1/seo answer of every page in the sitemap.
 * The worker uses them only when Render is asleep and it has no copy in memory (web/edge/snapshot.ts), so
 * crawlers at night still get the full page. Run it after the data changes, then commit and deploy:
 *
 *   node scripts/snapshot-seo.mjs [backend-url]
 *
 * The backend address defaults to BACKEND_URL in wrangler.jsonc. Only public content is fetched.
 */
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const out = join(root, "web", "public", "_snapshot");
const FILES = ["/robots.txt", "/sitemap.xml", "/llms.txt", "/llms-full.txt", "/ai-index.json"];
const NAME = /^[a-z0-9][a-z0-9._-]*(\/[a-z0-9][a-z0-9._-]*)*$/i;

async function backendUrl() {
  if (process.argv[2]) return process.argv[2];
  const conf = await readFile(join(root, "wrangler.jsonc"), "utf8");
  const m = /"BACKEND_URL"\s*:\s*"([^"]+)"/.exec(conf);
  if (!m) throw new Error("BACKEND_URL not found in wrangler.jsonc");
  return m[1];
}

async function get(url, tries = 3) {
  for (let i = 1; ; i++) {
    try {
      const res = await fetch(url, { signal: AbortSignal.timeout(90_000) }); // Render may need a minute to wake
      if (res.ok) return res;
      if (i >= tries) throw new Error(`${res.status} ${url}`);
    } catch (e) {
      if (i >= tries) throw e;
    }
    await new Promise((r) => setTimeout(r, 5000));
  }
}

const nameOf = (path) => (path === "/" ? "index" : path.replace(/^\/+|\/+$/g, ""));

async function save(rel, data) {
  const file = join(out, rel);
  await mkdir(dirname(file), { recursive: true });
  await writeFile(file, JSON.stringify(data));
}

const backend = (await backendUrl()).replace(/\/+$/, "");
if (!/^https:\/\/[a-z0-9.-]+$/i.test(backend) && !/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(backend)) {
  throw new Error(`not a backend address: ${backend}`);
}
await get(`${backend}/healthz`);
await rm(out, { recursive: true, force: true });

let sitemap = "";
for (const path of FILES) {
  const res = await get(backend + path);
  const body = await res.text();
  if (path === "/sitemap.xml") sitemap = body;
  await save(`files/${nameOf(path)}.json`,
    { type: res.headers.get("content-type") ?? "text/plain", site: res.headers.get("x-spu-site-url"), body });
}

const paths = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => new URL(m[1]).pathname)
  .filter((p) => p === "/" || NAME.test(p.replace(/^\/+/, "")));
let pages = 0;
for (const path of paths) {
  const res = await get(`${backend}/api/v1/seo?path=${encodeURIComponent(path)}`);
  const seo = await res.json();
  if (seo.status !== 200 || typeof seo.title !== "string") continue;
  await save(`pages/${nameOf(path)}.json`, { ...seo, site_url: res.headers.get("x-spu-site-url") });
  pages++;
}
// public read-only API answers, shown by the site while the backend is down (web/edge/fallback.ts)
let savedAt = new Date().toISOString();
let api = 0;
async function saveApi(name) {
  const data = await (await get(`${backend}/api/v1/${name}`)).json();
  await save(`pages/api/${name}.json`, { saved_at: savedAt, data });
  api++;
  return data;
}

const home = await (await get(`${backend}/api/v1/home`)).json();
savedAt = home.source?.synced_at ?? savedAt; // the date shown is when the data was read, not when it was copied
await saveApi("home");
const info = await saveApi("admissions");
await saveApi("connect");
for (const faculty of home.faculties) {
  if (NAME.test(faculty.slug)) await saveApi(`faculties/${faculty.slug}`);
  for (const p of faculty.programs) if (NAME.test(p.slug)) await saveApi(`programs/${p.slug}`);
}
for (const path of new Set([...paths, ...info.pages.map((p) => p.url)])) {
  const name = path.replace(/^\//, "");
  if (name.startsWith("pages/") && NAME.test(name)) await saveApi(name);
}
console.log(`snapshot: ${FILES.length} files, ${pages} of ${paths.length} pages, ${api} API answers -> web/public/_snapshot`);
