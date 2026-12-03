import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import type { Hit } from "../api";
import { ErrorBox, Loading } from "../components/Status";
import { KIND, safeHref } from "../format";
import { useApi } from "../useApi";

function ResultLink({ h }: { h: Hit }) {
  const href = safeHref(h.url);
  if (!href) return <b>{h.title}</b>;
  return href.startsWith("/") ? <Link to={href}><b>{h.title}</b></Link> : <a href={href} rel="noopener"><b>{h.title}</b></a>;
}

export default function Search() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const kind = params.get("kind") ?? "";
  const [text, setText] = useState(q);
  useEffect(() => setText(q), [q]);
  const path = q ? `/api/v1/search?q=${encodeURIComponent(q)}${kind ? `&kind=${kind}` : ""}` : null;
  const { data, error, loading } = useApi<{ results: Hit[] }>(path);

  function submit(e: FormEvent) {
    e.preventDefault();
    const next = new URLSearchParams();
    if (text.trim()) next.set("q", text.trim());
    if (kind) next.set("kind", kind);
    setParams(next);
  }

  return (
    <>
      <h1>ค้นหาข้อมูลมหาวิทยาลัย</h1>
      <p className="muted">ใช้ตัวค้นหาเดียวกับ tool <code>search_spu_info</code> ที่ AI เรียกผ่าน MCP</p>
      <form className="search-bar" onSubmit={submit} role="search">
        <label htmlFor="sq" className="sr-only">คำค้นหา</label>
        <input id="sq" value={text} onChange={(e) => setText(e.target.value)} maxLength={200}
               placeholder="เช่น ทุนเรียนดี, ค่าเทอม data science" />
        <button className="btn">ค้นหา</button>
      </form>
      <div className="chips" role="group" aria-label="ประเภท">
        {[["", "ทั้งหมด"], ["program", "หลักสูตร"], ["page", "ข้อมูลมหาวิทยาลัย"], ["web", "หน้าเว็บ"]].map(([k, label]) => (
          <button key={k} type="button" className={kind === k ? "chip on" : "chip"} aria-pressed={kind === k}
                  onClick={() => { const n = new URLSearchParams(params); if (k) n.set("kind", k); else n.delete("kind"); setParams(n); }}>
            {label}
          </button>
        ))}
      </div>
      {loading && <Loading label="กำลังค้นหา" />}
      {error && <ErrorBox error={error} />}
      {data && q && (data.results.length ? (
        <ol className="hits">
          {data.results.map((h) => (
            <li key={h.url} className="hit">
              <ResultLink h={h} />
              <p>{h.text}</p>
              <span className="src">{KIND[h.kind] ?? h.kind} · คะแนน {h.score}</span>
            </li>
          ))}
        </ol>
      ) : (
        <div className="panel warn">
          <p>ยังไม่พบข้อมูลที่ตรงกับ "{q}" ลองใช้คำอื่น หรือ <Link to={`/chat?q=${encodeURIComponent(q)}`}>ถามแชทบอท</Link></p>
        </div>
      ))}
    </>
  );
}
