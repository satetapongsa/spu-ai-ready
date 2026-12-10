import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { api, ApiError, type Application, type DocSlot, type Round, type User } from "../api";
import Documents from "../components/Documents";
import { ErrorBox, Loading } from "../components/Status";
import { useSession } from "../session";
import { VerifyBanner } from "./Account";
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
  const setDocs = (id: number, docs: DocSlot[]) =>
    setData({ ...data, applications: data.applications.map((x) => (x.id === id ? { ...x, documents: docs } : x)) });

  const consent = (accept: boolean) => run(async () => {
    await api("/api/v1/me/consent", { body: { accept } });
    session.set({ consent: accept });
    await reload();
    setMsg(accept ? "บันทึกความยินยอมแล้ว" : "ถอนความยินยอมแล้ว");
  });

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
      <VerifyBanner />
      {(data.user.role === "executive" || data.user.role === "admin") && (
        <p className="panel"><Link to="/exec">เปิดแดชบอร์ดผู้บริหาร</Link> ยอดสมัคร ผู้สนใจ และการใช้งาน AI</p>
      )}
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

      <section id="applications">
        <div className="row-head">
          <h2>ใบสมัครของฉัน</h2>
          <Link to="/apply" className="btn small">สมัครหลักสูตรใหม่</Link>
        </div>
        {!data.applications.length ? <p className="muted">ยังไม่มีใบสมัคร <Link to="/">ทำแบบทดสอบหาสาขาที่ใช่</Link> แล้วสมัครต่อได้เลย</p> : (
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
                    <td colSpan={5}>
                      <details className="docs" open={a.status === "draft"}>
                        <summary>เอกสารหลักฐาน {a.documents?.filter((d) => d.uploaded).length ?? 0}/{a.documents?.length ?? 4}</summary>
                        <Documents appId={a.id} status={a.status} docs={a.documents ?? []} run={run} onChange={(d) => setDocs(a.id, d)} />
                      </details>
                      {a.status === "draft" && <p className="small muted">ยังไม่ได้ส่ง: กด "สมัครหลักสูตรใหม่" แล้วเลือกหลักสูตรและรอบเดิมเพื่อส่งต่อ</p>}
                    </td>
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
