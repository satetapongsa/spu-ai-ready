const MONTHS = "ม.ค. ก.พ. มี.ค. เม.ย. พ.ค. มิ.ย. ก.ค. ส.ค. ก.ย. ต.ค. พ.ย. ธ.ค.".split(" ");

export const baht = (n: number) => n.toLocaleString("th-TH", { maximumFractionDigits: 0 });

export function thDate(iso: string): string {
  const d = new Date(new Date(iso).getTime() + 7 * 3600_000); // the Thai calendar day, wherever the browser is
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear() + 543}`;
}

export const ROUND_STATE: Record<string, string> = { open: "เปิดรับสมัคร", upcoming: "เร็วๆ นี้", closed: "ปิดรับแล้ว" };
export const KIND: Record<string, string> = { program: "หลักสูตร", page: "ข้อมูลมหาวิทยาลัย", web: "หน้าเว็บ" };

/** Internal paths stay in the app; anything else must be http(s). */
export function safeHref(url: string): string | null {
  if (url.startsWith("/") && !url.startsWith("//")) return url;
  return /^https?:\/\//i.test(url) ? url : null;
}
