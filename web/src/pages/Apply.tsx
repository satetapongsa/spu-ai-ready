import { useSearchParams } from "react-router-dom";
import ApplyFlow from "../components/ApplyFlow";

export default function Apply() {
  const [params] = useSearchParams();
  const program = Number(params.get("program")) || undefined;
  const round = Number(params.get("round")) || undefined;
  return (
    <section className="card apply-page">
      <h1>สมัครเรียน</h1>
      <p className="muted">กรอกฟอร์มเดียว ได้ทั้งบัญชีผู้สมัครและใบสมัคร แล้วแนบเอกสารต่อได้ทันที</p>
      <ApplyFlow programId={program} roundId={round} />
    </section>
  );
}
