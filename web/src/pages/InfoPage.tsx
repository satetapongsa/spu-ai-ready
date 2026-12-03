import { useParams } from "react-router-dom";
import { ErrorBox, Loading } from "../components/Status";
import { thDate } from "../format";
import { useApi } from "../useApi";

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
      <div className="pre">{data.content}</div>
    </article>
  );
}
