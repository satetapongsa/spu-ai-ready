import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import type { Faculty, Round } from "../api";
import { ErrorBox, Loading } from "../components/Status";
import ProgramCard from "../components/ProgramCard";
import { ROUND_STATE, thDate } from "../format";
import { useApi } from "../useApi";

const ASK = ["ค่าเทอมวิทยาการข้อมูลเท่าไร", "มีทุนเรียนดีไหม", "ชอบวาดรูปกับเล่นเกม เรียนอะไรดี"];

export default function Home() {
  const { data, error, loading } = useApi<{ faculties: Faculty[]; rounds: Round[]; source: { url: string; synced_at: string } | null }>("/api/v1/home");
  const [q, setQ] = useState("");
  const navigate = useNavigate();
  const open = data?.rounds.find((r) => r.state === "open");

  function submit(e: FormEvent) {
    e.preventDefault();
    if (q.trim()) navigate(`/search?q=${encodeURIComponent(q.trim())}`);
  }

  return (
    <>
      <section className="hero">
        <h1>เรียนต่อมหาวิทยาลัยศรีปทุม ถามได้ทุกเรื่อง</h1>
        <p className="lead">SPU AI Ready ช่วยค้นหาหลักสูตร ค่าเล่าเรียน ทุน และรอบรับสมัคร ถามแชทบอท หรือให้ระบบแนะนำสาขาที่เหมาะกับคุณ</p>
        <form className="search-bar" onSubmit={submit} role="search">
          <label htmlFor="hq" className="sr-only">ค้นหา</label>
          <input id="hq" value={q} onChange={(e) => setQ(e.target.value)} maxLength={200}
                 placeholder="เช่น ค่าเทอมวิศวกรรมคอมพิวเตอร์ ทุนเรียนดี" />
          <button className="btn">ค้นหา</button>
        </form>
        {data?.source && (
          <p className="muted small">
            ข้อมูลหลักสูตร ค่าเทอม และรอบรับสมัคร ดึงจาก <a href={data.source.url} rel="noopener">www.spu.ac.th</a>{" "}
            อัปเดตล่าสุด {thDate(data.source.synced_at)}
          </p>
        )}
        <div className="chips">
          {ASK.map((a) => <Link key={a} className="chip" to={`/chat?q=${encodeURIComponent(a)}`}>{a}</Link>)}
        </div>
      </section>

      {loading && <Loading />}
      {error && <ErrorBox error={error} onRetry={() => window.location.reload()} />}

      {data && (
        <>
          <section className={open ? "round-strip open" : "round-strip"}>
            {open ? (
              <>
                <b>{open.name} เปิดรับสมัครแล้ว</b>
                <span>ถึง {thDate(open.close_at)}</span>
                <Link to="/admissions" className="btn small">ดูรายละเอียดการสมัคร</Link>
              </>
            ) : (
              <>
                <b>ยังไม่มีรอบที่เปิดรับ</b>
                <span>{data.rounds.map((r) => `${r.name}: ${ROUND_STATE[r.state]}`).join(" / ")}</span>
              </>
            )}
          </section>

          <section className="split">
            <Link to="/recommend" className="feature">
              <b>ยังไม่รู้จะเรียนอะไร</b>
              <span>บอกสิ่งที่ชอบและถนัด ระบบแนะนำสาขาที่เข้ากันพร้อมเหตุผล</span>
            </Link>
            <Link to="/chat" className="feature">
              <b>ถามแชทบอท</b>
              <span>ตอบจากข้อมูลในระบบ พร้อมลิงก์แหล่งที่มาทุกคำตอบ</span>
            </Link>
            <Link to="/connect" className="feature">
              <b>ถามผ่าน ChatGPT หรือ Claude</b>
              <span>ใช้แอป AI ที่คุณมีอยู่ ถามเรื่องเรียนต่อและเริ่มใบสมัครได้จากหน้าแชท</span>
            </Link>
          </section>

          <h2>หลักสูตรที่เปิดสอน</h2>
          {data.faculties.map((f) => (
            <section key={f.slug} className="faculty">
              <h3>{f.name_th}</h3>
              <div className="grid">{f.programs.map((p) => <ProgramCard key={p.slug} p={p} />)}</div>
            </section>
          ))}
        </>
      )}
    </>
  );
}
