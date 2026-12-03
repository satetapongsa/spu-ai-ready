import { Link, useParams } from "react-router-dom";
import type { Program } from "../api";
import ProgramCard from "../components/ProgramCard";
import { ErrorBox, Loading } from "../components/Status";
import { useApi } from "../useApi";

interface FacultyDetail { slug: string; name_th: string; name_en: string; summary: string; programs: Program[] }

export default function Faculty() {
  const { slug = "" } = useParams();
  const { data, error, loading } = useApi<FacultyDetail>(`/api/v1/faculties/${encodeURIComponent(slug)}`);
  if (loading) return <Loading />;
  if (error || !data) return <ErrorBox error={error ?? "ไม่พบคณะนี้"} />;
  return (
    <>
      <nav className="crumb" aria-label="เส้นทาง"><Link to="/programs">หลักสูตร</Link> / {data.name_th}</nav>
      <h1>{data.name_th}</h1>
      <p className="muted">{data.name_en}</p>
      {data.summary && <p className="lead">{data.summary}</p>}
      <h2>หลักสูตรที่เปิดสอน</h2>
      {data.programs.length
        ? <div className="grid">{data.programs.map((p) => <ProgramCard key={p.slug} p={p} />)}</div>
        : <p className="muted">ตอนนี้ยังไม่มีหลักสูตรที่เปิดรับในคณะนี้</p>}
    </>
  );
}
