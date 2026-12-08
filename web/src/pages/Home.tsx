import { Link } from "react-router-dom";
import type { Faculty, Round } from "../api";
import Icon, { type IconName } from "../components/Icon";
import { ErrorBox, Loading } from "../components/Status";
import ProgramCard from "../components/ProgramCard";
import { ROUND_STATE, thDate } from "../format";
import { useApi } from "../useApi";

const ASK = ["ค่าเทอมวิทยาการข้อมูลเท่าไร", "มีทุนเรียนดีไหม", "ชอบวาดรูปกับเล่นเกม เรียนอะไรดี"];
const MONTHS = "ม.ค. ก.พ. มี.ค. เม.ย. พ.ค. มิ.ย. ก.ค. ส.ค. ก.ย. ต.ค. พ.ย. ธ.ค.".split(" ");
const DAYS = "อาทิตย์ จันทร์ อังคาร พุธ พฤหัสบดี ศุกร์ เสาร์".split(" ");

const SHORTCUTS: [string, string, IconName, string][] = [
  ["/quiz", "แบบทดสอบหาสาขาที่ใช่", "spark", "purple"],
  ["/chat", "ถามแชทบอท", "chat", "green"],
  ["/programs", "หลักสูตรทั้งหมด", "book", "blue"],
  ["/admissions", "รอบรับสมัคร", "calendar", "pink"],
  ["/pages/fees", "ค่าเล่าเรียน", "wallet", "teal"],
  ["/pages/scholarships", "ทุนการศึกษา", "cap", "purple"],
  ["/pages/how-to-apply", "วิธีสมัครเรียน", "user", "blue"],
  ["/connect", "ถามผ่าน ChatGPT / Claude", "plug", "amber"],
];

function today(): string {
  const d = new Date();
  return `วัน${DAYS[d.getDay()]}ที่ ${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear() + 543}`;
}

function daysUntil(iso: string): number {
  return Math.ceil((new Date(iso).getTime() - Date.now()) / 86_400_000);
}

/** how far through the application window we are, 0-100 */
function elapsed(r: Round): number {
  const a = new Date(r.open_at).getTime(), b = new Date(r.close_at).getTime();
  return b > a ? Math.round(Math.min(Math.max((Date.now() - a) / (b - a), 0), 1) * 100) : 0;
}

function RoundDate({ r }: { r: Round }) {
  const d = new Date(r.state === "upcoming" ? r.open_at : r.close_at);
  return (
    <span className={`date-badge ${r.state}`} aria-hidden="true">
      <b>{d.getDate()}</b><small>{MONTHS[d.getMonth()]}</small>
    </span>
  );
}

export default function Home() {
  const { data, error, loading } = useApi<{ faculties: Faculty[]; rounds: Round[]; source: { url: string; synced_at: string } | null }>("/api/v1/home");
  const open = data?.rounds.find((r) => r.state === "open");
  const programs = data?.faculties.reduce((n, f) => n + f.programs.filter((p) => p.is_open).length, 0) ?? 0;

  return (
    <>
      <section className="dash">
        <div className="card hero-card">
          <div className="pills">
            <span className="pill"><Icon name="clock" size={16} /> {today()}</span>
            {data?.source && (
              <a className="pill src-pill" href={data.source.url} rel="noopener"
                 title="ข้อมูลหลักสูตร ค่าเทอม และรอบรับสมัคร ดึงจากเว็บไซต์มหาวิทยาลัยอัตโนมัติ">
                ข้อมูลจาก spu.ac.th · อัปเดต {thDate(data.source.synced_at)}
              </a>
            )}
          </div>
          <h1>เรียนต่อมหาวิทยาลัยศรีปทุม ถามได้ทุกเรื่อง</h1>
          <p className="lead">ค้นหาหลักสูตร ค่าเล่าเรียน ทุน และรอบรับสมัคร ถามแชทบอท หรือให้ระบบแนะนำสาขาที่เหมาะกับคุณ</p>
          <div className="stats">
            <Link to="/programs" className="stat stat-hot">
              <span>หลักสูตรที่เปิดรับ</span>
              <b>{data ? programs : "–"}</b>
              <Icon name="cap" />
            </Link>
            <Link to="/programs" className="stat">
              <span>คณะ</span>
              <b>{data ? data.faculties.length : "–"}</b>
              <Icon name="building" />
            </Link>
          </div>
          <div className="chips">
            {ASK.map((a) => <Link key={a} className="chip" to={`/chat?q=${encodeURIComponent(a)}`}>{a}</Link>)}
          </div>
        </div>

        <div className="card next-card">
          <h2 className="card-title"><Icon name="clock" size={20} /> รอบที่เปิดรับตอนนี้</h2>
          {open ? (
            <>
              <p className="big">{open.name}</p>
              <p className="muted">ถึง {thDate(open.close_at)} (เหลือ {Math.max(daysUntil(open.close_at), 0)} วัน)</p>
              <div className="round-bar" role="img" aria-label={`ผ่านไปแล้ว ${elapsed(open)}% ของช่วงรับสมัคร`}>
                <span style={{ width: `${elapsed(open)}%` }} />
              </div>
              {open.requirements && <p className="clamp">{open.requirements}</p>}
            </>
          ) : (
            <p className="big">{data ? "ยังไม่มีรอบที่เปิดรับ" : "กำลังโหลด"}</p>
          )}
          <div className="card-actions">
            <Link to="/admissions" className="btn">ดูวิธีสมัคร</Link>
            <Link to="/quiz" className="btn ghost">ทำแบบทดสอบหาสาขาที่ใช่</Link>
          </div>
        </div>

        <div className="card sched-card">
          <h2 className="card-title"><Icon name="calendar" size={20} /> กำหนดการรับสมัคร</h2>
          <ul className="sched">
            {data?.rounds.slice(0, 4).map((r) => (
              <li key={r.id}>
                <RoundDate r={r} />
                <span>
                  <b>{r.name}</b>
                  <small className="muted">
                    {ROUND_STATE[r.state]} · {r.state === "upcoming" ? `เปิด ${thDate(r.open_at)}` : `ปิด ${thDate(r.close_at)}`}
                  </small>
                </span>
              </li>
            ))}
          </ul>
          <Link to="/admissions" className="btn ghost small">ดูทั้งหมด</Link>
        </div>
      </section>

      <section className="card">
        <div className="card-head">
          <span className="head-ico"><Icon name="star" /></span>
          <div>
            <h2>ทางลัด</h2>
            <p className="muted">เรื่องที่ผู้สมัครถามบ่อย</p>
          </div>
        </div>
        <div className="tiles">
          {SHORTCUTS.map(([to, label, icon, tint]) => (
            <Link key={to} to={to} className={`tile tint-${tint}`}>
              <span className="tile-ico"><Icon name={icon} size={28} /></span>
              <span>{label}</span>
            </Link>
          ))}
        </div>
      </section>

      {loading && <Loading />}
      {error && <ErrorBox error={error} onRetry={() => window.location.reload()} />}

      {data && (
        <section className="card">
          <div className="card-head">
            <span className="head-ico"><Icon name="book" /></span>
            <div>
              <h2>หลักสูตรที่เปิดสอน</h2>
              <p className="muted">{programs} หลักสูตร ใน {data.faculties.length} คณะ</p>
            </div>
            <Link to="/programs" className="btn ghost small head-link">ดูทั้งหมด</Link>
          </div>
          {data.faculties.map((f) => (
            <section key={f.slug} className="faculty">
              <h3><Link to={`/faculties/${f.slug}`}>{f.name_th}</Link></h3>
              <div className="grid">{f.programs.map((p) => <ProgramCard key={p.slug} p={p} />)}</div>
            </section>
          ))}
        </section>
      )}
    </>
  );
}
