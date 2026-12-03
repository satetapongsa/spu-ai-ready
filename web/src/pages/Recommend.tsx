import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, type Recommendation } from "../api";
import { ErrorBox, Loading } from "../components/Status";

const split = (s: string) => s.split(/[,\n]/).map((x) => x.trim()).filter(Boolean).slice(0, 10);

export default function Recommend() {
  const [interests, setInterests] = useState("");
  const [skills, setSkills] = useState("");
  const [goal, setGoal] = useState("");
  const [results, setResults] = useState<Recommendation[] | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api<{ results: Recommendation[] }>("/api/v1/recommend",
        { body: { interests: split(interests), skills: split(skills), career_goal: goal.trim() } });
      setResults(r.results);
    } catch (err) {
      setError(err as ApiError);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1>ให้ระบบแนะนำสาขา</h1>
      <p className="muted">คั่นแต่ละข้อด้วยเครื่องหมายจุลภาค ไม่ต้องกรอกข้อมูลส่วนตัว</p>
      <form className="form" onSubmit={submit}>
        <label>สิ่งที่สนใจ<textarea value={interests} onChange={(e) => setInterests(e.target.value)} maxLength={600}
                                    rows={2} placeholder="เช่น เกม, หุ่นยนต์, การตลาดออนไลน์" required /></label>
        <label>ทักษะที่มี<textarea value={skills} onChange={(e) => setSkills(e.target.value)} maxLength={600}
                                   rows={2} placeholder="เช่น เขียนโปรแกรม, วาดรูป, คณิตศาสตร์" /></label>
        <label>อาชีพที่อยากเป็น (ถ้ามี)<input value={goal} onChange={(e) => setGoal(e.target.value)} maxLength={100}
                                             placeholder="เช่น นักพัฒนาเกม" /></label>
        <button className="btn" disabled={busy}>{busy ? "กำลังวิเคราะห์..." : "แนะนำสาขา"}</button>
      </form>
      {busy && <Loading label="กำลังวิเคราะห์" />}
      {error && <ErrorBox error={error} />}
      {results && (results.length ? (
        <ol className="recs">
          {results.map((r) => (
            <li key={r.slug} className="rec">
              <Link to={`/programs/${r.slug}`}><b>{r.name_th}</b></Link>
              <span className="muted"> · {r.faculty}</span>
              <div className="bar" aria-label={`ความเข้ากัน ${Math.round(r.score * 100)}%`}>
                <span style={{ width: `${Math.min(100, Math.round(r.score * 100))}%` }} />
              </div>
              <ul>{r.reasons.map((x) => <li key={x}>{x}</li>)}</ul>
            </li>
          ))}
        </ol>
      ) : <p className="panel warn">ยังหาสาขาที่ตรงไม่ได้ ลองเพิ่มความสนใจหรือทักษะให้มากขึ้น</p>)}
    </>
  );
}
