import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { api, apiForm, ApiError, type Application, type DocSlot, type Round, type User } from "../api";
import { ErrorBox, Loading } from "../components/Status";
import { thDate } from "../format";
import { useSession } from "../session";
import { useApi } from "../useApi";

interface MeData {
  user: User; consent: boolean; applications: Application[];
  programs: { id: number; name_th: string }[]; open_rounds: Round[];
}

const DOC_EDITABLE = ["draft", "submitted", "received"];
const kb = (n: number) => `${Math.max(1, Math.round(n / 1024))} KB`;

function Documents({ app, onChange, run }: {
  app: Application; onChange: (docs: DocSlot[]) => void; run: (fn: () => Promise<void>) => Promise<void>;
}) {
  const editable = DOC_EDITABLE.includes(app.status);
  const base = `/api/v1/me/applications/${app.id}/documents`;
  const upload = (kind: string, f: File | undefined) => f && run(async () => {
    const fd = new FormData();
    fd.append("kind", kind);
    fd.append("file", f);
    onChange((await apiForm<{ documents: DocSlot[] }>(base, fd)).documents);
  });
  const remove = (kind: string) => run(async () => {
    onChange((await api<{ documents: DocSlot[] }>(`${base}/${kind}/delete`, { body: {} })).documents);
  });
  const done = app.documents?.filter((d) => d.uploaded).length ?? 0;
  return (
    <details className="docs" id={`app-${app.id}`} open={app.status === "draft"}>
      <summary>เอกสารหลักฐาน {done}/{app.documents?.length ?? 4}</summary>
      <ol className="doc-list">
        {app.documents?.map((d) => (
          <li key={d.kind}>
            <span className="doc-name">{d.kind_th}</span>
            {d.uploaded && d.file ? (
              <span className="doc-file">
                <a href={`${base}/${d.kind}`} download>{d.file.filename}</a> <span className="muted small">({kb(d.file.size)})</span>
                {editable && <button type="button" className="btn link" onClick={() => void remove(d.kind)}>ลบ</button>}
              </span>
            ) : editable ? (
              <label className="btn ghost small">แนบไฟล์
                <input type="file" className="sr-only" accept="application/pdf,image/jpeg,image/png,.pdf,.jpg,.jpeg,.png"
                       onChange={(e) => { void upload(d.kind, e.target.files?.[0]); e.target.value = ""; }} />
              </label>
            ) : <span className="muted small">ไม่ได้แนบ</span>}
          </li>
        ))}
      </ol>
      {editable && <p className="small muted">PDF, JPG หรือ PNG ไม่เกิน 5 MB ต่อไฟล์ แก้ได้จนกว่าจะเริ่มพิจารณา</p>}
    </details>
  );
}

export default function Me() {
  const session = useSession();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const { data, error, loading, setData } = useApi<MeData>(session.user ? "/api/v1/me" : null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<ApiError | null>(null);
  const [form, setForm] = useState({ program_id: params.get("program") ?? "", round_id: "", school: "", gpa: "", phone: "" });
  const [password, setPassword] = useState("");
  const [pending, setPending] = useState<string | null>(null);

  useEffect(() => { if (window.location.hash) document.querySelector(window.location.hash)?.scrollIntoView(); }, [data]);

  if (!session.ready) return <Loading />;
  if (!session.user) return <Navigate to="/login?next=/me" replace />;
  if (loading || !data) return error ? <ErrorBox error={error} /> : <Loading />;

  async function run(fn: () => Promise<void>) {
    setErr(null);
    setMsg(null);
    try { await fn(); } catch (e) { setErr(e as ApiError); }
  }

  const reload = async () => setData(await api<MeData>("/api/v1/me"));
  const setDocs = (id: number, docs: DocSlot[]) =>
    setData({ ...data, applications: data.applications.map((x) => (x.id === id ? { ...x, documents: docs } : x)) });

  const consent = (accept: boolean) => run(async () => {
    await api("/api/v1/me/consent", { body: { accept } });
    session.set({ consent: accept });
    await reload();
    setMsg(accept ? "บันทึกความยินยอมแล้ว" : "ถอนความยินยอมแล้ว");
  });

  const apply = (e: FormEvent) => { e.preventDefault(); void run(async () => {
    const r = await api<{ confirm_token: string }>("/api/v1/me/applications", { body: {
      ...form, program_id: Number(form.program_id), round_id: Number(form.round_id) } });
    await reload();
    setPending(r.confirm_token);
    setMsg("บันทึกฉบับร่างแล้ว ขั้นต่อไป: แนบเอกสารหลักฐานในตารางด้านล่าง แล้วกดตรวจและยืนยันส่ง");
    document.getElementById("applications")?.scrollIntoView();
  }); };

  const cancel = (id: number) => run(async () => {
    await api(`/api/v1/me/applications/${id}/cancel`, { body: {} });
    await reload();
    setMsg("ยกเลิกฉบับร่างแล้ว");
  });

  const remove = (e: FormEvent) => { e.preventDefault(); void run(async () => {
    if (!window.confirm("ลบบัญชีและข้อมูลส่วนบุคคลทั้งหมด? ย้อนกลับไม่ได้")) return;
    await api("/api/v1/me/delete", { body: { password } });
    await session.refresh();
    navigate("/");
  }); };

  return (
    <>
      <h1>บัญชีของฉัน</h1>
      <p className="muted">{data.user.full_name} · {data.user.email}</p>
      {session.console_url && (
        <p className="panel">คุณเป็น{data.user.role === "admin" ? "ผู้ดูแลระบบ" : "เจ้าหน้าที่"} หน้าจัดการอยู่ที่{" "}
          <a href={`${session.console_url}/${data.user.role === "admin" ? "admin" : "staff/applications"}`} rel="noopener">
            ระบบหลังบ้าน</a> (เข้าสู่ระบบอีกครั้งที่นั่น)</p>
      )}
      {msg && <p className="panel ok" role="status">{msg}</p>}
      {err && <ErrorBox error={err} />}

      <section className="panel" id="consent">
        <h2>ความยินยอม (PDPA)</h2>
        <p>ยินยอมให้มหาวิทยาลัยใช้ชื่อ อีเมล และข้อมูลในใบสมัคร เพื่อพิจารณารับเข้าศึกษาเท่านั้น ถอนได้ทุกเมื่อ</p>
        {data.consent
          ? <button type="button" className="btn ghost" onClick={() => void consent(false)}>ถอนความยินยอม</button>
          : <button type="button" className="btn" onClick={() => void consent(true)}>ยินยอม</button>}
      </section>

      <section className="panel" id="apply">
        <h2>ยื่นใบสมัคร</h2>
        {!data.consent ? <p className="muted">กรุณายินยอมตามด้านบนก่อนสมัคร</p>
          : !data.open_rounds.length ? <p className="muted">ยังไม่มีรอบที่เปิดรับ</p> : (
          <form className="form" onSubmit={apply}>
            <label>หลักสูตร<select value={form.program_id} onChange={(e) => setForm({ ...form, program_id: e.target.value })} required>
              <option value="">เลือกหลักสูตร</option>
              {data.programs.map((p) => <option key={p.id} value={p.id}>{p.name_th}</option>)}
            </select></label>
            <label>รอบรับสมัคร<select value={form.round_id} onChange={(e) => setForm({ ...form, round_id: e.target.value })} required>
              <option value="">เลือกรอบ</option>
              {data.open_rounds.map((r) => <option key={r.id} value={r.id}>{r.name} (ถึง {thDate(r.close_at)})</option>)}
            </select></label>
            <label>โรงเรียน<input value={form.school} maxLength={200} onChange={(e) => setForm({ ...form, school: e.target.value })} /></label>
            <label>เกรดเฉลี่ย<input value={form.gpa} maxLength={4} inputMode="decimal" placeholder="เช่น 3.25"
                                    onChange={(e) => setForm({ ...form, gpa: e.target.value })} /></label>
            <label>เบอร์โทร<input value={form.phone} maxLength={20} inputMode="tel" autoComplete="tel"
                                  onChange={(e) => setForm({ ...form, phone: e.target.value })} /></label>
            <button className="btn">บันทึกฉบับร่าง แล้วแนบเอกสาร</button>
          </form>
        )}
      </section>

      <section id="applications">
        <h2>ใบสมัครของฉัน</h2>
        {pending && (
          <p className="panel ok">แนบเอกสารแล้ว (หรือจะแนบทีหลังก็ได้) ให้ตรวจข้อมูลและยืนยันส่งภายใน 30 นาที{" "}
            <Link to={`/applications/confirm/${pending}`} className="btn small">ตรวจและยืนยันส่งใบสมัคร</Link></p>
        )}
        {!data.applications.length ? <p className="muted">ยังไม่มีใบสมัคร</p> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>หลักสูตร</th><th>รอบ</th><th>สถานะ</th><th>เลขอ้างอิง</th><th /></tr></thead>
              <tbody>
                {data.applications.flatMap((a) => [
                  <tr key={a.id}>
                    <td><Link to={`/programs/${a.program_slug}`}>{a.program}</Link></td>
                    <td>{a.round}</td>
                    <td><span className={`status status-${a.status}`}>{a.status_th}</span>{a.note && <div className="muted">{a.note}</div>}</td>
                    <td>{a.reference ?? "-"}</td>
                    <td>{a.status === "draft" && <button type="button" className="btn link" onClick={() => void cancel(a.id)}>ยกเลิก</button>}</td>
                  </tr>,
                  <tr key={`${a.id}-docs`} className="doc-row">
                    <td colSpan={5}><Documents app={a} run={run} onChange={(d) => setDocs(a.id, d)} /></td>
                  </tr>,
                ])}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {data.user.role !== "admin" && (
        <section className="panel danger-zone" id="delete">
          <h2>ลบบัญชี</h2>
          <p>ลบชื่อ อีเมล และข้อมูลในใบสมัครทั้งหมด ยกเลิกการเชื่อมต่อ AI ทุกตัว ย้อนกลับไม่ได้</p>
          <form className="inline-form" onSubmit={remove}>
            <label className="sr-only" htmlFor="delpw">รหัสผ่าน</label>
            <input id="delpw" type="password" autoComplete="current-password" placeholder="ยืนยันด้วยรหัสผ่าน"
                   value={password} onChange={(e) => setPassword(e.target.value)} required />
            <button className="btn danger">ลบบัญชี</button>
          </form>
        </section>
      )}
    </>
  );
}
