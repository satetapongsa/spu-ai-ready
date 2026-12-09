import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, ApiError, type Faculty, type SkillFit, type SkillResult, type SkillTest } from "../api";
import Radar from "../components/Radar";
import { ErrorBox, Loading } from "../components/Status";
import { useApi } from "../useApi";

const SHORT: Record<string, string> = {
  logic: "ตรรกะ", numeracy: "คำนวณ", english: "อังกฤษ", digital: "ดิจิทัล", visual: "ออกแบบ", communication: "สื่อสาร",
};

/** Pick a program to check against (optional); the list comes from the home endpoint the site already uses. */
function TargetPicker({ value, onChange }: { value: string; onChange: (slug: string) => void }) {
  const { data } = useApi<{ faculties: Faculty[] }>("/api/v1/home");
  return (
    <label className="skills-target">
      <span>อยากเรียนสาขาไหน (ไม่บังคับ)</span>
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">ยังไม่รู้ ให้ระบบแนะนำ</option>
        {data?.faculties.map((f) => (
          <optgroup key={f.slug} label={f.name_th}>
            {f.programs.filter((p) => p.is_open).map((p) => <option key={p.slug} value={p.slug}>{p.name_th}</option>)}
          </optgroup>
        ))}
      </select>
    </label>
  );
}

function FitCard({ f, headline }: { f: SkillFit; headline?: boolean }) {
  return (
    <li className={`match${headline ? " picked" : ""}`}>
      <div className="match-head">
        <div>
          <Link to={`/programs/${f.slug}`}><b>{f.name_th}</b></Link>
          <div className="muted small">{f.faculty}</div>
        </div>
        <span className="match-fit" aria-label={`พร้อม ${f.readiness}%`}>{f.readiness}<small>%</small></span>
      </div>
      <div className="bar" aria-hidden="true"><span style={{ width: `${f.readiness}%` }} /></div>
      {f.gaps.length ? (
        <ul className="small gaps">
          {f.gaps.map((g) => (
            <li key={g.skill}><b>{g.label}</b> มี {g.score} ต้องการ {g.need}: {g.tip}</li>
          ))}
        </ul>
      ) : <p className="small ok-text">ทักษะครบตามที่สาขานี้ต้องการแล้ว</p>}
      <div className="match-actions">
        <Link to={`/apply?program=${f.program_id}`} className="btn small">สมัครสาขานี้</Link>
        <Link to={`/programs/${f.slug}`} className="btn ghost small">ดูหลักสูตร</Link>
      </div>
    </li>
  );
}

function Result({ r, onRestart }: { r: SkillResult; onRestart: () => void }) {
  const focus = r.target ?? r.top[0];
  const scores = r.skills.map((s) => ({ label: s.label, short: SHORT[s.id] ?? s.label, score: s.score }));
  return (
    <>
      <section className="card result-hero">
        <p className="eyebrow">ผลประเมินทักษะ</p>
        <h1>{r.target ? <>ความพร้อมสำหรับ <span className="hl">{r.target.name_th}</span> {r.target.readiness}%</>
          : <>คุณพร้อมที่สุดสำหรับ <span className="hl">{r.top[0]?.name_th}</span></>}</h1>
        <p className="muted">ตอบถูก {r.correct} จาก {r.total} ข้อ
          {r.strengths.length ? ` · จุดแข็ง: ${r.strengths.join(" และ ")}` : ""}</p>
      </section>

      <div className="result-grid">
        <section className="card">
          {r.target && (
            <>
              <h2>สาขาที่เลือก</h2>
              <ol className="matches"><FitCard f={r.target} headline /></ol>
            </>
          )}
          <h2>สาขาที่ทักษะตอนนี้พร้อมที่สุด</h2>
          <ol className="matches">{r.top.map((f, i) => <FitCard key={f.slug} f={f} headline={!r.target && i === 0} />)}</ol>
        </section>
        <aside className="card">
          <h2>ทักษะ 6 ด้านของคุณ</h2>
          <Radar scores={scores} title="คะแนนทักษะ 6 ด้าน" target={focus ? r.skills.map((s) => focus.needs[s.id]) : undefined} />
          {focus && <p className="small muted radar-legend"><span className="key you" /> คุณ <span className="key need" /> ที่ {focus.name_th} ต้องการ</p>}
          <table className="skill-table small">
            <thead><tr><th>ทักษะ</th><th>ข้อสอบ</th><th>ให้ตัวเอง</th><th>รวม</th></tr></thead>
            <tbody>
              {r.skills.map((s) => (
                <tr key={s.id}><td>{s.label}</td><td>{s.right}/{s.asked}</td><td>{s.self ?? "-"}</td><td><b>{s.score}</b></td></tr>
              ))}
            </tbody>
          </table>
          <p className="small muted">{r.note} ระบบไม่เก็บคำตอบ</p>
          <div className="match-actions">
            <button type="button" className="btn ghost small" onClick={onRestart}>ทำใหม่</button>
            <Link to="/quiz" className="btn ghost small">ทำแบบทดสอบความสนใจ</Link>
          </div>
        </aside>
      </div>
    </>
  );
}

/** Skill check: 12 short questions with right answers, an optional self-rating, then readiness per program. */
export default function Skills() {
  const [params, setParams] = useSearchParams();
  const target = params.get("program") ?? "";
  const { data, error } = useApi<SkillTest>("/api/v1/skills/test");
  const [step, setStep] = useState(-1); // -1 intro, 0..n-1 questions, n self-rating
  const [picks, setPicks] = useState<Record<string, string>>({});
  const [rating, setRating] = useState<Record<string, number>>({});
  const [result, setResult] = useState<SkillResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ApiError | null>(null);

  if (!data) return <section className="card">{error ? <ErrorBox error={error} /> : <Loading />}</section>;
  const qs = data.questions;
  const total = qs.length;

  const restart = () => { setPicks({}); setRating({}); setResult(null); setStep(-1); setErr(null); };
  if (result) return <Result r={result} onRestart={restart} />;

  function choose(qid: string, oid: string) {
    setPicks((p) => ({ ...p, [qid]: oid }));
    window.setTimeout(() => setStep((s) => Math.min(s + 1, total)), 160);
  }

  async function finish() {
    setErr(null); setBusy(true);
    try {
      const r = await api<SkillResult>("/api/v1/skills/assess",
        { body: { answers: { picks, self_rating: rating }, program: target || null } });
      setResult(r);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) { setErr(e as ApiError); } finally { setBusy(false); }
  }

  const q = step >= 0 && step < total ? qs[step] : null;
  return (
    <section className="card quiz-page">
      <h1>ประเมินทักษะ พร้อมเรียนสาขาไหน</h1>
      <p className="muted">โจทย์สั้น 12 ข้อ วัด 6 ทักษะที่แต่ละคณะใช้ แล้วเทียบกับสิ่งที่สาขาต้องการ ใช้เวลาราว 3 นาที
        ไม่ต้องสมัครสมาชิก</p>

      {step === -1 && (
        <div className="quiz-end">
          <TargetPicker value={target} onChange={(slug) => setParams(slug ? { program: slug } : {}, { replace: true })} />
          <ul className="small muted skills-list">
            {data.skills.map((s) => <li key={s.id}>{s.label}</li>)}
          </ul>
          <button type="button" className="btn big" onClick={() => setStep(0)}>เริ่มประเมิน</button>
        </div>
      )}

      {step >= 0 && (
        <div className="quiz">
          <div className="quiz-top">
            <span className="quiz-count">{q ? <>{step + 1}<small>/{total}</small></> : "เกือบเสร็จ"}</span>
            <div className="quiz-progress" role="progressbar" aria-valuemin={1} aria-valuemax={total + 1} aria-valuenow={step + 1}
                 aria-label={`ข้อ ${step + 1} จาก ${total + 1}`}>
              {[...qs, null].map((x, i) => <span key={x?.id ?? "self"} className={i < step ? "done" : i === step ? "now" : ""} />)}
            </div>
          </div>

          {q ? (
            <>
              <p className="eyebrow">{data.skills.find((s) => s.id === q.skill)?.label}</p>
              <h2 className="quiz-title" id="qq">{q.question}</h2>
              <div className="opts" role="group" aria-labelledby="qq">
                {q.options.map((o) => (
                  <button key={o.id} type="button" className="opt" aria-pressed={picks[q.id] === o.id} onClick={() => choose(q.id, o.id)}>
                    {o.label}
                  </button>
                ))}
              </div>
            </>
          ) : (
            <div className="quiz-end">
              <h2 className="quiz-title">{data.self_rating.question}</h2>
              <div className="grade-table">
                {data.skills.map((s) => (
                  <div key={s.id} className="grade-row" role="group" aria-label={s.label}>
                    <span>{s.label}</span>
                    <div className="chips tight">
                      {[1, 2, 3, 4, 5].map((n) => (
                        <button key={n} type="button" className={`chip${rating[s.id] === n ? " on" : ""}`} aria-pressed={rating[s.id] === n}
                                onClick={() => setRating((x) => { const y = { ...x }; if (y[s.id] === n) delete y[s.id]; else y[s.id] = n; return y; })}>
                          {n}
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
              <button type="button" className="btn big" disabled={busy} onClick={() => void finish()}>ดูผลประเมิน</button>
            </div>
          )}

          {err && <ErrorBox error={err} />}
          {busy && <Loading label="กำลังประเมินทักษะ" />}

          <div className="quiz-nav">
            <button type="button" className="btn ghost small" onClick={() => setStep(step - 1)}>ย้อนกลับ</button>
            {q && !picks[q.id] && <button type="button" className="btn link" onClick={() => setStep(step + 1)}>ข้ามข้อนี้</button>}
            {q && picks[q.id] && <button type="button" className="btn ghost small" onClick={() => setStep(step + 1)}>ถัดไป</button>}
          </div>
        </div>
      )}
    </section>
  );
}
