import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api";
import { safeHref } from "../format";

interface Source { n: number; title: string; url: string }
interface Msg { role: "user" | "assistant"; content: string; sources?: Source[]; error?: boolean }

const SUGGEST = ["มีทุนอะไรบ้าง", "ค่าเทอมวิทยาการข้อมูลเท่าไร", "สมัครเรียนต้องทำอย่างไร"];
// first message: guided choices, like the find_my_major prompt the MCP server gives AI apps
const TOPICS = ["รอบรับสมัครที่เปิดอยู่ตอนนี้", "ค่าเทอมแต่ละคณะ", "ทุนการศึกษามีอะไรบ้าง", "สมัครเรียนต้องใช้เอกสารอะไร"];

export default function Chat() {
  const [params, setParams] = useSearchParams();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [llm, setLlm] = useState<boolean | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const asked = useRef(false);

  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [msgs, busy]);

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

  return (
    <>
      <h1>ถามแชทบอท</h1>
      <p className="muted">
        ตอบจากข้อมูลหลักสูตร การรับสมัคร ทุน และค่าเล่าเรียนในระบบนี้ พร้อมลิงก์แหล่งที่มา อย่าพิมพ์ข้อมูลส่วนตัว
        {llm === false && " (ตอนนี้ระบบตอบอัตโนมัติไม่พร้อม จึงแสดงข้อมูลที่ค้นเจอแทน)"}
      </p>
      <div className="chat-log" aria-live="polite">
        <div className="msg bot">
          <p>สวัสดีครับ อยากรู้เรื่องไหน เลือกหัวข้อหรือพิมพ์ถามได้เลย</p>
          <ol className="choice-list">
            <li><Link to="/quiz" className="choice">ยังไม่รู้จะเรียนอะไร ช่วยเลือกสาขาที่เหมาะกับฉัน</Link></li>
            {TOPICS.map((t) => (
              <li key={t}><button type="button" className="choice" disabled={busy} onClick={() => void ask(t)}>{t}</button></li>
            ))}
          </ol>
        </div>
        {msgs.map((m, i) => (
          <div key={i} className={`msg ${m.role === "user" ? "user" : "bot"}${m.error ? " error" : ""}`}>
            {m.content.split("\n").filter((l) => l.trim()).map((l, j) => <p key={j}>{l}</p>)}
            {!!m.sources?.length && (
              <ol className="msg-src">
                {m.sources.map((s) => {
                  const href = safeHref(s.url);
                  return <li key={s.n}>{href?.startsWith("/") ? <Link to={href}>{s.title}</Link>
                    : href ? <a href={href} rel="noopener">{s.title}</a> : s.title}</li>;
                })}
              </ol>
            )}
          </div>
        ))}
        {busy && <div className="msg bot pending"><span className="spinner" aria-hidden="true" />กำลังหาคำตอบ...</div>}
        <div ref={end} />
      </div>
      <div className="chips">
        {SUGGEST.map((s) => <button key={s} type="button" className="chip" onClick={() => void ask(s)}>{s}</button>)}
      </div>
      <form className="chat-form" onSubmit={submit}>
        <label htmlFor="ci" className="sr-only">คำถาม</label>
        <textarea id="ci" rows={2} maxLength={500} value={text} onChange={(e) => setText(e.target.value)}
                  onKeyDown={onKey} placeholder="พิมพ์คำถาม แล้วกด Enter" />
        <button className="btn" disabled={busy || !text.trim()}>ส่ง</button>
      </form>
    </>
  );
}
