import { useEffect, useState, type FormEvent } from "react";
import PendingApply from "./PendingApply";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError, type Application, type DocSlot, type Faculty, type FormSchema, type FormValues, type Round,
         type User } from "../api";
import { useSession } from "../session";
import { useApi } from "../useApi";
import AppForm, { formPayload, formProblems } from "./AppForm";
import Documents, { missingDocs } from "./Documents";
import { ErrorBox, Loading } from "./Status";

interface Draft { application_id: number; confirm_token: string; documents: DocSlot[] }
const STEPS = ["กรอกประวัติ", "แนบเอกสาร", "ส่งใบสมัคร"];

function Steps({ now }: { now: number }) {
  return (
    <ol className="af-steps" aria-label="ขั้นตอนการสมัคร">
      {STEPS.map((s, i) => (
        <li key={s} className={i < now ? "done" : i === now ? "now" : ""} aria-current={i === now ? "step" : undefined}>
          {i + 1}.{s}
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

/** Apply in one place: the university's 7-section form (+ account and PDPA), then proof documents, then send. */
export default function ApplyFlow({ programId, roundId }: { programId?: number; roundId?: number }) {
  const session = useSession();
  const navigate = useNavigate();
  const { data, error } = useApi<{ faculties: Faculty[]; rounds: Round[] }>("/api/v1/home");
  const { data: schema, error: schemaError } = useApi<FormSchema>("/api/v1/apply/form");
  const [pick, setPick] = useState({ program: programId ? String(programId) : "", round: "" });
  const [values, setValues] = useState<FormValues>({});
  const [loadedFor, setLoadedFor] = useState<number | null | undefined>(undefined);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [acct, setAcct] = useState({ email: "", password: "" });
  const [consent, setConsent] = useState(false);
  const [haveAccount, setHaveAccount] = useState(false);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [sent, setSent] = useState<Application | null>(null);
  const [agree, setAgree] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ApiError | null>(null);

  const open = data?.rounds.filter((r) => r.state === "open") ?? [];
  useEffect(() => { if (programId) setPick((p) => ({ ...p, program: String(programId) })); }, [programId]);
  useEffect(() => {
    if (pick.round || !open.length) return;
    // a link from a chat (?round=) picks its round when that round is open; one open round is picked anyway
    const wanted = roundId && open.find((r) => r.id === roundId);
    if (wanted) setPick((p) => ({ ...p, round: String(wanted.id) }));
    else if (open.length === 1) setPick((p) => ({ ...p, round: String(open[0].id) }));
  }, [open, pick.round, roundId]);
  // defaults, then what this applicant typed before (their draft for this program, else their last application)
  useEffect(() => {
    if (!schema || !session.ready) return;
    const uid = session.user?.id ?? null;
    if (loadedFor === uid) return;
    setLoadedFor(uid);
    setValues({ ...schema.defaults });
    if (!uid) return;
    const q = new URLSearchParams({ program: pick.program || "0", round: pick.round || "0" });
    api<{ form: FormValues }>(`/api/v1/me/form?${q}`)
      .then((r) => setValues((v) => ({ ...schema.defaults, ...v, ...r.form })))
      .catch(() => undefined);
  }, [schema, session.ready, session.user, loadedFor, pick.program, pick.round]);

  // backend down: the form definition cannot load, so take contact details and keep them for later
  if (data && schemaError?.status === 503) return <PendingApply faculties={data.faculties} programId={programId} />;
  if (!session.ready || !data || !schema) return error || schemaError ? <ErrorBox error={(error || schemaError)!} /> : <Loading />;

  async function run(fn: () => Promise<void>) {
    setErr(null); setBusy(true);
    try { await fn(); } catch (e) { setErr(e as ApiError); } finally { setBusy(false); }
  }

  const save = (later: boolean) => (e?: FormEvent) => {
    e?.preventDefault();
    const problems = formProblems(schema, values, pick);
    if (!session.user && !acct.email) problems.email = "กรุณากรอก";
    if (!session.user && acct.password.length < 10) problems.password = "อย่างน้อย 10 ตัว";
    setErrors(problems);
    if (Object.keys(problems).length) {
      setErr(new ApiError(400, `กรอกให้ครบและถูกต้องก่อน (${Object.keys(problems).length} ช่อง ดูที่ขอบสีแดง)`));
      window.setTimeout(() => document.querySelector(".af-field.bad")?.scrollIntoView({ behavior: "smooth", block: "center" }));
      return;
    }
    if (!consent) { setErr(new ApiError(400, "กรุณาติ๊กยินยอมให้ใช้ข้อมูลเพื่อการรับสมัคร (PDPA)")); return; }
    const fullName = [values.first_name_th, values.last_name_th].filter(Boolean).join(" ");
    void run(async () => {
      const r = await api<Draft & { user: User; csrf: string }>("/api/v1/apply", { body: {
        program_id: Number(pick.program), round_id: Number(pick.round), consent, form: formPayload(schema, values),
        account: session.user ? null : { ...acct, full_name: fullName } } });
      session.set({ user: r.user, csrf: r.csrf, consent: true });
      if (later) navigate("/me", { state: { saved: r.application_id } });
      else setDraft(r);
    });
  };

  const send = () => draft && run(async () => {
    const r = await api<{ application: Application }>(`/api/v1/applications/confirm/${draft.confirm_token}`, { body: { agree } });
    setSent(r.application);
  });

  const programName = data.faculties.flatMap((f) => f.programs).find((p) => String(p.id) === pick.program)?.name_th;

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
    const need = missingDocs(draft.documents);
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
          <button type="button" className="btn" disabled={busy || !agree || need.length > 0} onClick={() => void send()}>ส่งใบสมัคร</button>
          <Link to="/me" className="btn ghost">เก็บไว้ก่อน ส่งทีหลัง</Link>
        </div>
        {need.length > 0
          ? <p className="small doc-bad" role="status">แนบ {need.map((d) => d.kind_th).join(" และ ")} เป็นไฟล์ PDF ก่อน จึงจะส่งใบสมัครได้</p>
          : done < 4 && <p className="small muted">ผลงานและเอกสารอื่นไม่บังคับ แนบเพิ่มทีหลังได้ที่หน้าใบสมัครของฉัน</p>}
      </>
    );
  }

  if (!open.length) return <p className="muted">ตอนนี้ยังไม่มีรอบที่เปิดรับสมัคร ดู<Link to="/admissions">กำหนดการรับสมัคร</Link></p>;

  const account = !session.user && (
    <>
      <label className={`af-field w2${errors.email ? " bad" : ""}`}>
        <span className="af-label">อีเมล (ใช้เข้าสู่ระบบ)<b className="req" aria-hidden="true">*</b></span>
        <input type="email" autoComplete="email" value={acct.email} maxLength={254} required
               onChange={(e) => setAcct({ ...acct, email: e.target.value })} />
        {errors.email && <small className="msg">{errors.email}</small>}
      </label>
      <label className={`af-field w2${errors.password ? " bad" : ""}`}>
        <span className="af-label">ตั้งรหัสผ่าน (10 ตัวขึ้นไป)<b className="req" aria-hidden="true">*</b></span>
        <input type="password" autoComplete="new-password" minLength={10} required value={acct.password}
               onChange={(e) => setAcct({ ...acct, password: e.target.value })} />
        {errors.password && <small className="msg">{errors.password}</small>}
      </label>
    </>
  );

  return (
    <>
      <p className="muted">กรอกฟอร์มเดียว ได้ทั้งบัญชีผู้สมัครและใบสมัคร แล้วแนบเอกสารต่อได้ทันที</p>
      <Steps now={0} />
      {!session.user && (
        <div className="seg" role="tablist" aria-label="บัญชีผู้สมัคร">
          <button type="button" role="tab" aria-selected={!haveAccount} onClick={() => setHaveAccount(false)}>สมัครครั้งแรก</button>
          <button type="button" role="tab" aria-selected={haveAccount} onClick={() => setHaveAccount(true)}>มีบัญชีแล้ว</button>
        </div>
      )}
      {!session.user && haveAccount ? <SignIn onDone={() => { setHaveAccount(false); setLoadedFor(undefined); }} /> : (
        <form onSubmit={save(false)} noValidate>
          {session.user && <p className="muted small">สมัครในชื่อ <b>{session.user.full_name}</b> ({session.user.email}) ข้อมูลที่เคยกรอกเติมให้แล้ว</p>}
          <AppForm schema={schema} values={values} errors={errors} faculties={data.faculties} rounds={open}
                   pick={pick} onPick={setPick} account={account}
                   onChange={(k, v) => { setValues((old) => ({ ...old, [k]: v })); setErrors(({ [k]: _, ...rest }) => rest); }} />
          <div className="af-sec af-final">
            <label className="check">
              <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
              ยินยอมให้มหาวิทยาลัยใช้ข้อมูลในใบสมัคร เพื่อพิจารณารับเข้าศึกษาเท่านั้น (PDPA ถอนได้ทุกเมื่อ)
            </label>
            {err && <ErrorBox error={err} />}
            <div className="af-actions">
              <button type="button" className="btn ghost" disabled={busy} onClick={() => save(true)()}>ยื่นใบสมัครไว้ก่อน</button>
              <button className="btn" disabled={busy}>{busy ? "กำลังบันทึก..." : "บันทึกแล้วแนบเอกสาร"}</button>
            </div>
          </div>
        </form>
      )}
    </>
  );
}
