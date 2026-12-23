"""Check what search engines and AI answer engines see on the live site (the AEO path, for AIs without MCP).

Run:  python scripts/aeo_check.py [site address]    (default: SITE_URL or the Cloudflare address)
Reads only public pages; changes nothing. Exit code 1 when a check fails.
"""
from __future__ import annotations

import os
import re
import sys
from urllib.robotparser import RobotFileParser

import httpx

SITE = (sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SITE_URL", "https://spu-ai-ready.spu-th.workers.dev"))
SITE = SITE.rstrip("/")
# who reads the site for AI answers: Google (AI Overviews, AI Mode, Gemini), Bing (Copilot), ChatGPT, Claude, Perplexity
BOTS = ["Googlebot", "Google-Extended", "Bingbot", "OAI-SearchBot", "ChatGPT-User", "Claude-SearchBot", "PerplexityBot"]
fails: list[str] = []


def ok(cond: bool, label: str) -> None:
    print(("PASS " if cond else "FAIL ") + label)
    if not cond:
        fails.append(label)


def text_of(html: str) -> str:
    html = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def check_page(c: httpx.Client, path: str) -> None:
    r = c.get(SITE + path)
    h = r.text
    meta = dict(re.findall(r'<meta name="(description|robots)" content="([^"]*)"', h))
    types = set(re.findall(r'"@type":\s*"(\w+)"', h))
    words = len(text_of(h))
    ok(r.status_code == 200 and "<title>" in h and meta.get("description") and f'rel="canonical"' in h,
       f"{path}: 200, title, description, canonical")
    ok(meta.get("robots", "").startswith("index") and "max-snippet:-1" in meta.get("robots", ""),
       f"{path}: indexable with full snippets ({meta.get('robots')})")
    ok(words > 300, f"{path}: content readable without JavaScript ({words} characters)")
    ok(bool(types), f"{path}: structured data {sorted(types)[:5]}")


def main() -> int:
    print(f"AEO check: {SITE}\n")
    c = httpx.Client(timeout=90, follow_redirects=True, headers={"User-Agent": "aeo-check/1.0"})

    robots = c.get(SITE + "/robots.txt")
    rp = RobotFileParser()
    rp.parse(robots.text.splitlines())
    ok(robots.status_code == 200, "robots.txt is served")
    for bot in BOTS:
        ok(rp.can_fetch(bot, SITE + "/programs"), f"robots.txt lets {bot} read public pages")
    ok(not rp.can_fetch("Googlebot", SITE + "/me"), "robots.txt keeps private pages (/me) out")

    sm = c.get(SITE + "/sitemap.xml")
    urls = re.findall(r"<loc>([^<]+)</loc>", sm.text)
    ok(sm.status_code == 200 and len(urls) > 10, f"sitemap.xml lists {len(urls)} pages")
    ok(f"Sitemap: {SITE}/sitemap.xml" in robots.text, "robots.txt points to the sitemap")

    for name in ("llms.txt", "llms-full.txt"):
        r = c.get(f"{SITE}/{name}")
        ok(r.status_code == 200 and len(r.text) > 500, f"{name} is served ({len(r.text)} characters; used by "
                                                       "ChatGPT/Claude/Perplexity, Google ignores it)")
        if name == "llms.txt":
            ok(len(r.text) <= 6000, f"llms.txt is {len(r.text):,} characters (some AI readers stop at about 6,000)")
            links = sorted({u for u in re.findall(r"\]\((https?://[^)]+)\)", r.text) if u.startswith(SITE)})
            dead = [u for u in links if c.get(u).status_code != 200]
            ok(len(links) > 10 and not dead, f"all {len(links)} links in llms.txt open {dead or ''}")

    home = c.get(SITE + "/").text
    ok('name="google-site-verification"' in home, "Google Search Console verification tag on the home page")

    programs = [u.removeprefix(SITE) for u in urls if "/programs/" in u]
    for path in ["/", "/programs", "/admissions", *programs[:2]]:
        check_page(c, path)

    print(f"\n{len(fails)} failed" if fails else "\nALL PASS")
    print("\nNot checkable from here (Google account): Search Console > Sitemaps (submitted?), Pages (indexed count),"
          "\nPerformance > Search appearance (AI features). Quick look: search  site:" + SITE.split("//")[1])
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
