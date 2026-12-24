import { useSearchParams } from "react-router-dom";
import ApplyFlow from "../components/ApplyFlow";

export default function Apply() {
  const [params] = useSearchParams();
  const program = Number(params.get("program")) || undefined;
  const round = Number(params.get("round")) || undefined;
  return (
    <section className="card apply-page">
      <h1>สมัครเรียน</h1>
      <ApplyFlow programId={program} roundId={round} />
    </section>
  );
}
