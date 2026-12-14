import { useState, type FormEvent } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import { api, ApiError, type Application } from "../api";
import { ErrorBox, Loading } from "../components/Status";
import { useSession } from "../session";
import { useApi } from "../useApi";

const LABEL: Record<string, string> = { school: "โรงเรียน", gpa: "เกรดเฉลี่ย", phone: "เบอร์โทร", note: "หมายเหตุ" };

export default function Confirm() {
  const { token = "" } = useParams();
  const session = useSession();
  const { data, error, loading } = useApi<{ application: Application; form: Record<string, string> }>(
    session.user ? `/api/v1/applications/confirm/${encodeURIComponent(token)}` : null);
  const [agree, setAgree] = useState(false);
  const [done, setDone] = useState<Application | null>(null);
  const [err, setErr] = useState<ApiError | null>(null);

  if (!session.ready) return <Loading />;
  if (!session.user) return <Navigate to={`/login?next=/applications/confirm/${encodeURIComponent(token)}`} replace />;
  if (loading) return <Loading />;
  if (error || !data) return <><h1>ยืนยันใบสมัคร</h1><ErrorBox error={error ?? "ไม่พบใบสมัคร"} /></>;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    try {
      const r = await api<{ application: Application }>(`/api/v1/applications/confirm/${encodeURIComponent(token)}`,
        { body: { agree } });
      setDone(r.application);
    } catch (e2) { setErr(e2 as ApiError); }
  }

  const a = done ?? data.application;
  return (
    <section className="narrow">
      <h1>ยืนยันใบสมัคร</h1>
      <dl className="facts">
        <div><dt>หลักสูตร</dt><dd>{a.program}</dd></div>
        <div><dt>รอบ</dt><dd>{a.round}</dd></div>
        {Object.entries(data.form).filter(([, v]) => v).map(([k, v]) => <div key={k}><dt>{LABEL[k] ?? k}</dt><dd>{v}</dd></div>)}
      </dl>
      {done ? (
        <p className="panel ok">ส่งใบสมัครเรียบร้อยแล้ว: {done.status_th} <Link to="/me#applications">ดูสถานะ</Link></p>
      ) : (
        <form className="form" onSubmit={submit}>
          {err && <ErrorBox error={err} />}
          <p className="small muted">ต้องแนบใบ ปพ.1 และรูปถ่ายหน้าตรงเป็นไฟล์ PDF ก่อนส่ง แนบได้ที่ <Link to="/me#applications">ใบสมัครของฉัน</Link></p>
          <label className="check"><input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
            ข้าพเจ้ายืนยันว่าข้อมูลถูกต้อง และต้องการส่งใบสมัครนี้</label>
          <button className="btn" disabled={!agree}>ส่งใบสมัคร</button>
        </form>
      )}
    </section>
  );
}
