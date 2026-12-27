import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api";
import Icon, { type IconName } from "../components/Icon";
import { safeHref } from "../format";

interface Source { n: number; title: string; url: string }
interface Msg { role: "user" | "assistant"; content: string; sources?: Source[]; error?: boolean }

// suggested questions on the empty chat, one small tab per topic; a "to" entry opens a page instead
interface Topic { title: string; icon: IconName; items: { q: string; to?: string }[] }
const TOPICS: Topic[] = [
  { title: "เลือกสาขา", icon: "star", items: [
    { q: "ทำแบบทดสอบหาคณะที่ใช่ (2 นาที)", to: "/quiz" },
    { q: "ชอบเขียนโปรแกรม ควรเรียนสาขาไหน" },
    { q: "ชอบวาดรูปและออกแบบ เรียนอะไรดี" },
  ] },
  { title: "หลักสูตร", icon: "book", items: [
    { q: "มีคณะและสาขาอะไรบ้าง" },
    { q: "วิทยาการคอมพิวเตอร์เรียนอะไร จบไปทำงานอะไร" },
    { q: "หลักสูตรนานาชาติมีอะไรบ้าง" },
  ] },
  { title: "การสมัคร", icon: "calendar", items: [
    { q: "รอบรับสมัครที่เปิดอยู่ตอนนี้" },
    { q: "สมัครเรียนต้องใช้เอกสารอะไร" },
    { q: "ขั้นตอนสมัครเรียนออนไลน์" },
  ] },
  { title: "ค่าเทอม/ทุน", icon: "wallet", items: [
    { q: "ค่าเทอมแต่ละคณะเท่าไร" },
    { q: "ทุนการศึกษามีอะไรบ้าง" },
    { q: "ผ่อนชำระค่าเทอมได้ไหม" },
  ] },
];
const FOLLOW: { q: string; to?: string }[] = [
  { q: "หาคณะที่ใช่", to: "/quiz" }, { q: "รอบที่เปิดอยู่" }, { q: "ค่าเทอม" },
  { q: "ทุน" }, { q: "เอกสารสมัคร" }, { q: "สมัครเรียน", to: "/apply" },
];

/** One answer line as React text: "**bold**" becomes <b>, a leading "-" or "*" becomes a bullet. No HTML is parsed. */
function Line({ text }: { text: string }) {
  const bullet = /^\s*[-*•]\s+/.test(text);
  const body = text.replace(/^\s*[-*•]\s+/, "").trim();
  const parts = body.split(/\*\*(.+?)\*\*/g);
  return <p className={bullet ? "li" : undefined}>{parts.map((x, i) => (i % 2 ? <b key={i}>{x}</b> : x))}</p>;
}

/**
 * Touch devices: while the input has focus the on-screen keyboard covers the bottom of the page, so the chat
 * panel is pinned to the part of the screen that is still visible (visualViewport) until the input loses focus.
 */
function useKeyboardFrame(active: boolean) {
  useEffect(() => {
    const vv = window.visualViewport;
    if (!active || !vv) return undefined;
    const root = document.documentElement;
    const fit = () => {
      root.style.setProperty("--vv-top", `${vv.offsetTop}px`);
      root.style.setProperty("--vv-h", `${vv.height}px`);
    };
    fit();
    vv.addEventListener("resize", fit);
    vv.addEventListener("scroll", fit);
    root.classList.add("chat-typing");
    return () => {
      vv.removeEventListener("resize", fit);
      vv.removeEventListener("scroll", fit);
      root.classList.remove("chat-typing");
    };
  }, [active]);
}

const touch = () => window.matchMedia("(pointer: coarse), (hover: none)").matches;

const BotAvatar = () => <span className="chat-avatar" aria-hidden="true"><Icon name="bot" size={18} /></span>;

export default function Chat() {
  const [params, setParams] = useSearchParams();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [llm, setLlm] = useState<boolean | null>(null);
  const [tab, setTab] = useState(0);
  const [typing, setTyping] = useState(false);
  const log = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const asked = useRef(false);
  useKeyboardFrame(typing);

  useEffect(() => {
    const el = log.current;
    if (el && (msgs.length || busy)) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
    else if (el) el.scrollTo({ top: 0 });
  }, [msgs, busy, typing]);

  // the input grows with the text, up to about four lines
  useEffect(() => {
    const el = input.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 120)}px`;
  }, [text]);

  async function ask(question: string) {
    const q = question.trim();
    if (!q || busy) return;
    const history = msgs.filter((m) => !m.error).slice(-8).map(({ role, content }) => ({ role, content }));
    setMsgs((m) => [...m, { role: "user", content: q }]);
    setText("");
    setBusy(true);
    try {
      const r = await api<{ answer: string; sources: Source[]; mode: string }>("/api/chat", { body: { message: q, history } });
      setLlm(r.mode !== "search"); // "search" = the model is off or failed
      setMsgs((m) => [...m, { role: "assistant", content: r.answer, sources: r.sources }]);
    } catch (e) {
      setMsgs((m) => [...m, { role: "assistant", content: (e as ApiError).message, error: true }]);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    const q = params.get("q");
    if (q && !asked.current) {
      asked.current = true;
      setParams({}, { replace: true });
      void ask(q);
    }
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    void ask(text);
    if (touch()) input.current?.blur(); // close the keyboard so the answer gets the whole screen
  }
  function onKey(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing && !touch()) { e.preventDefault(); void ask(text); }
  }

  const empty = msgs.length === 0 && !busy;
  const topic = TOPICS[tab];
  return (
    <section className={`chat-shell${typing ? " typing" : ""}`}>
      <header className="chat-head">
        <BotAvatar />
        <div className="chat-title">
          <h1>ถาม AI เรื่องเรียนต่อ</h1>
          <p>หลักสูตร ค่าเทอม ทุน และการสมัคร</p>
        </div>
        {!empty && (
          <button type="button" className="btn ghost small" onClick={() => setMsgs([])} disabled={busy}>
            <Icon name="refresh" size={15} /> แชตใหม่
          </button>
        )}
      </header>

      <div className="chat-log" ref={log} aria-live="polite">
        {empty ? (
          <div className="chat-welcome">
            <div className="msg-row bot">
              <BotAvatar />
              <div className="msg bot">
                <p>สวัสดีครับ ผมเป็นผู้ช่วย AI เรื่องเรียนต่อที่มหาวิทยาลัยศรีปทุม</p>
                <p>ถามเรื่องสาขา ค่าเทอม ทุน หรือการสมัครได้เลย หรือเลือกคำถามด้านล่าง</p>
              </div>
            </div>
            <div className="chat-quick">
              <div className="chat-tabs" role="tablist" aria-label="หัวข้อ">
                {TOPICS.map((t, i) => (
                  <button key={t.title} type="button" role="tab" aria-selected={i === tab} className="chat-tab"
                          onClick={() => setTab(i)}>
                    <Icon name={t.icon} size={15} /> {t.title}
                  </button>
                ))}
              </div>
              <div className="chat-suggest" role="tabpanel" aria-label={topic.title}>
                {topic.items.map((it) => it.to ? (
                  <Link key={it.q} to={it.to} className="suggest go">{it.q}<Icon name="arrow" size={15} /></Link>
                ) : (
                  <button key={it.q} type="button" className="suggest" onClick={() => void ask(it.q)}>{it.q}</button>
                ))}
              </div>
            </div>
          </div>
        ) : msgs.map((m, i) => (
          <div key={i} className={`msg-row ${m.role === "user" ? "me" : "bot"}`}>
            {m.role === "assistant" && <BotAvatar />}
            <div className={`msg ${m.role === "user" ? "user" : "bot"}${m.error ? " error" : ""}`}>
              {m.content.split("\n").filter((l) => l.trim()).map((l, j) => <Line key={j} text={l} />)}
              {!!m.sources?.length && (
                <details className="msg-src">
                  <summary>แหล่งที่มา {m.sources.length} รายการ</summary>
                  <ol>
                    {m.sources.map((s) => {
                      const href = safeHref(s.url);
                      return <li key={s.n}>{href?.startsWith("/") ? <Link to={href}>{s.title}</Link>
                        : href ? <a href={href} rel="noopener">{s.title}</a> : s.title}</li>;
                    })}
                  </ol>
                </details>
              )}
            </div>
          </div>
        ))}
        {busy && (
          <div className="msg-row bot">
            <BotAvatar />
            <div className="msg bot pending"><span className="dots" aria-hidden="true"><i /><i /><i /></span>กำลังหาคำตอบ</div>
          </div>
        )}
      </div>

      <div className="chat-dock">
        {!empty && !typing && (
          <div className="chat-follow" aria-label="คำถามแนะนำ">
            {FOLLOW.map((f) => f.to
              ? <Link key={f.q} to={f.to} className="chip">{f.q}</Link>
              : <button key={f.q} type="button" className="chip" disabled={busy} onClick={() => void ask(f.q)}>{f.q}</button>)}
          </div>
        )}
        <form className="chat-form" onSubmit={submit}>
          <label htmlFor="ci" className="sr-only">คำถาม</label>
          <textarea id="ci" ref={input} rows={1} maxLength={500} value={text} onChange={(e) => setText(e.target.value)}
                    onKeyDown={onKey} placeholder="พิมพ์คำถาม..." enterKeyHint="send"
                    onFocus={() => setTyping(touch())} onBlur={() => setTyping(false)} />
          <button className="send" disabled={busy || !text.trim()} aria-label="ส่งคำถาม"
                  onMouseDown={(e) => e.preventDefault()}><Icon name="send" size={18} /></button>
        </form>
        {llm === false && <p className="chat-note">ตอนนี้ระบบตอบอัตโนมัติไม่พร้อม จึงแสดงข้อมูลที่ค้นเจอแทน</p>}
        <p className="chat-note">คำถามอาจถูกส่งให้บริการ AI ภายนอกเพื่อเรียบเรียงคำตอบ อย่าพิมพ์ข้อมูลส่วนตัว</p>
      </div>
    </section>
  );
}
