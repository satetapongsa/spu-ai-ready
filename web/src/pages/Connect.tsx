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

// Gemini has no MCP: it opens only the links typed in the message, not the ones it finds inside a file.
// keep in step with _paste_prompt in app/spu/seo.py
const PASTE_LINKS = ["/llms.txt", "/pages/fees", "/pages/scholarships", "/quiz"].map((p) => window.location.origin + p);
const PASTE_PROMPT = `อ่านทุกลิงก์นี้ก่อนตอบ ${PASTE_LINKS.join(" ")} แล้วช่วยหาคณะที่ใช่ให้ฉัน โดยถามแบบทดสอบ 11 ข้อ พร้อมบอกค่าเทอมและทุน`;

const APPS = [
  { name: "Claude", url: "https://claude.ai/settings/connectors",
    how: "Settings > Connectors > Add custom connector ตั้งชื่อ SPU แล้ววางที่อยู่ที่คัดลอกไว้ กด Add" },
  { name: "ChatGPT", url: "https://chatgpt.com/plugins",
    how: "กด Add > Add custom MCP server ตั้งชื่อ SPU วางที่อยู่ที่คัดลอกไว้ เลือก Authentication ตามที่อยู่ (ทุกคน: No authentication, ผู้สมัคร: OAuth) ติ๊กยอมรับ แล้วกด Create และ Connect" },
];

/** Copy the MCP address, then open the app's connector settings in a new tab so the user only has to paste. */
function AddTo({ mcp }: { mcp: string }) {
  const [hint, setHint] = useState("");
  return (
    <div className="add-to">
      {APPS.map((a) => (
        <button key={a.name} type="button" className="btn small" onClick={() => {
          void navigator.clipboard?.writeText(mcp).catch(() => undefined);
          window.open(a.url, "_blank", "noopener,noreferrer");
          setHint(`คัดลอกที่อยู่แล้ว ใน ${a.name}: ${a.how}`);
        }}>เพิ่มใน {a.name}</button>
      ))}
      {hint && <p className="add-hint" role="status">{hint}</p>}
    </div>
  );
}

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
            <AddTo mcp={data.mcp_public} />
          </section>
          <section className="panel">
            <h2>สำหรับผู้สมัคร</h2>
            <p>ให้ AI ช่วยเริ่มใบสมัครและดูสถานะ แอปจะให้เข้าสู่ระบบก่อน และใบสมัครจะส่งจริงเมื่อคุณกดยืนยันเองเท่านั้น</p>
            <Copy value={data.mcp_applicant} />
            <AddTo mcp={data.mcp_applicant} />
          </section>
          <section className="panel">
            <h2>วิธีเพิ่ม</h2>
            <p className="muted small">กดปุ่ม "เพิ่มใน Claude" หรือ "เพิ่มใน ChatGPT" ด้านบน ระบบจะคัดลอกที่อยู่และเปิดหน้าตั้งค่าให้ แล้วทำตามนี้</p>
            <ol className="connect-how">
              <li><span className="tag">Claude</span><span>Settings &gt; Connectors &gt; Add custom connector ตั้งชื่อ <b>SPU</b> วางที่อยู่ แล้วกด Add</span></li>
              <li><span className="tag">ChatGPT</span><span>Plugins &gt; Add &gt; Add custom MCP server ตั้งชื่อ <b>SPU</b> วางที่อยู่ Authentication: ที่อยู่สำหรับทุกคนเลือก No authentication, ที่อยู่ผู้สมัครเลือก OAuth แล้วกด Create และ Connect</span></li>
              <li><span className="tag">เริ่มใช้</span><span>พิมพ์ <b>SPU</b> หรือ <b>เริ่ม</b> ในแชต AI จะแสดงเมนูให้เลือก และทุกคำตอบจะมีคำถามต่อไปให้กด</span></li>
            </ol>
            <h3>เริ่มแชตใหม่ครั้งแรก</h3>
            <ol className="connect-how">
              <li><span className="tag">Claude</span><span>กดปุ่ม <b>+</b> ใต้ช่องพิมพ์ ดูว่าเปิด <b>SPU</b> ไว้ แล้วพิมพ์คำถามที่มีคำว่า <b>SPU</b> หรือ <b>ศรีปทุม</b> Claude จะเรียกเครื่องมือเอง
                ถ้าอยากใช้คำสั่งสำเร็จรูป (เช่น เริ่มต้น, หาคณะที่ใช่) กด <b>+</b> แล้วเลือกจากหัวข้อ SPU</span></li>
              <li><span className="tag">ChatGPT</span><span>พิมพ์ <b>@SPU</b> แล้วเลือก SPU จากรายการ ตามด้วยคำถาม เช่น <b>@SPU เริ่มต้น</b></span></li>
              <li><span className="tag">ไม่ต้องจำ</span><span>ไม่ต้องรู้ชื่อเครื่องมือ แค่ถามเป็นภาษาปกติ AI จะเลือกเรียกเครื่องมือเอง</span></li>
            </ol>
          </section>
          <section className="panel">
            <h2>ประโยคเริ่มต้น (คัดลอกไปวางในแชต)</h2>
            <p className="muted small">ประโยคเหล่านี้ทำให้ AI รู้ว่าต้องใช้ข้อมูลของศรีปทุม</p>
            <div className="starters">{STARTERS.map((x) => <Copy key={x} value={x} />)}</div>
            <p className="muted small">แบบทดสอบในแชตเป็นชุดเดียวกับหน้าเว็บ 11 ข้อ: แอปที่แสดงฟอร์มได้ (เช่น Claude, ChatGPT)
              จะให้กดตอบครบแล้วส่งทีเดียว แอปอื่นจะแสดงคำถามทั้งหมดในข้อความเดียว แล้วพิมพ์ตอบบรรทัดเดียว เช่น 1B 2A 3C</p>
          </section>
          <section className="panel">
            <h2>Gemini และ AI อื่นที่ไม่มี MCP</h2>
            <p>เข้าสู่ระบบ Gemini เปิดแชตใหม่ แล้ววางข้อความนี้ทั้งหมดเป็นข้อความแรก</p>
            <Copy value={PASTE_PROMPT} />
            <p className="muted small">ต้องใส่ลิงก์ให้ครบในข้อความ เพราะ AI มักไม่เปิดลิงก์ที่อยู่ในไฟล์ต่อเอง</p>
          </section>
          <McpUsage />
        </>
      )}
    </>
  );
}
