import { Link } from "react-router-dom";
import type { Round } from "../api";
import { ErrorBox, Loading } from "../components/Status";
import { ROUND_STATE, thDate } from "../format";
import { useApi } from "../useApi";

export default function Admissions() {
  const { data, error, loading } = useApi<{ rounds: Round[]; pages: { title: string; url: string }[] }>(
    "/api/v1/admissions");
  return (
    <>
      <h1>รับสมัคร</h1>
      <p className="muted">กำหนดการ TCAS70 ปีการศึกษา 2570 จาก{" "}
        <a href="https://www.spu.ac.th/tcas/" rel="noopener">เว็บไซต์มหาวิทยาลัย</a></p>
      {loading && <Loading />}
      {error && <ErrorBox error={error} />}
      {data && (
        <>
          <div className="rounds-list">
            {data.rounds.map((r) => (
              <section key={r.id} className={`card round ${r.state}`}>
                <h2>{r.name} <span className={`tag ${r.state}`}>{ROUND_STATE[r.state]}</span></h2>
                <p className="muted">{thDate(r.open_at)} - {thDate(r.close_at)}</p>
                <p className="pre">{r.requirements}</p>
              </section>
            ))}
          </div>
          <h2>ข้อมูลที่ควรรู้</h2>
          <ul className="links">
            {data.pages.map((p) => <li key={p.url}><Link to={p.url}>{p.title}</Link></li>)}
          </ul>
          <p><Link className="btn" to="/me#apply">เริ่มสมัครเรียน</Link></p>
        </>
      )}
    </>
  );
}
