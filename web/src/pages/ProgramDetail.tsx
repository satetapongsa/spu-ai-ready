import { Link, useParams } from "react-router-dom";
import type { Program, Round } from "../api";
import { ErrorBox, Loading } from "../components/Status";
import { baht, ROUND_STATE, thDate } from "../format";
import { useApi } from "../useApi";

export default function ProgramDetail() {
  const { slug = "" } = useParams();
  const { data, error, loading } = useApi<{ program: Program; rounds: Round[] }>(
    `/api/v1/programs/${encodeURIComponent(slug)}`);
  if (loading) return <Loading />;
  if (error || !data) return <ErrorBox error={error ?? "ไม่พบหลักสูตร"} />;
  const p = data.program;
  return (
    <article className="detail">
      <p className="crumb"><Link to="/programs">หลักสูตร</Link> / {p.faculty}</p>
      <h1>{p.name_th}</h1>
      <p className="muted">{p.name_en} · {p.degree}</p>
      <dl className="facts">
        <div><dt>ระยะเวลา</dt><dd>{p.years} ปี</dd></div>
        <div><dt>ค่าเล่าเรียนประมาณ</dt><dd>{baht(p.tuition_per_term_thb)} บาท/ภาค</dd></div>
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
        <Link className="btn ghost" to={`/chat?q=${encodeURIComponent(`เล่าเรื่องหลักสูตร${p.name_th}`)}`}>ถามแชทบอทเพิ่ม</Link>
      </div>
    </article>
  );
}
