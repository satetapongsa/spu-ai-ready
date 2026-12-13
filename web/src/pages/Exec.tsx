import { useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { ErrorBox, Loading } from "../components/Status";
import { useSession } from "../session";
import { useApi } from "../useApi";

interface Overview {
  days: number;
  generated_at: string;
  kpi: { applications: number; drafts: number; accepted: number; applicants: number; new_applicants: number;
         verified: number; quizzes: number; chats: number; ai_calls: number };
  funnel: { step: string; count: number }[];
  by_faculty: { faculty: string; count: number; accepted: number }[];
  top_programs: { program: string; count: number }[];
  by_round: { round: string; count: number }[];
  weekly: { week: string; count: number }[];
  quiz_interest: { program: string; count: number }[];
  quiz_types: { type: string; count: number }[];
  ai_platforms: { platform: string; count: number }[];
}

const nf = new Intl.NumberFormat("th-TH");
const shortDate = (iso: string) => new Date(iso + "T00:00:00").toLocaleDateString("th-TH", { day: "numeric", month: "short" });

/** One-series horizontal bars: the label and the value are text, the bar only shows size. */
function Bars({ rows, unit = "" }: { rows: { label: string; value: number }[]; unit?: string }) {
  if (!rows.length) return <p className="muted small">ยังไม่มีข้อมูลในช่วงนี้</p>;
  const max = Math.max(...rows.map((r) => r.value), 1);
  return (
    <ul className="hbars">
      {rows.map((r) => (
        <li key={r.label} title={`${r.label}: ${nf.format(r.value)}${unit}`}>
          <span className="hbar-label">{r.label}</span>
          <span className="hbar-track"><span className="hbar-fill" style={{ width: `${(r.value / max) * 100}%` }} /></span>
          <span className="hbar-value">{nf.format(r.value)}</span>
        </li>
      ))}
    </ul>
  );
}

/** Applications per week (12 weeks), columns from a zero baseline; hover or focus shows the week and count. */
function Weekly({ rows }: { rows: Overview["weekly"] }) {
  const max = Math.max(...rows.map((r) => r.count), 1);
  const total = rows.reduce((a, r) => a + r.count, 0);
  return (
    <figure className="weekly">
      <div className="weekly-plot" role="img"
           aria-label={`ใบสมัครรายสัปดาห์ 12 สัปดาห์ล่าสุด รวม ${total} ใบ`}>
        {rows.map((r) => (
          <span key={r.week} className="weekly-col" tabIndex={0} title={`สัปดาห์ ${shortDate(r.week)}: ${r.count} ใบ`}>
            <span className="weekly-bar" style={{ height: `${(r.count / max) * 100}%` }} />
            <span className="weekly-tip">{shortDate(r.week)} · {r.count}</span>
          </span>
        ))}
      </div>
      <figcaption className="weekly-axis"><span>{shortDate(rows[0]?.week ?? "")}</span><span>สัปดาห์นี้</span></figcaption>
    </figure>
  );
}

export default function Exec({ embedded = false }: { embedded?: boolean }) {
  const { user, ready } = useSession();
  const [days, setDays] = useState(30);
  const allowed = user && (user.role === "executive" || user.role === "admin");
  const { data, error, loading } = useApi<Overview>(allowed ? `/api/v1/exec/overview?days=${days}` : null);

  if (!ready) return <Loading />;
  if (!user) return <Navigate to="/login?next=/exec" replace />;
  if (!allowed) {
    return (
      <section className="narrow">
        <h1>แดชบอร์ดผู้บริหาร</h1>
        <p className="panel warn">หน้านี้สำหรับผู้บริหาร ให้ผู้ดูแลระบบเพิ่มสิทธิ์ "executive" ให้บัญชีของคุณก่อน</p>
        <Link to="/me">กลับไปบัญชีของฉัน</Link>
      </section>
    );
  }

  const k = data?.kpi;
  const tiles = k ? [
    ["ใบสมัครที่ส่งแล้ว", k.applications, `ผ่านการคัดเลือก ${nf.format(k.accepted)} · ร่างค้าง ${nf.format(k.drafts)}`],
    ["ผู้สมัครทั้งหมด", k.applicants, `ใหม่ ${nf.format(k.new_applicants)} ใน ${days} วัน · ยืนยันอีเมล ${nf.format(k.verified)}`],
    ["ทำแบบทดสอบ", k.quizzes, `ใน ${days} วัน`],
    ["คำถามในแชต", k.chats, `ใน ${days} วัน · แอป AI เรียกใช้ ${nf.format(k.ai_calls)} ครั้ง`],
  ] as const : [];

  return (
    <div className="exec">
      <header className="exec-head">
        <div>
          {embedded ? <h2>ภาพรวมการรับสมัคร</h2> : <h1>แดชบอร์ดผู้บริหาร</h1>}
          <p className="muted small">ตัวเลขรวมเท่านั้น ไม่มีชื่อหรือข้อมูลติดต่อของผู้สมัคร
            {data && ` · อัปเดต ${new Date(data.generated_at).toLocaleString("th-TH")}`}</p>
          {!embedded && <Link to="/admin?tab=applications" className="btn small">จัดการใบสมัครทุกคน</Link>}
        </div>
        <div className="seg" role="tablist" aria-label="ช่วงเวลา">
          {[7, 30, 90].map((d) => (
            <button key={d} type="button" role="tab" aria-selected={d === days} onClick={() => setDays(d)}>{d} วัน</button>
          ))}
        </div>
      </header>

      {error && <ErrorBox error={error} />}
      {loading && !data && <Loading />}
      {data && (
        <>
          <section className="exec-tiles">
            {tiles.map(([label, value, sub]) => (
              <div key={label} className="card exec-tile">
                <span className="exec-label">{label}</span>
                <b className="exec-num">{nf.format(value)}</b>
                <span className="muted small">{sub}</span>
              </div>
            ))}
          </section>

          <section className="exec-grid">
            <div className="card">
              <h2>ใบสมัครรายสัปดาห์</h2>
              <Weekly rows={data.weekly} />
            </div>
            <div className="card">
              <h2>เส้นทางผู้สมัคร ({days} วัน)</h2>
              <Bars rows={data.funnel.map((f) => ({ label: f.step, value: f.count }))} />
            </div>
            <div className="card">
              <h2>ใบสมัครตามคณะ</h2>
              <Bars rows={data.by_faculty.map((f) => ({ label: f.faculty, value: f.count }))} unit=" ใบ" />
            </div>
            <div className="card">
              <h2>หลักสูตรที่สมัครมากสุด</h2>
              <Bars rows={data.top_programs.map((p) => ({ label: p.program, value: p.count }))} unit=" ใบ" />
            </div>
            <div className="card">
              <h2>สาขาที่แบบทดสอบแนะนำบ่อย ({days} วัน)</h2>
              <Bars rows={data.quiz_interest.map((p) => ({ label: p.program, value: p.count }))} unit=" ครั้ง" />
            </div>
            <div className="card">
              <h2>"สาย" ของผู้ทำแบบทดสอบ</h2>
              <Bars rows={data.quiz_types.map((t) => ({ label: t.type, value: t.count }))} unit=" คน" />
            </div>
            <div className="card">
              <h2>ใบสมัครตามรอบ</h2>
              <Bars rows={data.by_round.map((r) => ({ label: r.round, value: r.count }))} unit=" ใบ" />
            </div>
            <div className="card">
              <h2>แอป AI ที่เรียกใช้ระบบ</h2>
              <Bars rows={data.ai_platforms.map((p) => ({ label: p.platform, value: p.count }))} unit=" ครั้ง" />
            </div>
          </section>
          <p className="muted small">ถามตัวเลขเหล่านี้ผ่านแอป AI ได้ด้วยเครื่องมือ admissions_dashboard (ต้องเชื่อมบัญชีผู้บริหาร)</p>
        </>
      )}
    </div>
  );
}
