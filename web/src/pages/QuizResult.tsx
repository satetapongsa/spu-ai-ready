import { Link, useLocation, useParams } from "react-router-dom";
import { type Match, type QuizResult as Result } from "../api";
import Radar from "../components/Radar";
import { ErrorBox, Loading } from "../components/Status";
import { useSession } from "../session";
import { useApi } from "../useApi";

function MatchCard({ m, rank, applyTo }: { m: Match; rank: number; applyTo: string }) {
  return (
    <li className="match">
      <div className="match-head">
        <span className="match-rank" aria-label={`อันดับ ${rank}`}>{rank}</span>
        <div>
          <Link to={`/programs/${m.slug}`}><b>{m.name_th}</b></Link>
          <div className="muted small">{m.faculty}</div>
        </div>
        <span className="match-fit">{m.fit}<small>%</small></span>
      </div>
      <div className="bar" aria-hidden="true"><span style={{ width: `${m.fit}%` }} /></div>
      <ul className="small">{m.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
      <div className="match-actions">
        <Link to={`/programs/${m.slug}`} className="btn ghost small">ดูหลักสูตร</Link>
        <Link to={applyTo} className="btn small">สนใจสมัครเลย</Link>
      </div>
    </li>
  );
}

export default function QuizResult() {
  const { id = "" } = useParams();
  const state = useLocation().state as Result | null;
  const fresh = state?.assessment_id === id ? state : null;
  const { data, error, loading } = useApi<Result>(fresh ? null : `/api/v1/quiz/result/${encodeURIComponent(id)}`);
  const session = useSession();
  const r = fresh ?? data;
  if (!r) return loading || !error ? <Loading /> : <ErrorBox error={error} />;

  const apply = (m: Match) => {
    const target = `/me?program=${m.program_id}#apply`;
    return session.user ? target : `/login?next=${encodeURIComponent(target)}`;
  };

  return (
    <>
      <h1>ผลแบบทดสอบ: สาขาที่เหมาะกับคุณ</h1>
      <p className="lead">{r.summary}</p>
      <div className="result-grid">
        <section className="panel">
          <h2>คะแนนรายด้าน</h2>
          <Radar scores={r.scores} />
        </section>
        <section>
          <h2>3 สาขาที่เหมาะที่สุด</h2>
          <ol className="matches">{r.top.map((m, i) => <MatchCard key={m.slug} m={m} rank={i + 1} applyTo={apply(m)} />)}</ol>
          {!!r.also.length && (
            <p className="small">ลองดูด้วย:{" "}
              {r.also.map((m, i) => <span key={m.slug}>{i > 0 && ", "}<Link to={`/programs/${m.slug}`}>{m.name_th}</Link></span>)}
            </p>
          )}
        </section>
      </div>
      <section className="panel cta-apply">
        <h2>สนใจสมัครเลยไหม</h2>
        <p>เข้าสู่ระบบ ยินยอม PDPA เลือกหลักสูตรและรอบ แนบเอกสาร 4 อย่าง แล้วยืนยันส่ง หรือคุยกับ AI ที่เชื่อม MCP ให้พาสมัครในแชต</p>
        <div className="match-actions">
          <Link to={r.top[0] ? apply(r.top[0]) : "/me#apply"} className="btn">สมัคร{r.top[0] ? ` ${r.top[0].name_th}` : ""}</Link>
          <Link to="/connect" className="btn ghost">สมัครผ่าน Claude / ChatGPT</Link>
          <Link to="/quiz" className="btn ghost">ทำแบบทดสอบใหม่</Link>
        </div>
        <p className="small muted">ลิงก์ผลนี้แชร์ได้ ผลไม่มีชื่อหรือข้อมูลติดต่อของคุณ</p>
      </section>
    </>
  );
}
