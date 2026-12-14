/* ---- host bridge: the MCP Apps postMessage protocol (Claude, ChatGPT and other hosts). Every host that shows this
   page waits for ui/initialize -> ui/notifications/initialized, so the handshake always runs first; the older
   ChatGPT-only window.openai API is used only when no host answers it. ---- */
let seq = 0;
const waiting = {};
const toolResultHandlers = [];
function rpc(method, params, ms = 20000) {
  return new Promise((resolve, reject) => {
    const id = ++seq;
    waiting[id] = { resolve, reject };
    window.parent.postMessage({ jsonrpc: "2.0", id, method, params }, "*");
    setTimeout(() => { if (waiting[id]) { delete waiting[id]; reject(new Error("timeout")); } }, ms);
  });
}
function notify(method, params) { window.parent.postMessage({ jsonrpc: "2.0", method, params }, "*"); }
function unwrap(r) {
  if (r && r.structuredContent && Object.keys(r.structuredContent).length) return r.structuredContent;
  const text = r && r.content && r.content.find && r.content.find((c) => c.type === "text");
  if (text) { try { return JSON.parse(text.text); } catch { return { error: text.text }; } }
  return r;
}
window.addEventListener("message", (e) => {
  if (e.source !== window.parent) return;
  const m = e.data;
  if (!m || m.jsonrpc !== "2.0") return;
  if (m.id != null && waiting[m.id] && !m.method) {
    const w = waiting[m.id]; delete waiting[m.id];
    m.error ? w.reject(new Error(m.error.message || "error")) : w.resolve(m.result);
  } else if (m.method === "ui/notifications/host-context-changed") {
    applyTheme(m.params);
  } else if (m.method === "ui/notifications/tool-result") {
    const data = unwrap(m.params);
    toolResultHandlers.forEach((fn) => fn(data));
  }
});
function applyTheme(ctx) {
  const t = ctx && ctx.theme;
  if (t === "dark" || t === "light") document.documentElement.dataset.theme = t;
}
if (window.openai && window.openai.theme) applyTheme({ theme: window.openai.theme });
else if (window.matchMedia("(prefers-color-scheme: dark)").matches) document.documentElement.dataset.theme = "dark";
let legacy = null; // window.openai, only when the host did not answer the handshake
const ready = rpc("ui/initialize", { protocolVersion: "2026-01-26", appInfo: { name: "spu-ai-ready", version: "1.2.0" },
                                    clientInfo: { name: "spu-ai-ready", version: "1.2.0" }, appCapabilities: {},
                                    capabilities: {} }, 4000)
  .then((r) => { applyTheme(r && r.hostContext); notify("ui/notifications/initialized", {}); resize(); })
  .catch(() => { legacy = window.openai || null; });
async function callTool(name, args) {
  await ready;
  const r = legacy ? await legacy.callTool(name, args) : await rpc("tools/call", { name, arguments: args }, 45000);
  if (r && r.isError) {
    const msg = unwrap(r);
    throw new Error((msg && msg.error) || "เครื่องมือตอบผิดพลาด");
  }
  return unwrap(r);
}
/** The result of the tool that opened this page (MCP Apps notification, or window.openai on older hosts). */
function onToolResult(fn) {
  toolResultHandlers.push(fn);
  const out = window.openai && window.openai.toolOutput;
  if (out && Object.keys(out).length) fn(out);
  window.addEventListener("openai:set_globals", () => {
    const o = window.openai && window.openai.toolOutput;
    if (o && Object.keys(o).length) fn(o);
  });
}
async function sendToChat(text) {
  await ready;
  if (legacy && legacy.sendFollowUpMessage) return legacy.sendFollowUpMessage({ prompt: text });
  try { await rpc("ui/message", { role: "user", content: [{ type: "text", text }] }); }
  catch { await rpc("ui/message", { role: "user", content: { type: "text", text } }); }
}
function openLink(url) {
  if (legacy && legacy.openExternal) return legacy.openExternal({ href: url });
  rpc("ui/open-link", { url }).catch(() => window.open(url, "_blank", "noopener"));
}
function fullscreen() {
  if (legacy && legacy.requestDisplayMode) return legacy.requestDisplayMode({ mode: "fullscreen" });
  rpc("ui/request-display-mode", { mode: "fullscreen" }).catch(() => undefined);
}
/* The content's own height, not scrollHeight: scrollHeight never drops below the frame the host already gave us,
   so a page that gets shorter (the quiz turning into its result) would keep a tall empty frame. */
function contentHeight() {
  const b = document.body, cs = getComputedStyle(b);
  return Math.ceil(b.getBoundingClientRect().height + parseFloat(cs.marginTop) + parseFloat(cs.marginBottom));
}
function resize() {
  const height = contentHeight();
  if (legacy) { if (legacy.notifyIntrinsicHeight) legacy.notifyIntrinsicHeight(height); return; }
  notify("ui/notifications/size-changed", { width: document.documentElement.scrollWidth, height });
}
if (window.ResizeObserver) new ResizeObserver(() => resize()).observe(document.body);

/* plain DOM with textContent only: labels come from our server, still never inserted as HTML */
function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "class") n.className = v; else if (k === "text") n.textContent = v; else n.setAttribute(k, v === true ? "" : v);
  }
  kids.forEach((k) => k != null && k !== false && n.append(k));
  return n;
}
