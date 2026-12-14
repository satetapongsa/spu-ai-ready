import { useCallback, useEffect, useRef, useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { api, ApiError, type Application, type DocSlot } from "../api";
import { thDate } from "../format";
import { ErrorBox, Loading } from "../components/Status";
import { useSession } from "../session";
import { Tracker } from "./Me";

interface Row extends Application { applicant: string; email: string; phone: string; next: string[] }
interface ListData {
  applications: Row[]; total: number; page: number; pages: number; counts: Record<string, number>;
  version: string | null; status_th: Record<string, string>; reviews_here: boolean;
}
interface Detail extends Row {
  faculty: string; form: { title: string; rows: { label: string; value: string }[] }[]; documents: DocSlot[];
}

const POLL_MS = 8000;

/** Admin only: remove one application and its files from the database for good. The applicant is not notified;
    it simply disappears from their page. */
async function purgeApplication(id: number, who: string): Promise<boolean> {
  if (!window.confirm(`ลบใบสมัคร #${id} ของ ${who} และเอกสารทั้งหมดออกจากฐานข้อมูลถาวร\nผู้สมัครจะไม่เห็นใบสมัครนี้อีก และไม่มีการแจ้งเตือน ย้อนกลับไม่ได้`)) return false;
  await api(`/api/v1/admin/applications/${id}/delete`, { body: { confirm: String(id) } });
  return true;
}
// the main path first; other outcomes after
const MAIN = ["received", "acknowledged", "confirmed"];
const ACTION: Record<string, string> = {
  acknowledged: "ตอบรับใบสมัคร", confirmed: "ยืนยันเอกสารแล้ว", received: "รอตอบรับ",
  under_review: "กำลังพิจารณา", accepted: "ผ่านการคัดเลือก", waitlisted: "สำรอง", rejected: "ไม่ผ่าน",
  docs_pending: "รอเอกสารเพิ่มเติม", cancelled: "ยกเลิกใบสมัคร",
};
const order = (a: string, b: string) => (MAIN.indexOf(b) - MAIN.indexOf(a)) || a.localeCompare(b);

// the next step forward on the main path, shown as the one big button
const FORWARD: Record<string, string> = { submitted: "acknowledged", received: "acknowledged", acknowledged: "confirmed" };

function label(from: string, to: string, th: Record<string, string>): string {
  const back = MAIN.indexOf(to) >= 0 && MAIN.indexOf(to) < MAIN.indexOf(from);
  return back ? `ย้อนกลับเป็น ${th[to] ?? to}` : ACTION[to] ?? th[to] ?? to;
}

function StatusButtons({ row, th, busy, onSet }: { row: Row; th: Record<string, string>; busy: boolean; onSet: (s: string) => void }) {
  if (!row.next.length) return <span className="muted small">-</span>;
  const primary = row.next.includes(FORWARD[row.status]) ? FORWARD[row.status] : undefined;
  const rest = [...row.next].filter((s) => s !== primary).sort(order);
  return (
    <div className="mg-actions">
      {primary && <button type="button" className="btn small" disabled={busy} onClick={() => onSet(primary)}>{ACTION[primary]}</button>}
      {rest.length > 0 && (
        <select aria-label={`เปลี่ยนสถานะใบสมัคร ${row.id}`} value="" disabled={busy}
                onChange={(e) => e.target.value && onSet(e.target.value)}>
          <option value="">เปลี่ยนเป็น...</option>
          {rest.map((s) => <option key={s} value={s}>{label(row.status, s, th)}</option>)}
        </select>
      )}
    </div>
  );
}

function DetailPanel({ id, onClose, canDelete, onDeleted }: { id: number; onClose: () => void; canDelete: boolean;
                                                                onDeleted: (msg: string) => void }) {
  const [d, setD] = useState<Detail | null>(null);
  const [err, setErr] = useState<ApiError | null>(null);
  useEffect(() => { api<Detail>(`/api/v1/manage/applications/${id}`).then(setD).catch(setErr); }, [id]);
  const purge = async () => {
    if (!d) return;
    try {
      if (await purgeApplication(d.id, d.applicant)) onDeleted(`ลบใบสมัคร #${d.id} ออกจากฐานข้อมูลแล้ว`);
    } catch (e) { setErr(e as ApiError); }
  };
  return (
    <tr className="mg-detail">
      <td colSpan={canDelete ? 7 : 6}>
        {err ? <ErrorBox error={err} /> : !d ? <Loading /> : (
          <div className="mg-sheet">
            <div className="row-head">
              <h3>ใบสมัคร #{d.id}: {d.applicant}</h3>
              <button type="button" className="btn ghost small" onClick={onClose}>ปิด</button>
            </div>
            <p className="muted small">{d.faculty} · {d.program} · {d.round} · อีเมล {d.email}</p>
            <div className="mg-form">
              {d.form.map((sec) => (
                <section key={sec.title}>
                  <h4>{sec.title}</h4>
                  <dl>{sec.rows.map((r) => <div key={r.label}><dt>{r.label}</dt><dd>{r.value}</dd></div>)}</dl>
                </section>
              ))}
            </div>
            <h4>เอกสาร</h4>
            <ul className="mg-docs">
              {d.documents.map((doc) => (
                <li key={doc.kind}>
                  {doc.uploaded
                    ? <a href={`/api/v1/manage/applications/${d.id}/documents/${doc.kind}`}>{doc.kind_th} ({doc.file?.filename})</a>
                    : <span className="muted">{doc.kind_th}: ยังไม่แนบ</span>}
                </li>
              ))}
            </ul>
            {canDelete && (
              <p><button type="button" className="btn danger small" onClick={() => void purge()}>ลบใบสมัครนี้ถาวร</button></p>
            )}
          </div>
        )}
      </td>
    </tr>
  );
}

/** Admissions management: every sent application, change its status; the applicant's page shows it within seconds. */
export default function ManageApplications({ embedded = false }: { embedded?: boolean }) {
  const session = useSession();
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<ListData | null>(null);
  const [err, setErr] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState<number | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const version = useRef<string | null>(null);

  const url = `/api/v1/manage/applications?${new URLSearchParams({ status, q: query, page: String(page) })}`;
  const load = useCallback(async (quiet = false) => {
    try {
      const r = await api<ListData>(url);
      if (quiet && r.version === version.current) return;
      version.current = r.version;
      setData(r);
      setErr(null);
    } catch (e) { if (!quiet) setErr(e as ApiError); }
  }, [url]);

  useEffect(() => { if (session.can_manage) void load(); }, [load, session.can_manage]);
  // other staff (or the applicant sending a new one) show up without reloading
  useEffect(() => {
    if (!session.can_manage) return;
    const t = window.setInterval(() => { if (!document.hidden) void load(true); }, POLL_MS);
    return () => window.clearInterval(t);
  }, [load, session.can_manage]);

  if (!session.ready) return <Loading />;
  if (!session.user) return <Navigate to="/login?next=/exec/applications" replace />;
  if (!session.can_manage) {
    return (
      <section className="narrow">
        <h1>จัดการใบสมัคร</h1>
        <p className="panel warn">หน้านี้สำหรับเจ้าหน้าที่รับสมัครและผู้บริหาร</p>
        <Link to="/me">กลับไปบัญชีของฉัน</Link>
      </section>
    );
  }

  const setStatusOf = async (row: Row, next: string) => {
    setBusy(row.id); setMsg(null); setErr(null);
    try {
      const r = await api<Row>(`/api/v1/manage/applications/${row.id}/status`, { body: { status: next, note: "" } });
      setMsg(`ใบสมัคร #${r.id} (${r.applicant}) เป็น "${r.status_th}" แล้ว ผู้สมัครเห็นทันที`);
      await load();
    } catch (e) { setErr(e as ApiError); } finally { setBusy(null); }
  };

  const removeRow = async (row: Row) => {
    setMsg(null); setErr(null); setBusy(row.id);
    try {
      if (await purgeApplication(row.id, row.applicant)) {
        if (open === row.id) setOpen(null);
        setMsg(`ลบใบสมัคร #${row.id} (${row.applicant}) ออกจากฐานข้อมูลแล้ว`);
        await load();
      }
    } catch (e) { setErr(e as ApiError); } finally { setBusy(null); }
  };

  const counts = data?.counts ?? {};
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  const tabs: [string, string][] = [["", "ทั้งหมด"], ["received", "รอตอบรับ"], ["acknowledged", "ได้รับใบสมัครแล้ว"],
                                    ["docs_pending", "รอเอกสาร"], ["confirmed", "ยืนยันเอกสารแล้ว"],
                                    ["rejected", "ไม่ผ่าน"], ["cancelled", "ยกเลิก"]];
  const isAdmin = session.user?.role === "admin";
  const countOf = (k: string) => (k === "" ? total : k === "received" ? (counts.received ?? 0) + (counts.submitted ?? 0) : counts[k] ?? 0);

  return (
    <>
      <div className="exec-head">
        <div>
          {embedded ? <h2>ใบสมัครทุกคน</h2> : <h1>จัดการใบสมัคร</h1>}
          <p className="muted">ใบสมัครที่ส่งแล้วทุกคน เปลี่ยนสถานะแล้วหน้าของผู้สมัครอัปเดตเองภายในไม่กี่วินาที <span className="live">อัปเดตอัตโนมัติ</span></p>
        </div>
        {!embedded && <Link to="/admin" className="btn ghost small">ระบบจัดการ</Link>}
      </div>
      {data && !data.reviews_here && (
        <p className="panel warn">ระบบเชื่อมกับระบบรับสมัครของมหาวิทยาลัย สถานะปกติเปลี่ยนที่ระบบนั้น
          {isAdmin ? " ผู้ดูแลระบบยังแก้สถานะเองได้ (ระบบนั้นอาจส่งสถานะใหม่มาทับภายหลัง)" : ""}</p>
      )}

      <div className="chips" role="tablist" aria-label="กรองตามสถานะ">
        {tabs.map(([k, label]) => (
          <button key={k} type="button" role="tab" aria-selected={status === k} className={`chip${status === k ? " on" : ""}`}
                  onClick={() => { setStatus(k); setPage(1); }}>{label} {countOf(k)}</button>
        ))}
      </div>
      <form className="mg-search" onSubmit={(e) => { e.preventDefault(); setQuery(q); setPage(1); }}>
        <input type="search" value={q} maxLength={80} placeholder="ค้นหาชื่อหรืออีเมลผู้สมัคร" aria-label="ค้นหาผู้สมัคร"
               onChange={(e) => setQ(e.target.value)} />
        <button className="btn small">ค้นหา</button>
      </form>
      {msg && <p className="panel ok" role="status">{msg}</p>}
      {err && <ErrorBox error={err} onRetry={() => void load()} />}

      {!data ? <Loading /> : !data.applications.length ? <p className="muted">ไม่มีใบสมัครในกลุ่มนี้</p> : (
        <div className="table-wrap card mg-table">
          <table>
            <thead><tr><th>#</th><th>ผู้สมัคร</th><th>สาขา / รอบ</th><th>ส่งเมื่อ</th><th>สถานะ</th><th>เปลี่ยนสถานะ</th>{isAdmin && <th>ลบ</th>}</tr></thead>
            <tbody>
              {data.applications.flatMap((a) => [
                <tr key={a.id}>
                  <td>{a.id}</td>
                  <td><button type="button" className="btn link" aria-expanded={open === a.id}
                              onClick={() => setOpen(open === a.id ? null : a.id)}>{a.applicant}</button>
                    <div className="muted small">{a.email}{a.phone && ` · ${a.phone}`}</div></td>
                  <td>{a.program}<div className="muted small">{a.round}</div></td>
                  <td className="small">{a.submitted_at ? thDate(a.submitted_at) : "-"}</td>
                  <td><span className={`status status-${a.status}`}>{a.status_th}</span><Tracker stage={a.stage} /></td>
                  <td><StatusButtons row={a} th={data.status_th} busy={busy === a.id} onSet={(s) => void setStatusOf(a, s)} /></td>
                  {isAdmin && <td><button type="button" className="btn danger small" disabled={busy === a.id}
                                          aria-label={`ลบใบสมัคร ${a.id} ของ ${a.applicant}`}
                                          onClick={() => void removeRow(a)}>ลบใบสมัคร</button></td>}
                </tr>,
                open === a.id ? <DetailPanel key={`${a.id}-d`} id={a.id} onClose={() => setOpen(null)} canDelete={isAdmin}
                                             onDeleted={(m) => { setOpen(null); setMsg(m); void load(); }} /> : null,
              ])}
            </tbody>
          </table>
        </div>
      )}
      {data && data.pages > 1 && (
        <div className="quiz-nav">
          <button type="button" className="btn ghost small" disabled={page <= 1} onClick={() => setPage(page - 1)}>ก่อนหน้า</button>
          <span className="muted">หน้า {data.page} / {data.pages}</span>
          <button type="button" className="btn ghost small" disabled={page >= data.pages} onClick={() => setPage(page + 1)}>ถัดไป</button>
        </div>
      )}
    </>
  );
}
