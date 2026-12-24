# SEO

The public site is a React app on Cloudflare; the data lives in the backend on Render. A React app alone sends an
empty page, so search engines, link previews (LINE, Facebook, X) and many AI crawlers would see nothing. SEO is
therefore done at the edge.

## How a page is served

```
browser / Googlebot ──► Cloudflare Worker (web/edge/worker.ts)
                          ├─ /api/*, llms.txt, robots.txt, sitemap.xml ──► proxied to Render
                          ├─ files (/assets, /fonts, og-share.png ...) ──► static assets
                          └─ pages ──► index.html + GET /api/v1/seo?path=... (web/edge/seo.ts)
                                        writes in: <title>, description, canonical, robots,
                                        Open Graph + Twitter card, JSON-LD, page content as HTML
```

- `app/spu/seo.py` builds the data for each page from the database: title, description (160 chars), canonical URL,
  `robots`, JSON-LD and a plain HTML copy of the content. All text is HTML-escaped.
- The Worker caches that answer for 10 minutes and waits at most 2.5 s for it. If Render is asleep the page is sent
  without page-specific tags, so visitors never wait for SEO.
- When React starts it replaces the HTML copy with the real page; `web/src/seo.ts` keeps the title, description and
  canonical up to date when moving between pages.
- `/programs/` redirects (301) to `/programs`, so each page has one address. Unknown pages return 404.

## What each page gets

| Page | JSON-LD (Schema.org) |
|---|---|
| `/` | CollegeOrUniversity (with logo), WebSite with SearchAction (site search box) |
| `/programs` | ItemList of programs, BreadcrumbList |
| `/faculties/{slug}` | CollegeOrUniversity (faculty, part of the university), ItemList, BreadcrumbList |
| `/programs/{slug}` | EducationalOccupationalProgram (degree, years, tuition, careers, application dates), BreadcrumbList |
| `/admissions` | Event for each admission round, BreadcrumbList |
| `/pages/{slug}` | WebPage with dateModified, BreadcrumbList |
| `/me`, `/login`, `/register`, `/applications/*` | none, `noindex` |

Program pages link to their faculty and to the other programs of the same faculty (internal links help crawling).

## Other pieces

- `sitemap.xml`: home, lists, every open program, every faculty and info page, with `lastmod`.
- `robots.txt`: private paths blocked; AI search crawlers allowed; AI training crawlers follow `ALLOW_AI_TRAINING`.
- `llms.txt` / `llms-full.txt`: plain text for AI answer engines (see AEO in the README).
- `og-share.png` (1200x630) is the link preview image (new name when it changes, so chat apps fetch it again; `og.png` stays for old links); `manifest.webmanifest` and icons for phones.
- Fonts are WOFF2, preloaded and cached for a year.
- Pages served by the backend itself (`spu-web-xxxx.onrender.com`) send `X-Robots-Tag: noindex` when `SITE_URL` is
  a different address, so they do not compete with the real site as duplicate content.

## Staying indexed when Render sleeps

- One pinger only: the Worker's cron (`web/edge/wake.ts`) pings the backend and the public MCP server every 10 minutes, 08:00-17:00 Thai time
  by default; hours, days, interval and services are `WAKE_*` variables in the Cloudflare dashboard. Do not add an
  outside monitor on the Render services: it uses up the free instance hours and Render suspends them.
- The Worker keeps the last good SEO answer for each page in memory and serves it when the backend is slow, then
  refreshes it in the background.
- The Search Console tag comes from the Worker config (`GOOGLE_SITE_VERIFICATION` in `wrangler.jsonc`), so
  verification works even when the backend is asleep.

## IndexNow (Bing, ChatGPT search, Copilot, DuckDuckGo, Yandex)

`INDEXNOW_KEY` is set in both `wrangler.jsonc` (the Worker serves it at `/<key>.txt`) and Render. Every time spu-web
starts it sends all sitemap URLs to IndexNow (`app/spu/indexnow.py`); `python -m spu.manage indexnow` sends them by hand.
Google does not use IndexNow.

## AEO for AIs without MCP (Gemini, Google AI Overviews / AI Mode, Perplexity)

These AIs do not call our tools; they read the public pages and answer with a link (diagram:
[diagrams/two-channels.png](diagrams/two-channels.png)). Google's guide "Optimizing for generative AI" says its AI features
use the normal Search ranking: pages must be indexed and allowed a snippet, the site verified in Search Console, the
content specific and accurate. Google ignores `llms.txt` (kept for ChatGPT, Claude and Perplexity) and needs no special
schema for AI. Every indexable page sends `max-snippet:-1, max-image-preview:large` so answers may quote it in full.

Check the live site the way crawlers see it (read only):

```bash
python scripts/aeo_check.py            # inside app/, or: docker compose run --rm mcp python scripts/aeo_check.py
```

It checks robots.txt for Googlebot, Bingbot and the AI search crawlers, the sitemap, llms.txt, the Search Console tag,
and on sample pages: title, description, canonical, indexable with full snippets, text readable without JavaScript and
structured data. Indexed page counts and AI-feature reports are only in Search Console.

## Setup after deploy

1. `SITE_URL` (env group `spu-shared` on Render) = the Cloudflare address.
2. Google Search Console: add a **URL prefix** property with the site address, choose **HTML tag**, copy only the
   `content` value into `GOOGLE_SITE_VERIFICATION` in `wrangler.jsonc`, push, wait for the Cloudflare build, press
   **Verify**. Then Sitemaps: submit `sitemap.xml`, and URL Inspection: request indexing for the home page.
3. Bing Webmaster Tools: "Import from Google Search Console" (no code needed).
4. Check: search `site:<address>` after a few days; test pages with Google's Rich Results Test.
