import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, type Application, type DocSlot, type Faculty, type Round, type User } from "../api";
import { thDate } from "../format";
import { useSession } from "../session";
import { useApi } from "../useApi";
import Documents from "./Documents";
import { ErrorBox, Loading } from "./Status";

interface Draft { application_id: number; confirm_token: string; documents: DocSlot[] }
const STEPS = ["ข้อมูลผู้สมัคร", "แนบเอกสาร", "ส่งใบสมัคร"];

function Steps({ now }: { now: number }) {
  return (
    <ol className="steps" aria-label="ขั้นตอนการสมัคร">
      {STEPS.map((s, i) => (
        <li key={s} className={i < now ? "done" : i === now ? "now" : ""} aria-current={i === now ? "step" : undefined}>
          <b>{i + 1}</b><span>{s}</span>
        </li>
      ))}
    </ol>
  );
}

function SignIn({ onDone }: { onDone: () => void }) {
  const session = useSession();
  const [f, setF] = useState({ email: "", password: "" });
  const [err, setErr] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(null);
    try {
      const r = await api<{ user: User; csrf: string }>("/api/v1/auth/login", { body: f });
      session.set({ user: r.user, csrf: r.csrf });
      await session.refresh();
      onDone();
    } catch (x) { setErr(x as ApiError); } finally { setBusy(false); }
  }
  return (
    <form className="form two" onSubmit={submit}>
      {err && <div className="span2"><ErrorBox error={err} /></div>}
      <label>อีเมล<input type="email" autoComplete="username" value={f.email} required
                         onChange={(e) => setF({ ...f, email: e.target.value })} /></label>
      <label>รหัสผ่าน<input type="password" autoComplete="current-password" value={f.password} required
                            onChange={(e) => setF({ ...f, password: e.target.value })} /></label>
      <div className="span2"><button className="btn" disabled={busy}>{busy ? "กำลังเข้าสู่ระบบ..." : "เข้าสู่ระบบแล้วสมัครต่อ"}</button></div>
    </form>
  );
}

/** Apply in one place: account + PDPA + program in one form, then proof documents, then send. */
export default function ApplyFlow({ programId, roundId }: { programId?: number; roundId?: number }) {
  const session = useSession();
  const { data, error } = useApi<{ faculties: Faculty[]; rounds: Round[] }>("/api/v1/home");
  const [form, setForm] = useState({ program_id: programId ? String(programId) : "", round_id: "", phone: "", school: "", gpa: "" });
  const [acct, setAcct] = useState({ full_name: "", email: "", password: "" });
  const [consent, setConsent] = useState(false);
  const [haveAccount, setHaveAccount] = useState(false);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [sent, setSent] = useState<Application | null>(null);
  const [agree, setAgree] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ApiError | null>(null);

  const open = data?.rounds.filter((r) => r.state === "open") ?? [];
  useEffect(() => { if (programId) setForm((f) => ({ ...f, program_id: String(programId) })); }, [programId]);
  useEffect(() => {
    if (form.round_id || !open.length) return;
    // a link from a chat (?round=) picks its round when that round is open; one open round is picked anyway
    const wanted = roundId && open.find((r) => r.id === roundId);
    if (wanted) setForm((f) => ({ ...f, round_id: String(wanted.id) }));
    else if (open.length === 1) setForm((f) => ({ ...f, round_id: String(open[0].id) }));
  }, [open, form.round_id, roundId]);

  if (!session.ready || !data) return error ? <ErrorBox error={error} /> : <Loading />;

  async function run(fn: () => Promise<void>) {
    setErr(null); setBusy(true);
    try { await fn(); } catch (e) { setErr(e as ApiError); } finally { setBusy(false); }
  }

  const save = (e: FormEvent) => { e.preventDefault(); void run(async () => {
    const r = await api<Draft & { user: User; csrf: string }>("/api/v1/apply", { body: {
      ...form, program_id: Number(form.program_id), round_id: Number(form.round_id), consent,
      account: session.user ? null : acct } });
    session.set({ user: r.user, csrf: r.csrf, consent: true });
    setDraft(r);
  }); };

  const send = () => draft && run(async () => {
    const r = await api<{ application: Application }>(`/api/v1/applications/confirm/${draft.confirm_token}`, { body: { agree } });
    setSent(r.application);
  });

  const programName = data.faculties.flatMap((f) => f.programs).find((p) => String(p.id) === form.program_id)?.name_th;

  if (sent) {
    return (
      <div className="apply-done" role="status">
        <Steps now={3} />
        <h3>ส่งใบสมัครแล้ว</h3>
        <p>{sent.program} · {sent.round} · สถานะ <span className={`status status-${sent.status}`}>{sent.status_th}</span></p>
        <p className="muted">ติดตามสถานะและแก้เอกสารได้ที่หน้าใบสมัครของฉัน</p>
        <Link to="/me" className="btn">ดูใบสมัครของฉัน</Link>
      </div>
    );
  }

  if (draft) {
    const done = draft.documents.filter((d) => d.uploaded).length;
    return (
      <>
        <Steps now={agree ? 2 : 1} />
        <p className="panel ok small" role="status">บันทึกใบสมัคร{programName ? ` ${programName}` : ""} แล้ว ต่อไปแนบเอกสาร ({done}/4)</p>
        <Documents appId={draft.application_id} status="draft" docs={draft.documents}
                   onChange={(docs) => setDraft({ ...draft, documents: docs })} run={run} />
        {err && <ErrorBox error={err} />}
        <label className="check">
          <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
          ข้อมูลถูกต้องและเป็นความจริง ยืนยันส่งใบสมัคร
        </label>
        <div className="quiz-nav">
          <button type="button" className="btn" disabled={busy || !agree} onClick={() => void send()}>ส่งใบสมัคร</button>
          <Link to="/me" className="btn ghost">เก็บไว้ก่อน ส่งทีหลัง</Link>
        </div>
        {done < 4 && <p className="small muted">ยังแนบเอกสารไม่ครบก็ส่งได้ แล้วค่อยแนบเพิ่มที่หน้าใบสมัครของฉัน</p>}
      </>
    );
  }

  if (!open.length) return <p className="muted">ตอนนี้ยังไม่มีรอบที่เปิดรับสมัคร ดู<Link to="/admissions">กำหนดการรับสมัคร</Link></p>;

  return (
    <>
      <Steps now={0} />
      {!session.user && (
        <div className="seg" role="tablist" aria-label="บัญชีผู้สมัคร">
          <button type="button" role="tab" aria-selected={!haveAccount} onClick={() => setHaveAccount(false)}>สมัครครั้งแรก</button>
          <button type="button" role="tab" aria-selected={haveAccount} onClick={() => setHaveAccount(true)}>มีบัญชีแล้ว</button>
        </div>
      )}
      {!session.user && haveAccount ? <SignIn onDone={() => setHaveAccount(false)} /> : (
        <form className="form two" onSubmit={save}>
          {session.user && <p className="span2 muted small">สมัครในชื่อ <b>{session.user.full_name}</b> ({session.user.email})</p>}
          <label className="span2">หลักสูตรที่สมัคร
            <select value={form.program_id} onChange={(e) => setForm({ ...form, program_id: e.target.value })} required>
              <option value="">เลือกหลักสูตร</option>
              {data.faculties.map((f) => (
                <optgroup key={f.slug} label={f.name_th}>
                  {f.programs.filter((p) => p.is_open).map((p) => <option key={p.id} value={p.id}>{p.name_th}</option>)}
                </optgroup>
              ))}
            </select>
          </label>
          <label className="span2">รอบรับสมัคร
            <select value={form.round_id} onChange={(e) => setForm({ ...form, round_id: e.target.value })} required>
              <option value="">เลือกรอบ</option>
              {open.map((r) => <option key={r.id} value={r.id}>{r.name} (ถึง {thDate(r.close_at)})</option>)}
            </select>
          </label>
          {!session.user && (
            <>
              <label className="span2">ชื่อ-นามสกุล<input autoComplete="name" value={acct.full_name} maxLength={200} required
                                       onChange={(e) => setAcct({ ...acct, full_name: e.target.value })} /></label>
              <label>อีเมล<input type="email" autoComplete="email" value={acct.email} maxLength={254} required
                                 onChange={(e) => setAcct({ ...acct, email: e.target.value })} /></label>
              <label>ตั้งรหัสผ่าน (10 ตัวขึ้นไป)<input type="password" autoComplete="new-password" minLength={10} required
                                 value={acct.password} onChange={(e) => setAcct({ ...acct, password: e.target.value })} /></label>
            </>
          )}
          <label>เบอร์โทร<input value={form.phone} maxLength={20} inputMode="tel" autoComplete="tel" placeholder="ไม่บังคับ"
                                onChange={(e) => setForm({ ...form, phone: e.target.value })} /></label>
          <label>โรงเรียน<input value={form.school} maxLength={200} placeholder="ไม่บังคับ"
                                onChange={(e) => setForm({ ...form, school: e.target.value })} /></label>
          <label className="check span2">
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} required />
            ยินยอมให้มหาวิทยาลัยใช้ชื่อ อีเมล และข้อมูลในใบสมัคร เพื่อพิจารณารับเข้าศึกษาเท่านั้น (PDPA ถอนได้ทุกเมื่อ)
          </label>
          {err && <div className="span2"><ErrorBox error={err} /></div>}
          <div className="span2">
            <button className="btn" disabled={busy}>{busy ? "กำลังบันทึก..." : session.user ? "บันทึกแล้วไปแนบเอกสาร" : "สร้างบัญชีและบันทึกใบสมัคร"}</button>
          </div>
        </form>
      )}
    </>
  );
}
