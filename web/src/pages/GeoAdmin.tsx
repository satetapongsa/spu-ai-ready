import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, ApiError } from "../api";
import { ErrorBox, Loading } from "../components/Status";

interface GeoData {
  traffic: {
    days: number; since: string; measured: boolean; note: string;
    by_kind: Record<string, number>;
    by_agent: { kind: string; agent: string; count: number }[];
    top_pages_ai: { path: string; count: number }[];
    by_day: { day: string; kind: string; count: number }[];
  };
  data: { academic_year: string; data_status: string; synced_at: string | null; fresh: boolean };
  files: { name: string; built_at: string; bytes: number }[];
  coverage: { open_programs: number; public_pages: number; sitemap_urls: number; faq: boolean; edge_counter: boolean };
  site: string;
}

const KIND_TH: Record<string, string> = {
  ai_search: "AI ค้นหาเพื่อตอบ", ai_user: "AI เปิดหน้าตามที่ผู้ใช้ถาม", ai_training: "AI เก็บข้อมูลฝึกโมเดล",
  search: "Search engine", ai_referral: "คนกดลิงก์มาจากแอป AI", search_referral: "คนกดลิงก์มาจาก Google/Bing",
};
const STATUS_TH: Record<string, string> = {
  sample: "ข้อมูลตัวอย่าง", pending_verification: "คัดลอกจากเว็บทางการ (ยังไม่มีคนตรวจ)", expired: "หมดอายุ",
};

function Bars({ items }: { items: { label: string; sub?: string; n: number }[] }) {
  const max = Math.max(1, ...items.map((i) => i.n));
  return (
    <ul className="bars">
      {items.map((i) => (
        <li key={i.label + (i.sub ?? "")}>
          <span className="bars-label">{i.label}{i.sub && <code>{i.sub}</code>}</span>
          <span className="bars-track"><span className="bars-fill" style={{ width: `${(100 * i.n) / max}%` }} /></span>
          <span className="bars-n">{i.n.toLocaleString("th-TH")}</span>
        </li>
      ))}
    </ul>
  );
}

/** AEO / GEO: measured AI crawler and AI referral counts, data freshness and the AI files. Nothing estimated. */
function Traffic() {
  const [days, setDays] = useState(30);
  const [data, setData] = useState<GeoData | null>(null);
  const [err, setErr] = useState<ApiError | null>(null);
  useEffect(() => {
    setData(null);
    api<GeoData>(`/api/v1/admin/geo?days=${days}`).then((r) => { setData(r); setErr(null); }).catch(setErr);
  }, [days]);
  if (err) return <ErrorBox error={err} />;
  if (!data) return <Loading />;
  const t = data.traffic;
  const ai = (t.by_kind.ai_search ?? 0) + (t.by_kind.ai_user ?? 0);
  const checks: [string, boolean, string][] = [
    ["ข้อมูลสดใหม่ (sync ภายใน 72 ชม.)", data.data.fresh,
      data.data.synced_at ? `sync ล่าสุด ${new Date(data.data.synced_at).toLocaleString("th-TH")}` : "ยังไม่เคย sync"],
    ["ข้อมูลมาจากเว็บทางการ", data.data.data_status !== "sample", STATUS_TH[data.data.data_status] ?? data.data.data_status],
    ["หน้าคำถามที่พบบ่อย /pages/faq", data.coverage.faq, data.coverage.faq ? "มีแล้ว" : "รอ sync ครั้งถัดไป"],
    ["sitemap.xml มี URL", data.coverage.sitemap_urls > 0, `${data.coverage.sitemap_urls} URL`],
    ["ไฟล์สำหรับ AI ครบ", ["llms.txt", "llms-full.txt", "ai-index.json", "robots.txt", "sitemap.xml"]
      .every((n) => data.files.some((f) => f.name === n)), data.files.map((f) => f.name).join(", ")],
    ["ตัวนับผู้เข้าชมจาก AI", data.coverage.edge_counter,
      data.coverage.edge_counter ? "ตั้งค่า EDGE_KEY แล้ว" : "ยังไม่ได้ตั้ง EDGE_KEY ที่หลังบ้าน จึงยังนับไม่ได้"],
  ];
  return (
    <>
      <p className="muted small">{t.note}</p>
      <div className="chips">
        {[7, 30, 90].map((d) => (
          <button key={d} type="button" className={`chip${days === d ? " on" : ""}`} onClick={() => setDays(d)}>{d} วัน</button>
        ))}
      </div>
      <div className="stats">
        <div className="card"><b className="big">{ai.toLocaleString("th-TH")}</b><p className="muted small">ครั้งที่ AI อ่านหน้าเว็บเพื่อตอบผู้ใช้</p></div>
        <div className="card"><b className="big">{(t.by_kind.ai_referral ?? 0).toLocaleString("th-TH")}</b><p className="muted small">คนที่กดลิงก์มาจากแอป AI</p></div>
        <div className="card"><b className="big">{data.coverage.open_programs}</b><p className="muted small">หลักสูตรที่ AI อ่านได้</p></div>
        <div className="card"><b className="big">{data.coverage.public_pages}</b><p className="muted small">หน้าข้อมูล (ค่าเทอม ทุน FAQ ...)</p></div>
      </div>

      <h3>ความพร้อม</h3>
      <ul className="checks">
        {checks.map(([label, ok, note]) => (
          <li key={label}><span className={`tag ${ok ? "open" : "closed"}`}>{ok ? "พร้อม" : "ยังไม่พร้อม"}</span> {label}
            <span className="muted small"> · {note}</span></li>
        ))}
      </ul>

      <h3>ใครอ่านเว็บ ({days} วันล่าสุด)</h3>
      {!t.measured ? <p className="muted">ยังไม่มีข้อมูล ตัวเลขจะขึ้นเมื่อมี AI crawler หรือมีคนกดลิงก์มาจากแอป AI</p> : (
        <>
          <Bars items={Object.entries(t.by_kind).filter(([, n]) => n > 0).map(([k, n]) => ({ label: KIND_TH[k] ?? k, n }))} />
          <h3>แยกตาม AI / เครื่องมือค้นหา</h3>
          <Bars items={t.by_agent.map((a) => ({ label: a.agent, sub: KIND_TH[a.kind] ?? a.kind, n: a.count }))} />
          <h3>หน้าที่ AI อ่านหรือส่งคนมามากที่สุด</h3>
          {t.top_pages_ai.length ? (
            <Bars items={t.top_pages_ai.map((p) => ({ label: p.path, n: p.count }))} />
          ) : <p className="muted">ยังไม่มี</p>}
        </>
      )}

      <h3>ไฟล์สำหรับ search engine และ AI</h3>
      <div className="table-wrap card mg-table">
        <table>
          <thead><tr><th>ไฟล์</th><th>สร้างล่าสุด</th><th>ขนาด</th></tr></thead>
          <tbody>{data.files.map((f) => (
            <tr key={f.name}>
              <td><a href={`${data.site}/${f.name}`} target="_blank" rel="noopener">{f.name}</a></td>
              <td className="small">{new Date(f.built_at).toLocaleString("th-TH")}</td>
              <td className="small">{(f.bytes / 1024).toFixed(1)} KB</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </>
  );
}

interface Question { id: string; lang: string; text: string; answers: number }
interface Scored {
  id: number; asked_on: string; provider: string; model: string; mode: string; question_id: string; preview: string;
  mentions_spu: boolean; cites_official: boolean; cites_ours: boolean; baht_checked: number; baht_correct: number;
  competitors: string[];
}
interface Summary {
  provider: string; mode: string; answers: number; mentions_spu: number; cites_official: number; cites_ours: number;
  baht_checked: number; baht_correct: number; competitors: number;
}
interface AnswerData {
  questions: Question[]; providers: string[]; summary: Summary[]; items: Scored[]; total: number; page: number; pages: number;
}

const MODE_TH: Record<string, string> = { no_mcp: "ไม่ได้ต่อ MCP", mcp: "ต่อ MCP" };
const rate = (n: number, d: number) => (d ? `${n}/${d} (${Math.round((100 * n) / d)}%)` : "ไม่มีข้อมูล");
const Mark = ({ ok, label }: { ok: boolean; label: string }) =>
  <span className={`tag ${ok ? "open" : "closed"}`}>{ok ? "✓" : "✗"} {label}</span>;

function Scores({ a }: { a: Scored }) {
  return (
    <span className="geo-marks">
      <Mark ok={a.mentions_spu} label="พูดถึง SPU" />
      <Mark ok={a.cites_official} label="อ้างลิงก์ทางการ" />
      <Mark ok={a.cites_ours} label="อ้างเว็บเรา" />
      {a.baht_checked > 0 && <Mark ok={a.baht_correct === a.baht_checked} label={`ตัวเลขถูก ${a.baht_correct}/${a.baht_checked}`} />}
      {a.competitors.length > 0 && <span className="tag">พูดถึง {a.competitors.join(", ")}</span>}
    </span>
  );
}

/** Ask an AI app one of the standard questions, paste what it said, and get it scored. */
function Answers() {
  const [data, setData] = useState<AnswerData | null>(null);
  const [page, setPage] = useState(1);
  const [form, setForm] = useState({ question_id: "q01", provider: "ChatGPT", mode: "no_mcp", model: "", answer: "" });
  const [saved, setSaved] = useState<Scored | null>(null);
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ApiError | null>(null);

  const load = useCallback(async () => {
    try { setData(await api<AnswerData>(`/api/v1/admin/geo/answers?page=${page}`)); } catch (e) { setErr(e as ApiError); }
  }, [page]);
  useEffect(() => { void load(); }, [load]);

  if (!data) return err ? <ErrorBox error={err} /> : <Loading />;
  const question = data.questions.find((q) => q.id === form.question_id) ?? data.questions[0];
  const asked = data.questions.filter((q) => q.answers > 0).length;

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(null); setSaved(null);
    try {
      setSaved(await api<Scored>("/api/v1/admin/geo/answers", { body: form }));
      setForm((f) => ({ ...f, answer: "" }));
      await load();
    } catch (x) { setErr(x as ApiError); }
    setBusy(false);
  }
  async function remove(a: Scored) {
    if (!window.confirm(`ลบคำตอบจาก ${a.provider} ข้อ ${a.question_id}?`)) return;
    setErr(null);
    try {
      await api(`/api/v1/admin/geo/answers/${a.id}/delete`, { body: { confirm: String(a.id) } });
      await load();
    } catch (x) { setErr(x as ApiError); }
  }
  const copy = () => void navigator.clipboard.writeText(question.text).then(() => setCopied(true), () => setCopied(false));

  return (
    <>
      <p className="muted small">ถามคำถามมาตรฐานในแอป AI แล้ววางคำตอบที่นี่ ระบบให้คะแนนทันที ถามแล้ว {asked} จาก {data.questions.length} ข้อ</p>
      <form className="card form geo-form" onSubmit={save}>
        <label>คำถาม
          <select value={form.question_id} onChange={(e) => { setForm({ ...form, question_id: e.target.value }); setCopied(false); }}>
            {data.questions.map((q) => <option key={q.id} value={q.id}>{q.id} {q.text}{q.answers ? ` (${q.answers})` : ""}</option>)}
          </select>
        </label>
        <div className="geo-ask">
          <button type="button" className="btn ghost small" onClick={copy}>{copied ? "คัดลอกแล้ว" : "คัดลอกคำถาม"}</button>
          <a className="btn ghost small" target="_blank" rel="noopener noreferrer" href={`https://chatgpt.com/?q=${encodeURIComponent(question.text)}`}>ถามใน ChatGPT</a>
          <a className="btn ghost small" target="_blank" rel="noopener noreferrer" href={`https://www.perplexity.ai/search?q=${encodeURIComponent(question.text)}`}>ถามใน Perplexity</a>
          <a className="btn ghost small" target="_blank" rel="noopener noreferrer" href="https://gemini.google.com/app">เปิด Gemini</a>
        </div>
        <div className="geo-row">
          <label>แอป AI
            <select value={form.provider} onChange={(e) => setForm({ ...form, provider: e.target.value })}>
              {data.providers.map((p) => <option key={p}>{p}</option>)}
            </select>
          </label>
          <label>โหมด
            <select value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value })}>
              {Object.entries(MODE_TH).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label>รุ่น (ถ้าทราบ)
            <input value={form.model} maxLength={40} onChange={(e) => setForm({ ...form, model: e.target.value })} />
          </label>
        </div>
        <label>คำตอบที่ได้ (คัดลอกลิงก์อ้างอิงมาด้วย)
          <textarea rows={8} required maxLength={20000} value={form.answer} onChange={(e) => setForm({ ...form, answer: e.target.value })} />
        </label>
        <button className="btn" disabled={busy || !form.answer.trim()}>บันทึกและให้คะแนน</button>
      </form>
      {err && <ErrorBox error={err} />}
      {saved && <p className="panel ok" role="status">บันทึกแล้ว <Scores a={saved} /></p>}

      <h3>สรุปตามแอป</h3>
      {!data.summary.length ? <p className="muted">ยังไม่มีคำตอบที่บันทึกไว้</p> : (
        <div className="table-wrap card mg-table">
          <table>
            <thead><tr><th>แอป</th><th>โหมด</th><th>คำตอบ</th><th>พูดถึง SPU</th><th>อ้างลิงก์ทางการ</th><th>อ้างเว็บเรา</th><th>ตัวเลขเงินถูก</th><th>พูดถึงมหาวิทยาลัยอื่น</th></tr></thead>
            <tbody>{data.summary.map((r) => (
              <tr key={r.provider + r.mode}>
                <td>{r.provider}</td><td>{MODE_TH[r.mode] ?? r.mode}</td><td>{r.answers}</td>
                <td>{rate(r.mentions_spu, r.answers)}</td><td>{rate(r.cites_official, r.answers)}</td>
                <td>{rate(r.cites_ours, r.answers)}</td><td>{rate(r.baht_correct, r.baht_checked)}</td>
                <td>{rate(r.competitors, r.answers)}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}

      {data.items.length > 0 && (
        <>
          <h3>คำตอบล่าสุด</h3>
          <ul className="geo-list">{data.items.map((a) => (
            <li key={a.id} className="card">
              <p><b>{a.question_id}</b> · {a.provider}{a.model && ` (${a.model})`} · {MODE_TH[a.mode] ?? a.mode} · <span className="muted small">{new Date(a.asked_on).toLocaleDateString("th-TH")}</span></p>
              <Scores a={a} />
              <p className="muted small geo-preview">{a.preview}</p>
              <button type="button" className="btn link danger-link" onClick={() => void remove(a)}>ลบ</button>
            </li>
          ))}</ul>
          {data.pages > 1 && (
            <div className="quiz-nav">
              <button type="button" className="btn ghost small" disabled={page <= 1} onClick={() => setPage(page - 1)}>ก่อนหน้า</button>
              <span className="muted">หน้า {data.page} / {data.pages}</span>
              <button type="button" className="btn ghost small" disabled={page >= data.pages} onClick={() => setPage(page + 1)}>ถัดไป</button>
            </div>
          )}
        </>
      )}
    </>
  );
}

interface Audit {
  pages: { path: string; title: string; chars: number; issues: string[] }[];
  gaps: { id: string; question: string; best_url: string | null; score: number; gap: boolean }[];
  site: string;
}

/** AEO: what each page still lacks, and which questions have no good page. */
function PageAudit() {
  const [data, setData] = useState<Audit | null>(null);
  const [err, setErr] = useState<ApiError | null>(null);
  const [all, setAll] = useState(false);
  useEffect(() => { api<Audit>("/api/v1/admin/geo/pages").then(setData).catch(setErr); }, []);
  if (err) return <ErrorBox error={err} />;
  if (!data) return <Loading />;
  const weak = data.pages.filter((p) => p.issues.length);
  const shown = all ? data.pages : weak;
  const gaps = data.gaps.filter((g) => g.gap);
  const href = (path: string) => (path.startsWith("http") ? path : `${data.site}${path}`);
  return (
    <>
      <div className="stats">
        <div className="card"><b className="big">{data.pages.length}</b><p className="muted small">หน้าใน sitemap</p></div>
        <div className="card"><b className="big">{data.pages.length - weak.length}</b><p className="muted small">หน้าที่ผ่านทุกข้อ</p></div>
        <div className="card"><b className="big">{weak.length}</b><p className="muted small">หน้าที่ต้องแก้</p></div>
        <div className="card"><b className="big">{gaps.length}/{data.gaps.length}</b><p className="muted small">คำถามที่ค้นหาได้คะแนนต่ำ</p></div>
      </div>
      <h3>หน้าเว็บ</h3>
      <div className="chips">
        <button type="button" className={`chip${all ? "" : " on"}`} onClick={() => setAll(false)}>ต้องแก้ {weak.length}</button>
        <button type="button" className={`chip${all ? " on" : ""}`} onClick={() => setAll(true)}>ทั้งหมด {data.pages.length}</button>
      </div>
      {!shown.length ? <p className="muted">ทุกหน้าผ่านการตรวจ</p> : (
        <div className="table-wrap card mg-table">
          <table>
            <thead><tr><th>หน้า</th><th>ตัวอักษร</th><th>ผลตรวจ</th></tr></thead>
            <tbody>{shown.map((p) => (
              <tr key={p.path}>
                <td><a href={href(p.path)} target="_blank" rel="noopener">{p.path}</a></td>
                <td className="small">{p.chars.toLocaleString("th-TH")}</td>
                <td className="small">{p.issues.length ? p.issues.join(" · ") : <span className="tag open">ผ่าน</span>}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      <h3>คำถามมาตรฐานกับหน้าที่ตอบได้ดีที่สุด</h3>
      <p className="muted small">คะแนนต่ำไม่ได้แปลว่าไม่มีหน้านั้นเสมอไป เปิดดูว่าหน้าตอบคำถามตรง ๆ หรือไม่</p>
      <div className="table-wrap card mg-table">
        <table>
          <thead><tr><th>คำถาม</th><th>หน้าที่ตรงที่สุด</th><th>คะแนนค้นหา</th></tr></thead>
          <tbody>{data.gaps.map((g) => (
            <tr key={g.id}>
              <td>{g.question}</td>
              <td className="small">{g.best_url ? <a href={href(g.best_url)} target="_blank" rel="noopener">{g.best_url}</a> : "ไม่พบ"}</td>
              <td><span className={`tag ${g.gap ? "closed" : "open"}`}>{g.score.toFixed(2)}</span></td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </>
  );
}

const VIEWS = [["traffic", "AI เข้าเว็บ"], ["answers", "AI ตอบว่าอะไร"], ["pages", "ตรวจหน้าเว็บ"]] as const;

/** AEO / GEO: measure who reads the site, what AI apps answer, and what each page still lacks. */
export default function GeoAdmin() {
  const [view, setView] = useState<(typeof VIEWS)[number][0]>("traffic");
  return (
    <section className="geo">
      <h2>AEO / GEO</h2>
      <div className="seg" role="tablist" aria-label="ส่วนของ AEO และ GEO">
        {VIEWS.map(([id, label]) => (
          <button key={id} type="button" role="tab" aria-selected={view === id} onClick={() => setView(id)}>{label}</button>
        ))}
      </div>
      {view === "traffic" && <Traffic />}
      {view === "answers" && <Answers />}
      {view === "pages" && <PageAudit />}
    </section>
  );
}
