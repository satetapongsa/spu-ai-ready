import { useParams } from "react-router-dom";
import { ErrorBox, Loading } from "../components/Status";
import { safeHref, thDate } from "../format";
import { useApi } from "../useApi";

// fee lines written by the spu.ac.th sync: "<program>: เทอม 1 38,000 บาท, เทอม 2 47,300 บาท, ตลอดหลักสูตรประมาณ 412,400 บาท"
const FEE = /^(.+?): เทอม 1 ([\d,]+) บาท, เทอม 2 ([\d,]+) บาท(?:, ตลอดหลักสูตรประมาณ ([\d,]+) บาท)?$/;
const SOURCE = /^ที่มา:?\s*(https?:\/\/\S+)$/;

function Body({ content }: { content: string }) {
  const lines = content.split("\n");
  const fees = lines.map((l) => FEE.exec(l)).filter((m): m is RegExpExecArray => m !== null);
  const rest = lines.filter((l) => !FEE.test(l) && !SOURCE.test(l));
  const src = lines.map((l) => SOURCE.exec(l)?.[1]).find(Boolean);
  const href = src ? safeHref(src) : null;
  return (
    <>
      {rest.length > 0 && <div className="pre">{rest.join("\n")}</div>}
      {fees.length > 0 && (
        <div className="table-wrap card fee-table">
          <table>
            <thead><tr><th scope="col">สาขาวิชา</th><th scope="col">ปี 1 เทอม 1</th><th scope="col">ปี 1 เทอม 2</th>
              <th scope="col">ตลอดหลักสูตร (ประมาณ)</th></tr></thead>
            <tbody>
              {fees.map(([, name, t1, t2, total]) => (
                <tr key={name}><th scope="row">{name}</th><td>{t1}</td><td>{t2}</td><td>{total ?? "–"}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {href && <p className="muted small">ที่มา: <a href={href} rel="noopener">{href}</a></p>}
    </>
  );
}

export default function InfoPage() {
  const { slug = "" } = useParams();
  const { data, error, loading } = useApi<{ title: string; content: string; updated_at: string }>(
    `/api/v1/pages/${encodeURIComponent(slug)}`);
  if (loading) return <Loading />;
  if (error || !data) return <ErrorBox error={error ?? "ไม่พบหน้านี้"} />;
  return (
    <article className="detail">
      <h1>{data.title}</h1>
      <p className="muted">ปรับปรุงล่าสุด {thDate(data.updated_at)}</p>
      <Body content={data.content} />
    </article>
  );
}
