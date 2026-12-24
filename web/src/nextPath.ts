/**
 * Where to go after signing in: only a path on this site. The address is resolved the way the browser does it,
 * so forms like "/\host" or "/<tab>/host", which lead to another site, are refused too.
 */
export function nextPath(raw: string | null, origin = window.location.origin): string {
  if (!raw || !raw.startsWith("/")) return "/me";
  const url = new URL(raw, origin);
  const path = url.pathname + url.search + url.hash;
  return url.origin === origin && !path.startsWith("//") ? path : "/me";
}
