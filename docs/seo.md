# SEO

The public site is a React app on Cloudflare; the data lives in the backend on Render. A React app alone sends an
empty page, so search engines, link previews (LINE, Facebook, X) and many AI crawlers would see nothing. SEO is
therefore done at the edge.

## How a page is served

```
browser / Googlebot ──► Cloudflare Worker (web/edge/worker.ts)
                          ├─ /api/*, llms.txt, robots.txt, sitemap.xml ──► proxied to Render
                          ├─ files (/assets, /fonts, og.png ...) ──► static assets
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
- `og.png` (1200x630) is the link preview image; `manifest.webmanifest` and icons for phones.
- Fonts are WOFF2, preloaded and cached for a year.
- Pages served by the backend itself (`spu-web-xxxx.onrender.com`) send `X-Robots-Tag: noindex` when `SITE_URL` is
  a different address, so they do not compete with the real site as duplicate content.

## Setup after deploy

1. Set `SITE_URL` (env group `spu-shared` on Render) to the Cloudflare address.
2. Google Search Console: add the site as a URL-prefix property, choose "HTML tag", copy only the `content` code into
   `GOOGLE_SITE_VERIFICATION` on spu-web, redeploy, press Verify, then submit `https://<site>/sitemap.xml`.
3. Bing Webmaster Tools: same with `BING_SITE_VERIFICATION` (or import from Search Console).
4. Check a page with Google's Rich Results Test and a link preview by pasting a program URL into LINE or Facebook.
