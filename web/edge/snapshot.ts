/**
 * Last-resort copies of the SEO files and page content, shipped with the static assets (web/public/_snapshot,
 * written by scripts/snapshot-seo.mjs). Render's free plan sleeps at night and a fresh worker instance has no
 * copy in memory, so without these a crawler arriving then got an empty page or a 503 for the sitemap.
 * They are read only through the ASSETS binding; the worker answers 404 to anyone asking for /_snapshot/ directly,
 * so search engines never see them as duplicate pages.
 */

export const SNAPSHOT_PREFIX = "/_snapshot/";

interface Assets { fetch: (request: Request) => Promise<Response> }

export interface SnapshotFile { type: string; site: string | null; body: string }

/** "/" -> "index", "/programs/accounting" -> "programs/accounting"; anything unexpected -> null. */
export function snapshotName(path: string): string | null {
  if (path === "/") return "index";
  const name = path.replace(/^\/+/, "").replace(/\/+$/, "");
  return /^[a-z0-9][a-z0-9._-]*(\/[a-z0-9][a-z0-9._-]*)*$/i.test(name) && !name.includes("..") ? name : null;
}

async function readJson<T>(assets: Assets | undefined, origin: string, file: string): Promise<T | null> {
  if (!assets) return null;
  try {
    const res = await assets.fetch(new Request(`${origin}${SNAPSHOT_PREFIX}${file}`));
    if (!res.ok || !(res.headers.get("content-type") ?? "").includes("json")) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

/** Snapshot of /robots.txt, /sitemap.xml, /llms.txt ... (stored as files/llms.txt.json and so on). */
export const snapshotFile = (assets: Assets | undefined, origin: string, path: string) => {
  const name = snapshotName(path);
  return name ? readJson<SnapshotFile>(assets, origin, `files/${name}.json`) : Promise.resolve(null);
};

/** Snapshot of the backend's /api/v1/seo answer for one page (pages/programs/accounting.json and so on). */
export const snapshotPage = <T>(assets: Assets | undefined, origin: string, path: string) => {
  const name = snapshotName(path);
  return name ? readJson<T>(assets, origin, `pages/${name}.json`) : Promise.resolve(null);
};
