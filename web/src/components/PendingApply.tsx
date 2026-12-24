import { useState, type FormEvent } from "react";
import { api, type ApiError, type Faculty } from "../api";
import { useApi } from "../useApi";
import { ErrorBox, Loading } from "./Status";

/** Shown on the application page while the backend is down: keeps the applicant's contact details for later. */
export default function PendingApply({ faculties, programId }: { faculties: Faculty[]; programId?: number }) {
  const { data, error } = useApi<{ enabled: boolean }>("/api/pending-application");
  const chosen = faculties.flatMap((f) => f.programs).find((p) => p.id === programId)?.slug ?? "";
  const [f, setF] = useState({ full_name: "", phone: "", email: "", program_slug: chosen, website: "" });
  const [consent, setConsent] = useState(false);
  const [err, setErr] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const set = (key: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [key]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(null);
    try {
      await api("/api/pending-application", { body: { ...f, consent } });
      setDone(true);
    } catch (x) {
      setErr(x as ApiError);
    } finally {
      setBusy(false);
    }
  }

  if (error) return <ErrorBox error={error} />;
  if (!data) return <Loading />;
  if (!data.enabled) {
    return <p className="panel small" role="status">ระบบรับสมัครอยู่ระหว่างปรับปรุง กรุณากลับมาสมัครอีกครั้งภายหลัง</p>;
  }
  if (done) {
    return (
      <div className="panel ok" role="status">
        <p><b>รับข้อมูลของท่านแล้ว</b></p>
        <p className="small">ข้อมูลถูกพักไว้ และจะนำเข้าระบบรับสมัครจริงเมื่อระบบกลับมาให้บริการ
          ท่านยังต้องยืนยันใบสมัครและแนบเอกสารอีกครั้ง</p>
      </div>
    );
  }
  return (
    <>
      <div className="panel small" role="status">
        <p><b>ระบบรับสมัครอยู่ระหว่างปรับปรุง</b></p>
        <p>ท่านฝากข้อมูลสมัครไว้ก่อนได้ ข้อมูลจะถูกพักไว้และนำเข้าระบบรับสมัครจริงเมื่อระบบกลับมา
          การฝากข้อมูลนี้ยังไม่ใช่ใบสมัครที่สมบูรณ์</p>
      </div>
      <form className="form two" onSubmit={submit}>
        {err && <div className="span2"><ErrorBox error={err} /></div>}
        <label className="span2">ชื่อ-นามสกุล<input autoComplete="name" maxLength={100} required value={f.full_name} onChange={set("full_name")} /></label>
        <label>เบอร์โทรศัพท์<input type="tel" autoComplete="tel" maxLength={15} required value={f.phone} onChange={set("phone")} /></label>
        <label>อีเมล<input type="email" autoComplete="email" maxLength={254} required value={f.email} onChange={set("email")} /></label>
        <label className="span2">สาขาวิชาที่สนใจ
          <select required value={f.program_slug} onChange={set("program_slug")}>
            <option value="">เลือกสาขาวิชา</option>
            {faculties.map((faculty) => (
              <optgroup key={faculty.slug} label={faculty.name_th}>
                {faculty.programs.map((p) => <option key={p.slug} value={p.slug}>{p.name_th}</option>)}
              </optgroup>
            ))}
          </select>
        </label>
        <input type="text" name="website" tabIndex={-1} autoComplete="off" aria-hidden="true" className="sr-only"
               value={f.website} onChange={set("website")} />
        <label className="check span2">
          <input type="checkbox" checked={consent} required onChange={(e) => setConsent(e.target.checked)} />
          ยินยอมให้เก็บชื่อ เบอร์โทรศัพท์ และอีเมล เพื่อติดต่อเรื่องการสมัครเรียนเท่านั้น และขอให้ลบได้ภายหลัง
        </label>
        <div className="span2"><button className="btn" disabled={busy}>{busy ? "กำลังบันทึก..." : "ฝากข้อมูลสมัคร"}</button></div>
      </form>
    </>
  );
}
