import { useLocation } from "react-router-dom";
import MatchFlow from "../components/MatchFlow";

/** Find-my-faculty: likes + quick skill challenges in one short quiz. */
export default function Quiz() {
  const done = Boolean((useLocation().state as { match?: unknown } | null)?.match);
  if (done) return <MatchFlow />;
  return (
    <section className="card quiz-page">
      <h1>หาคณะที่ใช่ใน 2 นาที</h1>
      <p className="muted">5 ข้อแรกถามว่าชอบแบบไหน อีก 6 ข้อเป็นโจทย์สั้น ๆ ดูว่าถนัดอะไร แตะตอบได้เลย
        ไม่ต้องสมัครสมาชิก ไม่ถามชื่อหรือเบอร์โทร</p>
      <MatchFlow />
    </section>
  );
}
