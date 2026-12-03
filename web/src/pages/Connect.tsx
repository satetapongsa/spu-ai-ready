import { useState } from "react";
import McpUsage from "../components/McpUsage";
import { ErrorBox, Loading } from "../components/Status";
import { useApi } from "../useApi";

interface Info { mcp_public: string; mcp_applicant: string; llms_txt: string; console: string }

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
      <h1>เชื่อมต่อผู้ช่วย AI ของคุณ</h1>
      <p className="lead">เพิ่ม SPU เป็น connector (MCP server) ในแอป AI แล้วถามเรื่องเรียนต่อได้จากหน้าแชทของคุณเอง</p>
      {loading && <Loading />}
      {error && <ErrorBox error={error} />}
      {data && (
        <>
          <section className="panel">
            <h2>ข้อมูลสาธารณะ (ไม่ต้องเข้าสู่ระบบ)</h2>
            <p>ค้นหาข้อมูล ดูหลักสูตร ค่าเล่าเรียน รอบรับสมัคร และให้แนะนำสาขา</p>
            <Copy value={data.mcp_public} />
          </section>
          <section className="panel">
            <h2>ผู้สมัคร (ยื่นใบสมัครและดูสถานะ)</h2>
            <p>เมื่อเพิ่ม แอป AI จะพาไปหน้าเข้าสู่ระบบและขออนุญาต AI ส่งใบสมัครได้แค่ฉบับร่าง คุณต้องกดยืนยันเองทุกครั้ง</p>
            <Copy value={data.mcp_applicant} />
          </section>
          <h2>วิธีเพิ่ม</h2>
          <ol className="steps">
            <li><b>Claude</b>: Settings &gt; Connectors &gt; Add custom connector วางที่อยู่ด้านบน</li>
            <li><b>ChatGPT</b>: Settings &gt; Apps &amp; Connectors &gt; Advanced เปิด Developer mode แล้วสร้าง connector ด้วยที่อยู่เดียวกัน</li>
            <li>ลองถาม: "มีทุนอะไรบ้าง", "ชอบเขียนโปรแกรมกับคณิต ควรเรียนอะไร"</li>
          </ol>
          <p className="muted">ข้อมูลแบบข้อความสำหรับ AI: <a href="/llms.txt">llms.txt</a></p>
          <McpUsage />
        </>
      )}
    </>
  );
}
