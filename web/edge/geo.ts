/**
 * GEO counters: when an AI crawler reads a page or an AI app sends a visitor, tell the backend (POST /api/v1/geo/hit)
 * in the background. The backend decides what counts; it stores day, kind, agent and path, never the IP.
 * Sent only with EDGE_KEY, so nobody else can add counts. Never delays or changes the page.
 */
const MAYBE_AI = /bot|crawl|spider|GPT|Claude|Perplexity|Google-Extended|GoogleOther|Applebot|Bytespider|Amazonbot|meta-externalagent|DuckAssist|MistralAI/i;

export function geoBeacon(request: Request, path: string, backend: string, edgeKey: string | undefined,
  ctx: { waitUntil(p: Promise<unknown>): void }): void {
  if (!edgeKey || request.method !== "GET") return;
  const ua = request.headers.get("user-agent") ?? "";
  const referer = request.headers.get("referer") ?? "";
  let external = false;
  try {
    external = referer !== "" && new URL(referer).host !== new URL(request.url).host;
  } catch {
    external = false;
  }
  if (!MAYBE_AI.test(ua) && !external) return;
  ctx.waitUntil(fetch(`${backend}/api/v1/geo/hit`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-SPU-Edge-Key": edgeKey },
    body: JSON.stringify({ user_agent: ua.slice(0, 500), referer: referer.slice(0, 500), path: path.slice(0, 200) }),
    signal: AbortSignal.timeout(10_000),
  }).catch(() => undefined));
}
