import { useState } from "react";
import McpUsage from "../components/McpUsage";
import { ErrorBox, Loading } from "../components/Status";
import { useApi } from "../useApi";

interface Info { mcp_public: string; mcp_applicant: string }

// keep in step with START_MENU in app/spu/mcp_server.py
const STARTERS = [
  "SPU เริ่มต้น",
  "ไม่รู้จะเรียนอะไร ขอทำแบบทดสอบหาคณะที่ใช่ของศรีปทุม 11 ข้อ",
  "ศรีปทุมมีคณะและสาขาอะไรบ้าง ค่าเทอมเท่าไร",
  "รอบรับสมัครของศรีปทุมที่เปิดอยู่มีอะไรบ้าง",
];

function Copy({ value }: { value: string }) {
  const [done, setDone] = useState(false);
  return (
    <div className="copy">
      <code>{value}</code>
      <button type="button" className="btn ghost small" onClick={() => {
        void navigator.clipboard?.writeText(value).then(() => { setDone(true); setTimeout(() => setDone(false), 1500); });
      }}>{done ? "คัดลอกแล้ว" : "คัดลอก"}</button>
    </div>
  );
}

export default function Connect() {
  const { data, error, loading } = useApi<Info>("/api/v1/connect");
  return (
    <>
      <h1>ถามเรื่องเรียนต่อผ่าน ChatGPT หรือ Claude</h1>
      <p className="lead">เพิ่มข้อมูลมหาวิทยาลัยศรีปทุมเข้าไปในแอป AI ที่คุณใช้อยู่ แล้วถามได้จากหน้าแชทเดิม คำตอบมาจากข้อมูลของมหาวิทยาลัย</p>
      {loading && <Loading />}
      {error && <ErrorBox error={error} />}
      {data && (
        <>
          <section className="panel">
            <h2>สำหรับทุกคน</h2>
            <p>ถามเรื่องหลักสูตร ค่าเล่าเรียน ทุน รอบรับสมัคร และให้แนะนำสาขา ไม่ต้องสมัครสมาชิก</p>
            <Copy value={data.mcp_public} />
          </section>
          <section className="panel">
            <h2>สำหรับผู้สมัคร</h2>
            <p>ให้ AI ช่วยเริ่มใบสมัครและดูสถานะ แอปจะให้เข้าสู่ระบบก่อน และใบสมัครจะส่งจริงเมื่อคุณกดยืนยันเองเท่านั้น</p>
            <Copy value={data.mcp_applicant} />
          </section>
          <h2>วิธีเพิ่ม</h2>
          <ol className="steps">
            <li><b>Claude</b>: ตั้งค่า &gt; Connectors &gt; Add custom connector แล้ววางที่อยู่ด้านบน</li>
            <li><b>ChatGPT</b>: Settings &gt; Apps &amp; Connectors &gt; Advanced เปิด Developer mode แล้วสร้าง connector ด้วยที่อยู่เดียวกัน</li>
            <li>พิมพ์ <b>SPU</b> หรือ <b>เริ่ม</b> ในแชต AI จะแสดงเมนูให้เลือก และทุกคำตอบจะมีคำถามต่อไปให้กด</li>
          </ol>
          <section className="panel">
            <h2>ประโยคเริ่มต้น (คัดลอกไปวางในแชต)</h2>
            <p className="muted small">ประโยคเหล่านี้ทำให้ AI รู้ว่าต้องใช้ข้อมูลของศรีปทุม</p>
            {STARTERS.map((x) => <Copy key={x} value={x} />)}
            <p className="muted small">แบบทดสอบในแชตเป็นชุดเดียวกับหน้าเว็บ 11 ข้อ: แอปที่แสดงฟอร์มได้ (เช่น Claude, ChatGPT)
              จะให้กดตอบครบแล้วส่งทีเดียว แอปอื่นจะแสดงคำถามทั้งหมดในข้อความเดียว แล้วพิมพ์ตอบบรรทัดเดียว เช่น 1B 2A 3C</p>
          </section>
          <McpUsage />
        </>
      )}
    </>
  );
}
