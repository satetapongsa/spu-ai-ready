import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import type { Faculty } from "../api";
import ProgramCard from "../components/ProgramCard";
import { ErrorBox, Loading } from "../components/Status";
import { useApi } from "../useApi";

export default function Programs() {
  const { data, error, loading } = useApi<{ faculties: Faculty[] }>("/api/v1/home");
  const [q, setQ] = useState("");
  const [openOnly, setOpenOnly] = useState(false);

  // faculties with the most programs first, so the biggest choices are at the top
  const faculties = useMemo(() => {
    const term = q.trim().toLowerCase();
    const bySize = [...(data?.faculties ?? [])].sort((a, b) =>
      b.programs.length - a.programs.length || a.name_th.localeCompare(b.name_th, "th"));
    return bySize.map((f) => ({
      ...f,
      programs: f.programs.filter((p) =>
        (!openOnly || p.is_open) &&
        (!term || [p.name_th, p.name_en, f.name_th, ...p.skills].some((x) => x.toLowerCase().includes(term)))),
    })).filter((f) => f.programs.length);
  }, [data, q, openOnly]);

  return (
    <>
      <h1>หลักสูตร</h1>
      <div className="filters">
        <label htmlFor="pq" className="sr-only">กรองหลักสูตร</label>
        <input id="pq" value={q} onChange={(e) => setQ(e.target.value)} placeholder="กรองตามชื่อ คณะ หรือทักษะ" />
        <label className="check"><input type="checkbox" checked={openOnly} onChange={(e) => setOpenOnly(e.target.checked)} />
          เฉพาะที่เปิดรับ</label>
      </div>
      {loading && <Loading />}
      {error && <ErrorBox error={error} />}
      {data && !faculties.length && <p className="muted">ไม่พบหลักสูตรที่ตรงกับ "{q}"</p>}
      {faculties.map((f) => (
        <section key={f.slug} className="faculty">
          <h2><Link to={`/faculties/${f.slug}`}>{f.name_th}</Link> <span className="count">{f.programs.length} สาขา</span></h2>
          {f.summary && <p className="muted">{f.summary}</p>}
          <div className="grid">{f.programs.map((p) => <ProgramCard key={p.slug} p={p} />)}</div>
        </section>
      ))}
    </>
  );
}
