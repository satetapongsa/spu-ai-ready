import { Link, useParams } from "react-router-dom";
import type { Program, Round } from "../api";
import { ErrorBox, Loading } from "../components/Status";
import { baht, ROUND_STATE, safeHref, thDate } from "../format";
import { useApi } from "../useApi";

interface Related { slug: string; name_th: string; name_en: string; summary: string }
interface Faq { q: string; a: string }
interface Provenance {
  academic_year: string; data_status: string; synced_at: string | null; updated_at: string | null; fresh: boolean;
  source_urls: string[];
}

export default function ProgramDetail() {
  const { slug = "" } = useParams();
  const { data, error, loading } = useApi<{ program: Program & { faculty_slug: string }; rounds: Round[]; related: Related[]; faq?: Faq[]; provenance?: Provenance }>(
    `/api/v1/programs/${encodeURIComponent(slug)}`);
  if (loading) return <Loading />;
  if (error || !data) return <ErrorBox error={error ?? "ไม่พบหลักสูตร"} />;
  const p = data.program;
  return (
    <article className="detail">
      <nav className="crumb" aria-label="เส้นทาง">
        <Link to="/programs">หลักสูตร</Link> / <Link to={`/faculties/${p.faculty_slug}`}>{p.faculty}</Link>
      </nav>
      <h1>{p.name_th}</h1>
      <p className="muted">{p.name_en} · {p.degree}</p>
      <dl className="facts">
        <div><dt>ระยะเวลา</dt><dd>{p.years} ปี</dd></div>
        <div><dt>ค่าเล่าเรียนเฉลี่ยต่อภาค</dt><dd>{p.tuition_per_term_thb ? `${baht(p.tuition_per_term_thb)} บาท` : "สอบถามมหาวิทยาลัย"}</dd></div>
        <div><dt>สถานะ</dt><dd>{p.is_open ? "เปิดรับสมัคร" : "ปิดรับ"}</dd></div>
      </dl>
      <p>{p.summary}</p>
      <h2>ทักษะที่ได้</h2>
      <ul className="tags">{p.skills.map((s) => <li key={s} className="tag">{s}</li>)}</ul>
      <h2>อาชีพหลังจบ</h2>
      <p>{p.careers}</p>
      <h2>รอบรับสมัคร</h2>
      <ul className="rounds">
        {data.rounds.map((r) => (
          <li key={r.id}><b>{r.name}</b> {thDate(r.open_at)} - {thDate(r.close_at)}
            <span className={`tag ${r.state}`}>{ROUND_STATE[r.state]}</span></li>
        ))}
      </ul>
      <div className="actions">
        {p.is_open && <Link className="btn" to="/me#apply">สมัครหลักสูตรนี้</Link>}
        <Link className="btn ghost" to={`/quiz?program=${encodeURIComponent(p.slug)}`}>เช็คว่าเข้ากับเราไหม</Link>
        <Link className="btn ghost" to={`/chat?q=${encodeURIComponent(`เล่าเรื่องหลักสูตร${p.name_th}`)}`}>ถามแชทบอทเพิ่ม</Link>
      </div>
      {data.faq && data.faq.length > 0 && (
        <section aria-labelledby="faq-h" className="faq">
          <h2 id="faq-h">คำถามที่พบบ่อย</h2>
          {data.faq.map((f) => (
            <details key={f.q}><summary>{f.q}</summary><p>{f.a}</p></details>
          ))}
        </section>
      )}
      {data.related.length > 0 && (
        <section aria-labelledby="related-h">
          <h2 id="related-h">หลักสูตรอื่นใน{p.faculty}</h2>
          <ul className="related">
            {data.related.map((r) => (
              <li key={r.slug}><Link to={`/programs/${r.slug}`}>{r.name_th}</Link> <span className="muted">{r.name_en}</span></li>
            ))}
          </ul>
        </section>
      )}
      {data.provenance && <Sources pv={data.provenance} />}
    </article>
  );
}

// the same source block the pre-rendered page carries: academic year, last update and the official pages
function Sources({ pv }: { pv: Provenance }) {
  const links = pv.source_urls.map((u) => safeHref(u)).filter((u): u is string => u !== null && !u.includes("/programs/"));
  return (
    <section aria-labelledby="src-h" className="sources">
      <h2 id="src-h">ข้อมูลและแหล่งที่มา</h2>
      <p className="muted small">
        ปีการศึกษา {pv.academic_year}
        {pv.synced_at && <> · ตรวจกับเว็บไซต์ทางการล่าสุด {thDate(pv.synced_at)}</>}
        {pv.updated_at && <> · ข้อมูลหลักสูตรเปลี่ยนล่าสุด {thDate(pv.updated_at)}</>}
        {pv.data_status === "sample" && <> · ข้อมูลตัวอย่าง ยังไม่ใช่ข้อมูลทางการ</>}
        {pv.data_status !== "sample" && !pv.fresh && <> · ข้อมูลอาจไม่เป็นปัจจุบัน</>}
      </p>
      <ul className="muted small">{links.map((u) => <li key={u}><a href={u} rel="noopener">{u}</a></li>)}</ul>
    </section>
  );
}
