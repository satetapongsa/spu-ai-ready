import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, apiForm, ApiError, type QuizQuestion, type QuizResult } from "../api";
import { useApi } from "../useApi";
import { ErrorBox, Loading } from "./Status";

/** The one-tap quiz: each answer moves on by itself; grades at the end are optional. */
export default function QuizFlow() {
  const { data, error } = useApi<{ questions: QuizQuestion[] }>("/api/v1/quiz/questions");
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const [picks, setPicks] = useState<Record<string, string>>({});
  const [grades, setGrades] = useState<Record<string, number>>({});
  const [gpax, setGpax] = useState<number | null>(null);
  const [moreGrades, setMoreGrades] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ApiError | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const file = useRef<HTMLInputElement>(null);

  if (!data) return error ? <ErrorBox error={error} /> : <Loading />;
  const qs = data.questions;
  const q = qs[step];
  const total = qs.length;

  function choose(id: string) {
    setPicks((p) => ({ ...p, [q.id]: id }));
    window.setTimeout(() => setStep((s) => Math.min(s + 1, total - 1)), 160);
  }

  function grade(subject: string, g: number) {
    setGrades((x) => {
      const y = { ...x };
      if (y[subject] === g) delete y[subject]; else y[subject] = g;
      return y;
    });
  }

  async function readTranscript(f: File | undefined) {
    if (!f) return;
    setErr(null); setNote(null); setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", f);
      const r = await apiForm<{ grades: Record<string, number>; gpax: number | null }>("/api/v1/quiz/transcript", fd);
      setGrades((x) => ({ ...x, ...r.grades }));
      if (r.gpax != null) setGpax(r.gpax);
      setNote(`อ่านเกรดได้ ${Object.keys(r.grades).length} วิชา (ระบบไม่เก็บไฟล์)`);
    } catch (e) { setErr(e as ApiError); } finally {
      setBusy(false);
      if (file.current) file.current.value = "";
    }
  }

  async function finish() {
    setErr(null); setBusy(true);
    try {
      const { level, ...rest } = picks;
      const r = await api<QuizResult>("/api/v1/quiz", { body: { answers: { picks: rest, level: level ?? null, grades, gpax } } });
      navigate(`/quiz/result/${r.assessment_id}`, { state: r });
    } catch (e) { setErr(e as ApiError); setBusy(false); }
  }

  return (
    <div className="quiz">
      <div className="quiz-top">
        <span className="quiz-count">{q.type === "grades" ? "เสร็จ" : <>{step + 1}<small>/{total - 1}</small></>}</span>
        <div className="quiz-progress" role="progressbar" aria-valuemin={1} aria-valuemax={total} aria-valuenow={step + 1}
             aria-label={`ข้อ ${step + 1} จาก ${total}`}>
          {qs.map((x, i) => <span key={x.id} className={i < step ? "done" : i === step ? "now" : ""} />)}
        </div>
      </div>

      <h2 className="quiz-title" id="qq">{q.type === "grades" ? "เสร็จแล้ว! พร้อมดูผล" : q.question}</h2>

      {q.type === "single" && (
        <div className="opts" role="group" aria-labelledby="qq">
          {q.options!.map((o) => (
            <button key={o.id} type="button" className="opt" aria-pressed={picks[q.id] === o.id} onClick={() => choose(o.id)}>
              {o.label}
            </button>
          ))}
        </div>
      )}

      {q.type === "grades" && (
        <div className="quiz-end">
          <p className="muted">อยากให้แม่นขึ้น ใส่เกรดหรืออัปโหลดใบ ปพ.1 ได้ (ไม่บังคับ)</p>
          <button type="button" className="btn big" disabled={busy} onClick={() => void finish()}>ดูสาขาที่ใช่ของฉัน</button>
          {!moreGrades ? (
            <button type="button" className="btn link" onClick={() => setMoreGrades(true)}>ใส่เกรดเพิ่ม (ไม่บังคับ)</button>
          ) : (
            <div className="grades-box">
              <label className="btn ghost small">
                อัปโหลดใบ ปพ.1 (PDF)
                <input ref={file} type="file" accept="application/pdf,.pdf" className="sr-only"
                       onChange={(e) => void readTranscript(e.target.files?.[0])} />
              </label>
              {note && <p className="small ok-text" role="status">{note}</p>}
              <div className="grade-table">
                {q.subjects!.map((s) => (
                  <div key={s.id} className="grade-row" role="group" aria-label={s.label}>
                    <span>{s.label}</span>
                    <div className="chips tight">
                      {q.scale!.map((g) => (
                        <button key={g} type="button" className={`chip${grades[s.id] === g ? " on" : ""}`}
                                aria-pressed={grades[s.id] === g} onClick={() => grade(s.id, g)}>{g}</button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {err && <ErrorBox error={err} />}
      {busy && <Loading label="กำลังหาสาขาที่ใช่" />}

      <div className="quiz-nav">
        {step > 0 && <button type="button" className="btn ghost small" onClick={() => setStep(step - 1)}>ย้อนกลับ</button>}
        {q.type === "single" && !q.required && !picks[q.id] && (
          <button type="button" className="btn link" onClick={() => setStep(step + 1)}>ข้ามข้อนี้</button>
        )}
        {q.type === "single" && picks[q.id] && step < total - 1 && (
          <button type="button" className="btn ghost small" onClick={() => setStep(step + 1)}>ถัดไป</button>
        )}
      </div>
    </div>
  );
}
