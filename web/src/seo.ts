import { useEffect } from "react";

interface PageSeo { title: string; description: string; canonical: string; robots: string }

function setMeta(selector: string, make: () => HTMLElement, attr: string, value: string) {
  let el = document.head.querySelector<HTMLElement>(selector);
  if (!el) { el = make(); document.head.appendChild(el); }
  el.setAttribute(attr, value);
}

const meta = (key: string, name: string) => () => {
  const m = document.createElement("meta");
  m.setAttribute(key, name);
  return m;
};

/**
 * Keep the tab title, description and canonical link in step with the page when moving around inside the app.
 * The first load already has them, written by the edge worker (edge/seo.ts); this covers client-side navigation.
 * Uses plain fetch so a sleeping backend does not show the "waking up" banner just for a title.
 */
export function usePageSeo(pathname: string) {
  useEffect(() => {
    const ctrl = new AbortController();
    fetch(`/api/v1/seo?path=${encodeURIComponent(pathname)}`, { signal: ctrl.signal })
      .then((r) => (r.ok ? (r.json() as Promise<PageSeo>) : null))
      .then((s) => {
        if (!s) return;
        document.title = s.title;
        setMeta('meta[name="description"]', meta("name", "description"), "content", s.description);
        setMeta('meta[name="robots"]', meta("name", "robots"), "content", s.robots);
        setMeta('meta[property="og:title"]', meta("property", "og:title"), "content", s.title);
        setMeta('meta[property="og:description"]', meta("property", "og:description"), "content", s.description);
        setMeta('meta[property="og:url"]', meta("property", "og:url"), "content", s.canonical);
        setMeta('link[rel="canonical"]', () => { const l = document.createElement("link"); l.rel = "canonical"; return l; },
          "href", s.canonical);
      })
      .catch(() => { /* titles are a nicety: ignore network errors */ });
    return () => { ctrl.abort(); };
  }, [pathname]);
}
