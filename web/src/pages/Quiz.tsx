import QuizFlow from "../components/QuizFlow";

export default function Quiz() {
  return (
    <section className="card quiz-page">
      <h1>หาสาขาที่ใช่ใน 1 นาที</h1>
      <p className="muted">กดตอบ 8 ข้อสั้น ๆ ไม่ต้องสมัครสมาชิก ไม่ถามชื่อหรือเบอร์โทร</p>
      <QuizFlow />
    </section>
  );
}
