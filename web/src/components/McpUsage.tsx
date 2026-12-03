import { useApi } from "../useApi";

interface Count { count: number }
interface Usage {
  days: number; total: number; ok: number; all_time: number;
  by_tool: (Count & { tool: string })[];
  by_platform: (Count & { platform: string })[];
  by_day: (Count & { date: string })[];
}

const TOOL_TH: Record<string, string> = {
  search_spu_info: "ค้นหาข้อมูลมหาวิทยาลัย",
  list_programs: "ดูรายชื่อหลักสูตร",
  get_program_detail: "ดูรายละเอียดหลักสูตร",
  get_admission_rounds: "ดูรอบรับสมัคร",
  recommend_programs: "แนะนำสาขา",
  start_application: "เริ่มใบสมัคร (ฉบับร่าง)",
  get_application_status: "ดูสถานะใบสมัคร",
};

function Bars({ rows }: { rows: { label: string; sub?: string; count: number }[] }) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  return (
    <ul className="bars">
      {rows.map((r) => (
        <li key={r.label}>
          <span className="bars-label">{r.label}{r.sub && <code>{r.sub}</code>}</span>
          <span className="bars-track"><span className="bars-fill" style={{ width: `${(r.count / max) * 100}%` }} /></span>
          <span className="bars-n">{r.count.toLocaleString("th-TH")}</span>
        </li>
      ))}
    </ul>
  );
}

function Days({ rows, days }: { rows: Usage["by_day"]; days: number }) {
  const byDate = new Map(rows.map((r) => [r.date, r.count]));
  const today = new Date();
  const all = Array.from({ length: days }, (_, i) => {
    const d = new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate() - (days - 1 - i)));
    const key = d.toISOString().slice(0, 10);
    return { key, count: byDate.get(key) ?? 0, label: d.toLocaleDateString("th-TH", { day: "numeric", month: "short" }) };
  });
  const max = Math.max(1, ...all.map((d) => d.count));
  return (
    <div className="days" role="img" aria-label={`จำนวนครั้งที่เรียกใช้รายวัน ${days} วันล่าสุด`}>
      {all.map((d) => (
        <span key={d.key} className="day" title={`${d.label}: ${d.count} ครั้ง`}>
          <span className="day-fill" style={{ height: `${(d.count / max) * 100}%` }} />
        </span>
      ))}
    </div>
  );
}

/** How often AI platforms called the MCP tools. Counts only: no questions or user data are shown. */
export default function McpUsage() {
  const { data } = useApi<Usage>("/api/v1/stats/mcp");
  if (!data) return null;
  return (
    <section className="panel usage" aria-labelledby="usage-h">
      <h2 id="usage-h">การเรียกใช้ผ่านแพลตฟอร์ม AI</h2>
      <p className="usage-total">
        <b>{data.total.toLocaleString("th-TH")}</b> ครั้งใน {data.days} วันล่าสุด
        <span className="muted"> (สำเร็จ {data.ok.toLocaleString("th-TH")} ครั้ง, ทั้งหมดตั้งแต่เปิดระบบ {data.all_time.toLocaleString("th-TH")} ครั้ง)</span>
      </p>
      {data.total === 0 ? (
        <p className="muted">ยังไม่มีการเรียกใช้ในช่วงนี้ ลองเพิ่ม connector ด้านบนแล้วถามคำถามแรก</p>
      ) : (
        <>
          <Days rows={data.by_day} days={data.days} />
          <div className="usage-cols">
            <div>
              <h3>แยกตาม tool</h3>
              <Bars rows={data.by_tool.map((t) => ({ label: TOOL_TH[t.tool] ?? t.tool, sub: t.tool, count: t.count }))} />
            </div>
            <div>
              <h3>แยกตามแพลตฟอร์ม</h3>
              <Bars rows={data.by_platform.map((p) => ({ label: p.platform, count: p.count }))} />
            </div>
          </div>
          <p className="muted small">นับเฉพาะจำนวนครั้ง ไม่เก็บและไม่แสดงคำถามหรือข้อมูลผู้ใช้ แพลตฟอร์มระบุจากชื่อแอปที่ส่งมากับคำขอ</p>
        </>
      )}
    </section>
  );
}
