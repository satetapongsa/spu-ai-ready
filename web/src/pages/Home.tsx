import { Link } from "react-router-dom";
import type { Faculty, Round } from "../api";
import Icon, { type IconName } from "../components/Icon";
import MatchFlow from "../components/MatchFlow";
import { ErrorBox } from "../components/Status";
import { ROUND_STATE, thDate } from "../format";
import { useApi } from "../useApi";

const LINKS: [string, string, IconName][] = [
  ["/pages/fees", "ค่าเล่าเรียน", "wallet"],
  ["/pages/scholarships", "ทุนการศึกษา", "cap"],
  ["/pages/how-to-apply", "วิธีสมัครเรียน", "user"],
  ["/chat", "ถาม AI ได้ทุกเรื่อง", "chat"],
  ["/connect", "ใช้ผ่าน ChatGPT / Claude", "plug"],
];

function daysUntil(iso: string): number {
  return Math.max(Math.ceil((new Date(iso).getTime() - Date.now()) / 86_400_000), 0);
}

export default function Home() {
  const { data, error } = useApi<{ faculties: Faculty[]; rounds: Round[]; source: { url: string; synced_at: string } | null }>("/api/v1/home");
  const open = data?.rounds.find((r) => r.state === "open");
  const next = data?.rounds.find((r) => r.state === "upcoming");
  const count = data?.faculties.reduce((n, f) => n + f.programs.filter((p) => p.is_open).length, 0);

  return (
    <>
      <div className="home">
        <section className="card hero-quiz" aria-labelledby="hero-h">
          <h1 id="hero-h">ไม่รู้จะเรียนอะไรดี? <span className="hl">ตอบ 11 ข้อ</span> รู้คณะที่ใช่</h1>
          <p className="muted">แตะคำตอบที่เป็นตัวเรา แล้วลองโจทย์สั้น ๆ ราว 2 นาที ไม่ต้องสมัครสมาชิก ได้คณะที่ทั้งชอบและพร้อมเรียน
            {count ? ` จาก ${count} หลักสูตร` : ""}</p>
          <MatchFlow />
        </section>

        <aside className="home-side">
          <section className="card round-card">
            <h2 className="card-title"><Icon name="calendar" size={20} /> รับสมัครตอนนี้</h2>
            {open ? (
              <>
                <p className="big">{open.name}</p>
                <p className="muted">ปิด {thDate(open.close_at)} · เหลือ {daysUntil(open.close_at)} วัน</p>
              </>
            ) : next ? (
              <>
                <p className="big">{next.name}</p>
                <p className="muted">{ROUND_STATE[next.state]} · เปิด {thDate(next.open_at)}</p>
              </>
            ) : <p className="muted">{data ? "ยังไม่มีรอบที่เปิดรับ" : "กำลังโหลด"}</p>}
            <div className="card-actions">
              <Link to="/apply" className="btn">สมัครเรียน</Link>
              <Link to="/admissions" className="btn ghost">กำหนดการ</Link>
            </div>
          </section>

          <nav className="card quick" aria-label="เรื่องที่ถามบ่อย">
            {LINKS.map(([to, label, icon]) => (
              <Link key={to} to={to}><Icon name={icon} size={20} /><span>{label}</span><Icon name="arrow" size={16} /></Link>
            ))}
          </nav>
        </aside>
      </div>

      {error && <ErrorBox error={error} onRetry={() => window.location.reload()} />}

      {data && (
        <section className="card">
          <div className="card-head">
            <span className="head-ico"><Icon name="book" /></span>
            <div>
              <h2>หลักสูตรทั้งหมด</h2>
              <p className="muted">{count} หลักสูตร ใน {data.faculties.length} คณะ</p>
            </div>
            <Link to="/programs" className="btn ghost small head-link">ดูรายละเอียด</Link>
          </div>
          <div className="fac-grid">
            {data.faculties.filter((f) => f.programs.some((p) => p.is_open)).map((f) => (
              <section key={f.slug} className="fac">
                <h3><Link to={`/faculties/${f.slug}`}>{f.name_th}</Link></h3>
                <ul>
                  {f.programs.filter((p) => p.is_open).map((p) => (
                    <li key={p.slug}><Link to={`/programs/${p.slug}`}>{p.name_th}</Link></li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
          {data.source && (
            <p className="small muted">ข้อมูลจาก <a href={data.source.url} rel="noopener">spu.ac.th</a> อัปเดต {thDate(data.source.synced_at)}</p>
          )}
        </section>
      )}
    </>
  );
}
