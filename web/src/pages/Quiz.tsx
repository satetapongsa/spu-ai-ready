import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, apiForm, ApiError, type QuizQuestion, type QuizResult } from "../api";
import { ErrorBox, Loading } from "../components/Status";
import { useApi } from "../useApi";

interface Answers {
  level?: string; track?: string; grades: Record<string, number>; gpax?: string;
  liked: string[]; disliked: string[]; hobbies: string[];
}
type MultiKey = "liked" | "disliked" | "hobbies";

const START: Answers = { grades: {}, liked: [], disliked: [], hobbies: [] };

export default function Quiz() {
  const { data, error, loading } = useApi<{ questions: QuizQuestion[] }>("/api/v1/quiz/questions");
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const [a, setA] = useState<Answers>(START);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ApiError | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const file = useRef<HTMLInputElement>(null);

  if (loading || !data) return error ? <ErrorBox error={error} /> : <Loading />;
  const qs = data.questions;
  const q = qs[step];
  const last = step === qs.length - 1;

  const next = () => { setErr(null); setStep((s) => Math.min(s + 1, qs.length - 1)); };
  const back = () => { setErr(null); setStep((s) => Math.max(s - 1, 0)); };

  function pick(id: string) {
    setA((x) => ({ ...x, [q.id]: id }));
    if (!last) window.setTimeout(next, 180);
  }

  function toggle(key: MultiKey, id: string, max: number) {
    setA((x) => {
      const has = x[key].includes(id);
      if (!has && x[key].length >= max) return x;
      return { ...x, [key]: has ? x[key].filter((v) => v !== id) : [...x[key], id] };
    });
  }

  function grade(subject: string, g: number | null) {
    setA((x) => {
      const grades = { ...x.grades };
      if (g === null) delete grades[subject]; else grades[subject] = g;
      return { ...x, grades };
    });
  }

  async function readTranscript(f: File | undefined) {
    if (!f) return;
    setErr(null); setNote(null); setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", f);
      const r = await apiForm<{ grades: Record<string, number>; gpax: number | null }>("/api/v1/quiz/transcript", fd);
      setA((x) => ({ ...x, grades: { ...x.grades, ...r.grades }, gpax: r.gpax != null ? String(r.gpax) : x.gpax }));
      setNote(`อ่านเกรดจากไฟล์ได้ ${Object.keys(r.grades).length} กลุ่มวิชา ตรวจและแก้ได้ด้านล่าง (ระบบไม่เก็บไฟล์)`);
    } catch (e) {
      setErr(e as ApiError);
    } finally {
      setBusy(false);
      if (file.current) file.current.value = "";
    }
  }

  async function finish() {
    setErr(null); setBusy(true);
    try {
      const r = await api<QuizResult>("/api/v1/quiz", { body: { answers: {
        ...a, gpax: a.gpax?.trim() ? Number(a.gpax) : null } } });
      navigate(`/quiz/result/${r.assessment_id}`, { state: r });
    } catch (e) {
      setErr(e as ApiError);
      setBusy(false);
    }
  }

  const answered = q.type === "single" ? !!a[q.id as "level" | "track"] : true;

  return (
    <>
      <h1>แบบทดสอบหาสาขาที่ใช่</h1>
      <p className="muted">7 ข้อ ใช้เวลาประมาณ 3 นาที ไม่ต้องเข้าสู่ระบบ ไม่ถามชื่อหรือข้อมูลติดต่อ</p>
      <div className="quiz-progress" role="progressbar" aria-valuemin={1} aria-valuemax={qs.length} aria-valuenow={step + 1}
           aria-label={`ข้อ ${step + 1} จาก ${qs.length}`}>
        {qs.map((x, i) => <span key={x.id} className={i < step ? "done" : i === step ? "now" : ""} />)}
      </div>

      <section className="panel quiz-q" aria-labelledby="qq">
        <p className="muted small">ข้อ {step + 1} จาก {qs.length}{!q.required && " · ข้ามได้"}</p>
        <h2 id="qq">{q.question}</h2>

        {q.type === "single" && (
          <div className="opts">
            {q.options!.map((o) => (
              <button key={o.id} type="button" className="opt" aria-pressed={a[q.id as "level" | "track"] === o.id}
                      onClick={() => pick(o.id)}>{o.label}</button>
            ))}
          </div>
        )}

        {q.type === "multi" && (
          <>
            <p className="small muted">เลือกได้ {q.max} ข้อ (เลือกแล้ว {a[q.id as MultiKey].length})</p>
            <div className="opts">
              {q.options!.map((o) => (
                <button key={o.id} type="button" className="opt" aria-pressed={a[q.id as MultiKey].includes(o.id)}
                        onClick={() => toggle(q.id as MultiKey, o.id, q.max ?? 3)}>{o.label}</button>
              ))}
            </div>
          </>
        )}

        {q.type === "grades" && (
          <>
            <div className="upload-line">
              <label className="btn ghost small">
                อัปโหลดใบ ปพ.1 (PDF) ให้ระบบอ่านเกรด
                <input ref={file} type="file" accept="application/pdf,.pdf" className="sr-only"
                       onChange={(e) => void readTranscript(e.target.files?.[0])} />
              </label>
              <span className="small muted">หรือเลือกเกรดเองทีละวิชา</span>
            </div>
            {note && <p className="panel ok small" role="status">{note}</p>}
            <div className="grade-table">
              {q.subjects!.map((s) => (
                <div key={s.id} className="grade-row" role="group" aria-label={s.label}>
                  <span>{s.label}</span>
                  <div className="chips tight">
                    {q.scale!.map((g) => (
                      <button key={g} type="button" className={`chip${a.grades[s.id] === g ? " on" : ""}`}
                              aria-pressed={a.grades[s.id] === g} onClick={() => grade(s.id, a.grades[s.id] === g ? null : g)}>
                        {g}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </>
        )}

        {q.type === "number" && (
          <label className="form">
            <span className="sr-only">{q.question}</span>
            <input value={a.gpax ?? ""} inputMode="decimal" maxLength={4} placeholder="เช่น 3.25"
                   onChange={(e) => setA((x) => ({ ...x, gpax: e.target.value }))} />
          </label>
        )}

        {err && <ErrorBox error={err} />}
        {busy && <Loading label="กำลังประมวลผล" />}

        <div className="quiz-nav">
          {step > 0 && <button type="button" className="btn ghost" onClick={back}>ย้อนกลับ</button>}
          {!last && q.type !== "single" && <button type="button" className="btn" onClick={next}>ถัดไป</button>}
          {!last && q.type === "single" && answered && <button type="button" className="btn ghost" onClick={next}>ถัดไป</button>}
          {last && <button type="button" className="btn" disabled={busy || !a.level || !a.track} onClick={() => void finish()}>
            ดูผลว่าเหมาะกับสาขาไหน</button>}
        </div>
        {last && (!a.level || !a.track) && <p className="small muted">ต้องตอบข้อ 1 และข้อ 2 ก่อน</p>}
      </section>
    </>
  );
}
