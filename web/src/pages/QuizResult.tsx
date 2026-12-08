import { useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { type Match, type QuizResult as Result } from "../api";
import ApplyFlow from "../components/ApplyFlow";
import Radar from "../components/Radar";
import { ErrorBox, Loading } from "../components/Status";
import { useApi } from "../useApi";

function MatchCard({ m, rank, picked, onApply }: { m: Match; rank: number; picked: boolean; onApply: () => void }) {
  return (
    <li className={`match${picked ? " picked" : ""}`}>
      <div className="match-head">
        <span className="match-rank" aria-label={`อันดับ ${rank}`}>{rank}</span>
        <div>
          <Link to={`/programs/${m.slug}`}><b>{m.name_th}</b></Link>
          <div className="muted small">{m.faculty}</div>
        </div>
        <span className="match-fit" aria-label={`เข้ากัน ${m.fit}%`}>{m.fit}<small>%</small></span>
      </div>
      <div className="bar" aria-hidden="true"><span style={{ width: `${m.fit}%` }} /></div>
      <ul className="small">{m.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
      <div className="match-actions">
        <button type="button" className="btn small" onClick={onApply}>สมัครสาขานี้</button>
        <Link to={`/programs/${m.slug}`} className="btn ghost small">ดูหลักสูตร</Link>
      </div>
    </li>
  );
}

export default function QuizResult() {
  const { id = "" } = useParams();
  const state = useLocation().state as Result | null;
  const fresh = state?.assessment_id === id ? state : null;
  const { data, error, loading } = useApi<Result>(fresh ? null : `/api/v1/quiz/result/${encodeURIComponent(id)}`);
  const [program, setProgram] = useState<number | undefined>();
  const r = fresh ?? data;
  if (!r) return loading || !error ? <Loading /> : <ErrorBox error={error} />;

  const apply = (m: Match) => {
    setProgram(m.program_id);
    window.setTimeout(() => { document.getElementById("apply")?.scrollIntoView({ behavior: "smooth" }); }, 50);
  };

  return (
    <>
      <section className="card result-hero">
        <p className="eyebrow">ผลของคุณ</p>
        <h1>{r.top[0] ? <>สาขาที่ใช่ที่สุดคือ <span className="hl">{r.top[0].name_th}</span></> : "ผลแบบทดสอบ"}</h1>
        {!!r.interests?.length && (
          <div className="chips" aria-label="ความสนใจเด่นของคุณ">
            {r.interests.map((x) => <span key={x} className="chip on">{x}</span>)}
          </div>
        )}
      </section>

      <div className="result-grid">
        <section className="card">
          <h2>อันดับสาขาที่เหมาะกับคุณ</h2>
          <ol className="matches">
            {r.top.map((m, i) => <MatchCard key={m.slug} m={m} rank={i + 1} picked={program === m.program_id} onApply={() => apply(m)} />)}
          </ol>
          {!!r.also.length && (
            <>
              <h3>ใกล้เคียงด้วย</h3>
              <ul className="also">
                {r.also.map((m) => (
                  <li key={m.slug}>
                    <Link to={`/programs/${m.slug}`}>{m.name_th}</Link> <span className="muted small">{m.fit}%</span>
                    <button type="button" className="btn link small" onClick={() => apply(m)}>สมัคร</button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
        <aside className="card">
          <h2>ภาพรวมความถนัด</h2>
          <Radar scores={r.scores} />
          <p className="small muted">{r.summary}</p>
          <div className="match-actions">
            <Link to="/" className="btn ghost small">ทำใหม่</Link>
            <Link to="/chat" className="btn ghost small">ถาม AI ต่อ</Link>
          </div>
          <p className="small muted">ลิงก์นี้แชร์ได้ ไม่มีชื่อหรือข้อมูลติดต่อของคุณ</p>
        </aside>
      </div>

      <section className="card" id="apply">
        <h2>สนใจสมัครเลยไหม</h2>
        <p className="muted">กรอกฟอร์มเดียว ได้ทั้งบัญชีและใบสมัคร ใช้เวลาไม่ถึง 2 นาที</p>
        <ApplyFlow programId={program ?? r.top[0]?.program_id} />
      </section>
    </>
  );
}
