import { useParams } from "react-router-dom";
import { CARD_PAGES } from "../components/InfoCards";
import { ErrorBox, Loading } from "../components/Status";
import { safeHref, thDate } from "../format";
import { useApi } from "../useApi";

const SOURCE = /^ที่มา:?\s*(https?:\/\/\S+)$/;

function Body({ slug, content }: { slug: string; content: string }) {
  const lines = content.split("\n").map((l) => l.trim()).filter(Boolean);
  const src = lines.map((l) => SOURCE.exec(l)?.[1]).find(Boolean);
  const href = src ? safeHref(src) : null;
  const rest = lines.filter((l) => !SOURCE.test(l));
  const Cards = CARD_PAGES[slug];
  return (
    <>
      {Cards ? <Cards key={slug} lines={rest} /> : <div className="pre">{rest.join("\n")}</div>}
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
      <Body slug={slug} content={data.content} />
    </article>
  );
}
