import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { api, ApiError, type MatchFit, type MatchQuestion, type MatchResult } from "../api";
import { useApi } from "../useApi";
import { ErrorBox, Loading } from "./Status";

const SHORT: Record<string, string> = {
  logic: "ตรรกะ", numeracy: "คำนวณ", english: "อังกฤษ", digital: "ดิจิทัล", visual: "ออกแบบ", communication: "สื่อสาร",
};

function Meter({ label, value }: { label: string; value: number }) {
  return (
    <div className="meter">
      <span>{label}</span>
      <div className="bar" aria-hidden="true"><span style={{ width: `${value}%` }} /></div>
      <b>{value}%</b>
    </div>
  );
}

function FitCard({ f, rank }: { f: MatchFit; rank?: number }) {
  return (
    <li className={`match${rank === 1 ? " picked" : ""}`}>
      <div className="match-head">
        {rank ? <span className="match-rank">{rank}</span> : <span />}
        <div>
          <Link to={`/programs/${f.slug}`}><b>{f.name_th}</b></Link>
          <div className="muted small">{f.faculty}</div>
        </div>
        <span className="match-fit" aria-label={`เข้ากัน ${f.match}%`}>{f.match}<small>%</small></span>
      </div>
      <Meter label="ใจชอบ" value={f.like} />
      <Meter label="พร้อมเรียน" value={f.ready} />
      {f.reasons.length > 0 && <p className="small">เพราะคุณชอบ{f.reasons.join(" และ")}</p>}
      {f.gaps[0] && <p className="small muted">ฝึกเพิ่มนิดนึง: <b>{f.gaps[0].label}</b> {f.gaps[0].tip}</p>}
      <div className="match-actions">
        <Link to={`/apply?program=${f.program_id}`} className="btn small">สมัครสาขานี้</Link>
        <Link to={`/programs/${f.slug}`} className="btn ghost small">ดูหลักสูตร</Link>
      </div>
    </li>
  );
}

export function MatchResultView({ r, onRestart }: { r: MatchResult; onRestart: () => void }) {
  return (
    <div className="match-result">
      <section className="card result-hero">
        <p className="eyebrow">ผลของคุณ</p>
        <h1>คุณคือ <span className="hl">{r.type.name}</span></h1>
        <p>{r.type.about}</p>
        {r.likes.length > 0 && (
          <ul className="tags">{r.likes.map((x) => <li key={x} className="tag">{x}</li>)}</ul>
        )}
      </section>

      <div className="result-grid">
        <section className="card">
          {r.target && (
            <>
              <h2>สาขาที่คุณเลือกไว้</h2>
              <ol className="matches"><FitCard f={r.target} /></ol>
            </>
          )}
          <h2>คณะที่ใช่สำหรับคุณ</h2>
          <ol className="matches">{r.top.map((f, i) => <FitCard key={f.slug} f={f} rank={i + 1} />)}</ol>
        </section>
        <aside className="card">
          <h2>ทักษะตอนนี้</h2>
          <p className="muted small">ตอบโจทย์ถูก {r.correct} จาก {r.total} ข้อ</p>
          <div className="skill-meters">
            {r.skills.map((s) => <Meter key={s.id} label={SHORT[s.id] ?? s.label} value={s.score} />)}
          </div>
          <p className="small muted">{r.note}</p>
          <div className="match-actions">
            <button type="button" className="btn ghost small" onClick={onRestart}>ทำใหม่</button>
            <Link to="/chat" className="btn ghost small">ถาม AI ต่อ</Link>
          </div>
        </aside>
      </div>
    </div>
  );
}

/**
 * One short quiz: 5 "what do you like" taps, then 6 quick challenges (one per skill), then the result.
 * Each tap moves on by itself; the last one opens the result on /quiz (passed in the navigation state).
 */
export default function MatchFlow() {
  const { data, error } = useApi<{ questions: MatchQuestion[]; parts: Record<string, string> }>("/api/v1/match/questions");
  const navigate = useNavigate();
  const location = useLocation();
  const [params] = useSearchParams();
  const target = params.get("program") || null;
  const [step, setStep] = useState(0);
  const [picks, setPicks] = useState<Record<string, string>>({});
  const result = (location.state as { match?: MatchResult } | null)?.match ?? null;
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ApiError | null>(null);

  // a shared result link (/quiz?code=1B2A3C...), e.g. from an AI chat: show that result straight away
  const code = params.get("code");
  const opened = useRef(false);
  useEffect(() => {
    if (!code || result || opened.current) return;
    opened.current = true;
    setBusy(true);
    api<MatchResult>("/api/v1/match", { body: { answers: { code }, program: target } })
      .then((r) => { navigate("/quiz", { replace: true, state: { match: r } }); })
      .catch((e) => { setErr(e as ApiError); })
      .finally(() => { setBusy(false); });
  }, [code, result, target, navigate]);

  const restart = () => navigate(`/quiz${target ? `?program=${encodeURIComponent(target)}` : ""}`,
    { replace: true, state: null });
  if (result) return <MatchResultView r={result} onRestart={restart} />;
  if (code && busy) return <Loading label="กำลังเปิดผลแบบทดสอบ" />;
  if (!data) return error ? <ErrorBox error={error} /> : <Loading />;

  const qs = data.questions;
  const total = qs.length;
  const q = qs[Math.min(step, total - 1)];
  const firstSkill = qs.findIndex((x) => x.part === "skill");

  async function finish(all: Record<string, string>) {
    setErr(null); setBusy(true);
    try {
      const r = await api<MatchResult>("/api/v1/match", { body: { answers: { picks: all }, program: target } });
      navigate(`/quiz${target ? `?program=${encodeURIComponent(target)}` : ""}`, { state: { match: r } });
      window.scrollTo({ top: 0 });
    } catch (e) { setErr(e as ApiError); } finally { setBusy(false); }
  }

  function answer(oid: string | null) {
    const next = { ...picks };
    if (oid) next[q.id] = oid; else delete next[q.id];
    setPicks(next);
    if (step >= total - 1) { void finish(next); return; }
    window.setTimeout(() => setStep((s) => Math.min(s + 1, total - 1)), 160);
  }

  return (
    <div className="quiz">
      <div className="quiz-top">
        <span className="quiz-count">{step + 1}<small>/{total}</small></span>
        <div className="quiz-progress" role="progressbar" aria-valuemin={1} aria-valuemax={total} aria-valuenow={step + 1}
             aria-label={`ข้อ ${step + 1} จาก ${total}`}>
          {qs.map((x, i) => <span key={x.id} className={i < step ? "done" : i === step ? "now" : ""} />)}
        </div>
      </div>

      <p className={`quiz-part ${q.part}`}>
        {q.part === "vibe" ? data.parts.vibe : `${data.parts.skill} · ${q.skill_label}`}
      </p>
      {step === firstSkill && <p className="small muted">ครึ่งทางแล้ว! ต่อไปเป็นโจทย์สั้น ๆ ผิดได้ ไม่ต้องเครียด</p>}
      <h2 className="quiz-title" id="mq">{q.question}</h2>
      <div className="opts" role="group" aria-labelledby="mq">
        {q.options.map((o) => (
          <button key={o.id} type="button" className="opt" aria-pressed={picks[q.id] === o.id} disabled={busy}
                  onClick={() => answer(o.id)}>
            {o.label}
          </button>
        ))}
      </div>

      {err && <ErrorBox error={err} />}
      {busy && <Loading label="กำลังหาคณะที่ใช่" />}

      <div className="quiz-nav">
        {step > 0 && <button type="button" className="btn ghost small" disabled={busy} onClick={() => setStep(step - 1)}>ย้อนกลับ</button>}
        {q.part === "skill" && (
          <button type="button" className="btn link" disabled={busy} onClick={() => answer(null)}>ไม่แน่ใจ ข้ามข้อนี้</button>
        )}
      </div>
    </div>
  );
}
