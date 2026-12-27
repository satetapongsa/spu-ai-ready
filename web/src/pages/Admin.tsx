import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api";
import { thDate } from "../format";
import { ErrorBox, Loading } from "../components/Status";
import { useSession } from "../session";
import Exec from "./Exec";
import ManageApplications from "./ManageApplications";
import GeoAdmin from "./GeoAdmin";

interface AdminUser {
  id: number; email: string; full_name: string; role: string; verified: boolean; deleted: boolean;
  created_at: string; applications: number;
}
interface UserList { users: AdminUser[]; total: number; page: number; pages: number; roles: Record<string, string>; counts: Record<string, number> }
interface LogItem {
  id: number; at: string; actor?: string; actor_email?: string | null; action?: string; target?: string;
  detail?: Record<string, unknown>; tool?: string; client?: string; query?: string; results?: number; status?: string; ms?: number;
}
interface LogList { kind: string; items: LogItem[]; total: number; page: number; pages: number; actions: string[] }

const ROLE_TH: Record<string, string> = { applicant: "ผู้สมัคร", staff: "เจ้าหน้าที่รับสมัคร", executive: "ผู้บริหาร", admin: "ผู้ดูแลระบบ" };
const ROLE_HINT: Record<string, string> = {
  applicant: "สมัครเรียนและดูใบสมัครของตัวเอง",
  staff: "ดูและเปลี่ยนสถานะใบสมัครทุกคน",
  executive: "ดูภาพรวมการรับสมัคร และจัดการใบสมัคร",
  admin: "ทุกอย่าง รวมถึงให้สิทธิ์ ดู log และลบข้อมูล",
};

function Pager({ page, pages, onPage }: { page: number; pages: number; onPage: (p: number) => void }) {
  if (pages <= 1) return null;
  return (
    <div className="quiz-nav">
      <button type="button" className="btn ghost small" disabled={page <= 1} onClick={() => onPage(page - 1)}>ก่อนหน้า</button>
      <span className="muted">หน้า {page} / {pages}</span>
      <button type="button" className="btn ghost small" disabled={page >= pages} onClick={() => onPage(page + 1)}>ถัดไป</button>
    </div>
  );
}

/** Accounts and roles: give a role by email, change roles, delete a person's data for good. */
function Users() {
  const me = useSession().user;
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [role, setRole] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<UserList | null>(null);
  const [err, setErr] = useState<ApiError | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [grant, setGrant] = useState({ email: "", role: "staff" });

  const load = useCallback(async () => {
    try {
      setData(await api<UserList>(`/api/v1/admin/users?${new URLSearchParams({ q: query, role, page: String(page) })}`));
      setErr(null);
    } catch (e) { setErr(e as ApiError); }
  }, [query, role, page]);
  useEffect(() => { void load(); }, [load]);

  const act = async (fn: () => Promise<string>) => {
    setMsg(null); setErr(null);
    try { setMsg(await fn()); await load(); } catch (e) { setErr(e as ApiError); }
  };
  const give = (e: FormEvent) => { e.preventDefault(); void act(async () => {
    const r = await api<{ email: string; role: string }>("/api/v1/admin/roles", { body: grant });
    setGrant({ ...grant, email: "" });
    return `ให้สิทธิ์ ${ROLE_TH[r.role]} กับ ${r.email} แล้ว มีผลทันที`;
  }); };
  const change = (u: AdminUser, next: string) => {
    if (!window.confirm(`เปลี่ยนสิทธิ์ ${u.email} จาก ${ROLE_TH[u.role]} เป็น ${ROLE_TH[next]}?`)) return;
    void act(async () => {
      await api(`/api/v1/admin/users/${u.id}/role`, { body: { role: next } });
      return `เปลี่ยนสิทธิ์ ${u.email} เป็น ${ROLE_TH[next]} แล้ว`;
    });
  };
  const purge = (u: AdminUser) => {
    const typed = window.prompt(`ลบข้อมูลของ ${u.full_name} (${u.email}) ถาวร: ใบสมัคร ${u.applications} ใบ เอกสาร และการเชื่อมต่อทั้งหมด ย้อนกลับไม่ได้\nพิมพ์อีเมลของผู้ใช้เพื่อยืนยัน`);
    if (typed === null) return;
    void act(async () => {
      const r = await api<{ applications_removed: number }>(`/api/v1/admin/users/${u.id}/delete`, { body: { confirm: typed } });
      return `ลบข้อมูลของ ${u.email} แล้ว (ใบสมัคร ${r.applications_removed} ใบ)`;
    });
  };

  return (
    <section>
      <h2>ผู้ใช้และสิทธิ์</h2>
      <form className="card adm-grant" onSubmit={give}>
        <label>อีเมล<input type="email" required maxLength={254} value={grant.email} placeholder="name@example.com"
                           onChange={(e) => setGrant({ ...grant, email: e.target.value })} /></label>
        <label>สิทธิ์<select value={grant.role} onChange={(e) => setGrant({ ...grant, role: e.target.value })}>
          {Object.entries(ROLE_TH).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select></label>
        <button className="btn">ให้สิทธิ์</button>
        <p className="muted small">{ROLE_HINT[grant.role]} · เจ้าของอีเมลต้องสมัครสมาชิกก่อน</p>
      </form>

      <div className="chips" role="tablist" aria-label="กรองตามสิทธิ์">
        {[["", "ทั้งหมด"], ...Object.entries(ROLE_TH)].map(([k, v]) => (
          <button key={k} type="button" role="tab" aria-selected={role === k} className={`chip${role === k ? " on" : ""}`}
                  onClick={() => { setRole(k); setPage(1); }}>
            {v} {k ? data?.counts[k] ?? 0 : Object.values(data?.counts ?? {}).reduce((a, b) => a + b, 0)}
          </button>
        ))}
      </div>
      <form className="mg-search" onSubmit={(e) => { e.preventDefault(); setQuery(q); setPage(1); }}>
        <input type="search" value={q} maxLength={100} placeholder="ค้นหาชื่อหรืออีเมล" aria-label="ค้นหาผู้ใช้"
               onChange={(e) => setQ(e.target.value)} />
        <button className="btn small">ค้นหา</button>
      </form>
      {msg && <p className="panel ok" role="status">{msg}</p>}
      {err && <ErrorBox error={err} />}
      {!data ? <Loading /> : !data.users.length ? <p className="muted">ไม่พบผู้ใช้</p> : (
        <div className="table-wrap card mg-table">
          <table>
            <thead><tr><th>#</th><th>ผู้ใช้</th><th>สมัครเมื่อ</th><th>ใบสมัคร</th><th>สิทธิ์</th><th /></tr></thead>
            <tbody>
              {data.users.map((u) => (
                <tr key={u.id}>
                  <td>{u.id}</td>
                  <td>{u.full_name}<div className="muted small">{u.email}{u.verified ? "" : " · ยังไม่ยืนยันอีเมล"}</div></td>
                  <td className="small">{thDate(u.created_at)}</td>
                  <td>{u.applications}</td>
                  <td>
                    {u.id === me?.id ? <span>{ROLE_TH[u.role]} (คุณ)</span> : (
                      <select aria-label={`สิทธิ์ของ ${u.email}`} value={u.role} onChange={(e) => change(u, e.target.value)}>
                        {Object.entries(ROLE_TH).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                      </select>
                    )}
                  </td>
                  <td>{u.id !== me?.id && u.role !== "admin" && (
                    <button type="button" className="btn link danger-link" onClick={() => purge(u)}>ลบข้อมูลถาวร</button>)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pager page={data.page} pages={data.pages} onPage={setPage} />}
    </section>
  );
}

const ACTION_TH: Record<string, string> = {
  application: "ใบสมัคร", user: "ผู้ใช้", document: "เอกสาร", consent: "ความยินยอม", token: "token",
  program: "หลักสูตร", aeo: "AEO", geo: "GEO", outbox: "ส่งต่อระบบรับสมัคร", oauth: "OAuth",
};

/** Who did what (audit log) and what AI apps called (tool log). */
function Logs() {
  const [kind, setKind] = useState<"audit" | "tools">("audit");
  const [action, setAction] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<LogList | null>(null);
  const [err, setErr] = useState<ApiError | null>(null);

  useEffect(() => {
    const p = new URLSearchParams({ kind, page: String(page), ...(action ? { action } : {}) });
    api<LogList>(`/api/v1/admin/logs?${p}`).then((r) => { setData(r); setErr(null); }).catch(setErr);
  }, [kind, action, page]);

  const detail = (d?: Record<string, unknown>) =>
    Object.entries(d ?? {}).map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : String(v)}`).join(" · ");

  return (
    <section>
      <h2>Log การใช้งาน</h2>
      <div className="seg" role="tablist" aria-label="ประเภท log">
        <button type="button" role="tab" aria-selected={kind === "audit"} onClick={() => { setKind("audit"); setAction(""); setPage(1); }}>การกระทำในระบบ</button>
        <button type="button" role="tab" aria-selected={kind === "tools"} onClick={() => { setKind("tools"); setAction(""); setPage(1); }}>การเรียกใช้จากแอป AI</button>
      </div>
      {data && data.actions.length > 0 && (
        <div className="chips">
          {["", ...data.actions].map((a) => (
            <button key={a} type="button" className={`chip${action === a ? " on" : ""}`} onClick={() => { setAction(a); setPage(1); }}>
              {a ? (kind === "audit" ? ACTION_TH[a] ?? a : a) : "ทั้งหมด"}
            </button>
          ))}
        </div>
      )}
      {err && <ErrorBox error={err} />}
      {!data ? <Loading /> : !data.items.length ? <p className="muted">ยังไม่มีรายการ</p> : (
        <div className="table-wrap card mg-table adm-logs">
          <table>
            {kind === "audit" ? (
              <>
                <thead><tr><th>เวลา</th><th>ผู้ทำ</th><th>การกระทำ</th><th>เป้าหมาย</th><th>รายละเอียด</th></tr></thead>
                <tbody>{data.items.map((i) => (
                  <tr key={i.id}>
                    <td className="small">{new Date(i.at).toLocaleString("th-TH")}</td>
                    <td className="small">{i.actor_email ?? i.actor}</td>
                    <td><code>{i.action}</code></td>
                    <td>{i.target}</td>
                    <td className="small muted">{detail(i.detail)}</td>
                  </tr>
                ))}</tbody>
              </>
            ) : (
              <>
                <thead><tr><th>เวลา</th><th>เครื่องมือ</th><th>แอป</th><th>คำค้น</th><th>ผล</th><th>สถานะ</th><th>ms</th></tr></thead>
                <tbody>{data.items.map((i) => (
                  <tr key={i.id}>
                    <td className="small">{new Date(i.at).toLocaleString("th-TH")}</td>
                    <td><code>{i.tool}</code></td>
                    <td className="small">{i.client}</td>
                    <td className="small">{i.query}</td>
                    <td>{i.results}</td>
                    <td>{i.status}</td>
                    <td>{i.ms}</td>
                  </tr>
                ))}</tbody>
              </>
            )}
          </table>
        </div>
      )}
      {data && <Pager page={data.page} pages={data.pages} onPage={setPage} />}
    </section>
  );
}

type Tab = "overview" | "applications" | "users" | "logs" | "geo";
const TABS: { id: Tab; label: string; roles: string[] }[] = [
  { id: "overview", label: "ภาพรวมผู้บริหาร", roles: ["executive", "admin"] },
  { id: "applications", label: "ใบสมัคร", roles: ["staff", "executive", "admin"] },
  { id: "users", label: "ผู้ใช้และสิทธิ์", roles: ["admin"] },
  { id: "logs", label: "Log", roles: ["admin"] },
  { id: "geo", label: "AEO / GEO", roles: ["admin"] },
];

/** One place for everything behind the scenes; each role sees only its own tabs (the server checks again). */
export default function Admin() {
  const { user, ready } = useSession();
  const [params, setParams] = useSearchParams();
  if (!ready) return <Loading />;
  if (!user) return <Navigate to="/login?next=/admin" replace />;
  const tabs = TABS.filter((t) => t.roles.includes(user.role));
  if (!tabs.length) {
    return (
      <section className="narrow">
        <h1>ระบบจัดการ</h1>
        <p className="panel warn">หน้านี้สำหรับเจ้าหน้าที่ ผู้บริหาร และผู้ดูแลระบบ</p>
        <Link to="/me">กลับไปบัญชีของฉัน</Link>
      </section>
    );
  }
  const tab = tabs.find((t) => t.id === params.get("tab"))?.id ?? tabs[0].id;

  return (
    <div className="adm">
      <header className="exec-head">
        <div>
          <h1>ระบบจัดการ</h1>
          <p className="muted small">{user.full_name} · {ROLE_TH[user.role]}</p>
        </div>
      </header>
      <nav className="adm-tabs" role="tablist" aria-label="ส่วนของระบบจัดการ">
        {tabs.map((t) => (
          <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} className={tab === t.id ? "on" : undefined}
                  onClick={() => setParams({ tab: t.id })}>{t.label}</button>
        ))}
      </nav>
      {tab === "overview" && <Exec embedded />}
      {tab === "applications" && <ManageApplications embedded />}
      {tab === "users" && <Users />}
      {tab === "logs" && <Logs />}
      {tab === "geo" && <GeoAdmin />}
    </div>
  );
}
