import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api";
import Icon, { type IconName } from "../components/Icon";
import { safeHref } from "../format";

interface Source { n: number; title: string; url: string }
interface Msg { role: "user" | "assistant"; content: string; sources?: Source[]; error?: boolean }

// topic cards on the empty chat: tap a question to ask it; a "to" entry opens a page instead
interface Topic { title: string; icon: IconName; tint: string; items: { q: string; to?: string }[] }
const TOPICS: Topic[] = [
  { title: "เลือกสาขา", icon: "star", tint: "purple", items: [
    { q: "ทำแบบทดสอบหาคณะที่ใช่ (2 นาที)", to: "/quiz" },
    { q: "ชอบเขียนโปรแกรม ควรเรียนสาขาไหน" },
    { q: "ชอบวาดรูปและออกแบบ เรียนอะไรดี" },
  ] },
  { title: "หลักสูตร", icon: "book", tint: "blue", items: [
    { q: "มีคณะและสาขาอะไรบ้าง" },
    { q: "วิทยาการคอมพิวเตอร์เรียนอะไร จบไปทำงานอะไร" },
    { q: "หลักสูตรนานาชาติมีอะไรบ้าง" },
  ] },
  { title: "การสมัคร", icon: "calendar", tint: "pink", items: [
    { q: "รอบรับสมัครที่เปิดอยู่ตอนนี้" },
    { q: "สมัครเรียนต้องใช้เอกสารอะไร" },
    { q: "ขั้นตอนสมัครเรียนออนไลน์" },
  ] },
  { title: "ค่าเทอมและทุน", icon: "wallet", tint: "amber", items: [
    { q: "ค่าเทอมแต่ละคณะเท่าไร" },
    { q: "ทุนการศึกษามีอะไรบ้าง" },
    { q: "ผ่อนชำระค่าเทอมได้ไหม" },
  ] },
];
// short follow-ups under the conversation
const FOLLOW: { q: string; to?: string }[] = [
  { q: "หาคณะที่ใช่", to: "/quiz" }, { q: "รอบรับสมัครที่เปิดอยู่" }, { q: "ค่าเทอมเท่าไร" },
  { q: "มีทุนอะไรบ้าง" }, { q: "ใช้เอกสารอะไรบ้าง" }, { q: "สมัครเรียนเลย", to: "/apply" },
];

/** One answer line as React text: "**bold**" becomes <b>, a leading "-" or "*" becomes a bullet. No HTML is parsed. */
function Line({ text }: { text: string }) {
  const bullet = /^\s*[-*•]\s+/.test(text);
  const body = text.replace(/^\s*[-*•]\s+/, "").trim();
  const parts = body.split(/\*\*(.+?)\*\*/g);
  return <p className={bullet ? "li" : undefined}>{parts.map((x, i) => (i % 2 ? <b key={i}>{x}</b> : x))}</p>;
}

export default function Chat() {
  const [params, setParams] = useSearchParams();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [llm, setLlm] = useState<boolean | null>(null);
  const log = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const asked = useRef(false);

  // keep the newest message in view inside the chat box (not the whole page)
  useEffect(() => {
    const el = log.current;
    if (el && (msgs.length || busy)) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
    else if (el) el.scrollTo({ top: 0 });
  }, [msgs, busy]);

  async function ask(question: string) {
    const q = question.trim();
    if (!q || busy) return;
    const history = msgs.filter((m) => !m.error).slice(-8).map(({ role, content }) => ({ role, content }));
    setMsgs((m) => [...m, { role: "user", content: q }]);
    setText("");
    setBusy(true);
    try {
      const r = await api<{ answer: string; sources: Source[]; mode: string }>("/api/chat", { body: { message: q, history } });
      setLlm(r.mode === "llm");
      setMsgs((m) => [...m, { role: "assistant", content: r.answer, sources: r.sources }]);
    } catch (e) {
      setMsgs((m) => [...m, { role: "assistant", content: (e as ApiError).message, error: true }]);
    } finally {
      setBusy(false);
      input.current?.focus({ preventScroll: true });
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

  function submit(e: FormEvent) { e.preventDefault(); void ask(text); }
  function onKey(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void ask(text); }
  }

  const empty = msgs.length === 0 && !busy;
  return (
    <section className="chat-shell">
      <header className="chat-head">
        <span className="chat-avatar" aria-hidden="true"><Icon name="chat" size={20} /></span>
        <div>
          <h1>ถาม AI เรื่องเรียนต่อ</h1>
          <p className="muted small">หลักสูตร ค่าเทอม ทุน และการสมัคร ตอบพร้อมลิงก์แหล่งที่มา ไม่ต้องพิมพ์ข้อมูลส่วนตัว</p>
        </div>
        {!empty && (
          <button type="button" className="btn ghost small" onClick={() => setMsgs([])} disabled={busy}>
            <Icon name="refresh" size={16} /> เริ่มใหม่
          </button>
        )}
      </header>

      <div className="chat-log" ref={log} aria-live="polite">
        {empty ? (
          <div className="chat-welcome">
            <p className="chat-hello">สวัสดีครับ อยากรู้เรื่องไหน แตะคำถามได้เลย หรือพิมพ์ถามเองด้านล่าง</p>
            <div className="topic-grid">
              {TOPICS.map((t) => (
                <div key={t.title} className={`topic tint-${t.tint}`}>
                  <h2><span className="topic-ico"><Icon name={t.icon} size={18} /></span>{t.title}</h2>
                  {t.items.map((it) => it.to ? (
                    <Link key={it.q} to={it.to} className="topic-q go">{it.q}<Icon name="arrow" size={16} /></Link>
                  ) : (
                    <button key={it.q} type="button" className="topic-q" onClick={() => void ask(it.q)}>{it.q}</button>
                  ))}
                </div>
              ))}
            </div>
          </div>
        ) : msgs.map((m, i) => (
          <div key={i} className={`msg-row ${m.role === "user" ? "me" : "bot"}`}>
            {m.role !== "user" && <span className="chat-avatar sm" aria-hidden="true"><Icon name="chat" size={14} /></span>}
            <div className={`msg ${m.role === "user" ? "user" : "bot"}${m.error ? " error" : ""}`}>
              {m.content.split("\n").filter((l) => l.trim()).map((l, j) => <Line key={j} text={l} />)}
              {!!m.sources?.length && (
                <div className="msg-src">
                  <span className="muted small">แหล่งที่มา</span>
                  <ol>
                    {m.sources.map((s) => {
                      const href = safeHref(s.url);
                      return <li key={s.n}>{href?.startsWith("/") ? <Link to={href}>{s.title}</Link>
                        : href ? <a href={href} rel="noopener">{s.title}</a> : s.title}</li>;
                    })}
                  </ol>
                </div>
              )}
            </div>
          </div>
        ))}
        {busy && (
          <div className="msg-row bot">
            <span className="chat-avatar sm" aria-hidden="true"><Icon name="chat" size={14} /></span>
            <div className="msg bot pending"><span className="dots" aria-hidden="true"><i /><i /><i /></span>กำลังหาคำตอบ</div>
          </div>
        )}
      </div>

      <div className="chat-dock">
        {!empty && (
          <div className="chat-follow" aria-label="คำถามแนะนำ">
            {FOLLOW.map((f) => f.to
              ? <Link key={f.q} to={f.to} className="chip">{f.q}</Link>
              : <button key={f.q} type="button" className="chip" disabled={busy} onClick={() => void ask(f.q)}>{f.q}</button>)}
          </div>
        )}
        <form className="chat-form" onSubmit={submit}>
          <label htmlFor="ci" className="sr-only">คำถาม</label>
          <textarea id="ci" ref={input} rows={1} maxLength={500} value={text} onChange={(e) => setText(e.target.value)}
                    onKeyDown={onKey} placeholder="พิมพ์คำถามที่นี่..." />
          <button className="send" disabled={busy || !text.trim()} aria-label="ส่งคำถาม"><Icon name="send" size={20} /></button>
        </form>
        {llm === false && <p className="muted small chat-note">ตอนนี้ระบบตอบอัตโนมัติไม่พร้อม จึงแสดงข้อมูลที่ค้นเจอแทน</p>}
      </div>
    </section>
  );
}
