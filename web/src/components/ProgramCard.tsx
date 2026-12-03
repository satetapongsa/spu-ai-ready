import { Link } from "react-router-dom";
import type { Program } from "../api";
import { baht } from "../format";

export default function ProgramCard({ p }: { p: Program }) {
  return (
    <Link to={`/programs/${p.slug}`} className="pcard">
      <span className="pcard-name">{p.name_th}</span>
      <span className="pcard-en">{p.name_en}</span>
      <span className="pcard-meta">
        {p.years} ปี · {baht(p.tuition_per_term_thb)} บาท/ภาค
        {!p.is_open && <em className="tag grey">ปิดรับ</em>}
      </span>
    </Link>
  );
}
