import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { api, ApiError, type Application, type Round, type User } from "../api";
import { ErrorBox, Loading } from "../components/Status";
import { thDate } from "../format";
import { useSession } from "../session";
import { useApi } from "../useApi";

interface MeData {
  user: User; consent: boolean; applications: Application[];
  programs: { id: number; name_th: string }[]; open_rounds: Round[];
}

export default function Me() {
  const session = useSession();
  const navigate = useNavigate();
  const { data, error, loading, setData } = useApi<MeData>(session.user ? "/api/v1/me" : null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<ApiError | null>(null);
  const [form, setForm] = useState({ program_id: "", round_id: "", school: "", gpa: "", phone: "" });
  const [password, setPassword] = useState("");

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

  const consent = (accept: boolean) => run(async () => {
    await api("/api/v1/me/consent", { body: { accept } });
    session.set({ consent: accept });
    await reload();
    setMsg(accept ? "บันทึกความยินยอมแล้ว" : "ถอนความยินยอมแล้ว");
  });

  const apply = (e: FormEvent) => { e.preventDefault(); void run(async () => {
    const r = await api<{ confirm_token: string }>("/api/v1/me/applications", { body: {
      ...form, program_id: Number(form.program_id), round_id: Number(form.round_id) } });
    navigate(`/applications/confirm/${r.confirm_token}`);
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
            <button className="btn">บันทึกฉบับร่าง แล้วไปยืนยัน</button>
          </form>
        )}
      </section>

      <section id="applications">
        <h2>ใบสมัครของฉัน</h2>
        {!data.applications.length ? <p className="muted">ยังไม่มีใบสมัคร</p> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>หลักสูตร</th><th>รอบ</th><th>สถานะ</th><th>เลขอ้างอิง</th><th /></tr></thead>
              <tbody>
                {data.applications.map((a) => (
                  <tr key={a.id}>
                    <td><Link to={`/programs/${a.program_slug}`}>{a.program}</Link></td>
                    <td>{a.round}</td>
                    <td><span className={`status status-${a.status}`}>{a.status_th}</span>{a.note && <div className="muted">{a.note}</div>}</td>
                    <td>{a.reference ?? "-"}</td>
                    <td>{a.status === "draft" && <button type="button" className="btn link" onClick={() => void cancel(a.id)}>ยกเลิก</button>}</td>
                  </tr>
                ))}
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
