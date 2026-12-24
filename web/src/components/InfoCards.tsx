/**
 * Cards for the three long pages copied from spu.ac.th (how to apply, fees, scholarships). Their text is one
 * line per item, so it is sorted here into steps, lists and cards; a line that matches nothing is still shown.
 */
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { safeHref } from "../format";

const URL_AT_END = /^(.*?)\s*(https?:\/\/\S+)$/;
const BULLET = /^(?:•|\d+\.)\s*/;

function Line({ text }: { text: string }) {
  const m = URL_AT_END.exec(text);
  const href = m ? safeHref(m[2]) : null;
  if (!m || !href) return <>{text}</>;
  return <a href={href} rel="noopener">{m[1] || href}</a>;
}

function Card({ title, children, wide }: { title?: string; children: ReactNode; wide?: boolean }) {
  return (
    <section className={`card info-card${wide ? " wide" : ""}`}>
      {title && <h3>{title}</h3>}
      {children}
    </section>
  );
}

/** Numbered lines become a numbered list, "•" lines a bullet list, the rest paragraphs. */
function Items({ lines }: { lines: string[] }) {
  if (lines.every((l) => /^\d+\./.test(l))) {
    return <ol>{lines.map((l, i) => <li key={i}><Line text={l.replace(BULLET, "")} /></li>)}</ol>;
  }
  if (lines.every((l) => l.startsWith("•"))) {
    return <ul>{lines.map((l, i) => <li key={i}><Line text={l.replace(BULLET, "")} /></li>)}</ul>;
  }
  return <>{lines.map((l, i) => <p key={i}>{l.startsWith("•") ? "• " : ""}<Line text={l.replace(/^•\s*/, "")} /></p>)}</>;
}

function Steps({ steps }: { steps: { title: string; text: ReactNode }[] }) {
  return (
    <ol className="info-steps">
      {steps.map((s, i) => (
        <li className="card" key={s.title}>
          <span className="info-num" aria-hidden="true">{i + 1}</span>
          <div><h3>{s.title}</h3><p>{s.text}</p></div>
        </li>
      ))}
    </ol>
  );
}

/* ---------- how to apply ---------- */

// the steps of this site's own application form
const APPLY_STEPS = [
  { title: "เลือกสาขาและรอบรับสมัคร", text: <>ดู<Link to="/faculties">หลักสูตร</Link>และ<Link to="/admissions">กำหนดการรับสมัคร</Link></> },
  { title: "เตรียมหลักฐาน", text: "สแกนเอกสารเป็นไฟล์ PDF ตามรายการด้านล่าง" },
  { title: "กรอกใบสมัครออนไลน์", text: <>กรอกที่หน้า<Link to="/apply">สมัครเรียน</Link> พร้อมสร้างบัญชีผู้สมัคร</> },
  { title: "แนบเอกสาร", text: "อัปโหลดไฟล์ PDF ในใบสมัคร" },
  { title: "ตรวจสอบและยืนยันส่ง", text: "ตรวจข้อมูลให้ถูกต้อง แล้วกดส่งใบสมัคร" },
  { title: "ติดตามสถานะ", text: <>ดูผลได้ที่หน้า<Link to="/me">ใบสมัครของฉัน</Link></> },
];

const APPLY_HEADS = ["ขั้นตอนการสมัคร", "หลักฐานการสมัคร", "เงื่อนไขและคุณสมบัติ", "ทุนการศึกษา",
  "สมัครได้ที่ศูนย์รับสมัคร", "สมัครผ่านอินเทอร์เน็ตที่เว็บไซต์"];
const isApplyHead = (l: string) => APPLY_HEADS.includes(l) || /:$/.test(l) || /^\*หมายเหตุ/.test(l)
  || /^\d\. ทุน SPU TCAS /.test(l);

function applySections(lines: string[]) {
  // the source page repeats its first tab at the end: stop where the application centres appear again
  const again = lines.indexOf("สมัครได้ที่ศูนย์รับสมัคร", lines.indexOf("สมัครได้ที่ศูนย์รับสมัคร") + 1);
  const used = again > 0 ? lines.slice(0, lines.lastIndexOf("ขั้นตอนการสมัคร", again)) : lines;
  const out: { title: string; lines: string[] }[] = [];
  for (const line of used) {
    if (isApplyHead(line)) out.push({ title: line.replace(/^\*/, "").replace(/\s*:$/, ""), lines: [] });
    else if (out.length) out[out.length - 1].lines.push(line);
    else out.push({ title: "", lines: [line] });
  }
  return out.filter((s) => s.lines.length > 0); // tab names have no text of their own
}

function HowToApply({ lines }: { lines: string[] }) {
  return (
    <>
      <h2>ขั้นตอนการสมัครเรียน</h2>
      <Steps steps={APPLY_STEPS} />
      <h2>รายละเอียดจากมหาวิทยาลัย</h2>
      <div className="info-grid">
        {applySections(lines).map((s, i) => (
          <Card key={i} title={s.title} wide={s.lines.some((l) => l.length > 160)}><Items lines={s.lines} /></Card>
        ))}
      </div>
    </>
  );
}

/* ---------- fees ---------- */

const FEE = /^(.+?): เทอม 1 ([\d,]+) บาท, เทอม 2 ([\d,]+) บาท(?:, ตลอดหลักสูตรประมาณ ([\d,]+) บาท)?(?:\s*\(ราคาปกติ เทอม 1 ([\d,]+) บาท, เทอม 2 ([\d,]+) บาท\))?(?:\s*Summer ([\d,]+) บาท)?$/;
const GRAD = /^(ปริญญา(?:โท|เอก))\s+(.+?): ตลอดหลักสูตร ([\d,]+) บาท(?:, (.+))?$/;

function Price({ label, value }: { label: string; value?: string }) {
  return value ? <div><dt>{label}</dt><dd>{value} บาท</dd></div> : null;
}

function Fees({ lines }: { lines: string[] }) {
  const [q, setQ] = useState("");
  const unique = [...new Set(lines)];
  const notes = unique.filter((l) => !FEE.test(l) && !GRAD.test(l));
  const match = (name: string) => name.toLowerCase().includes(q.trim().toLowerCase());
  const bachelor = unique.map((l) => FEE.exec(l)).filter((m): m is RegExpExecArray => !!m && match(m[1]));
  const graduate = unique.map((l) => GRAD.exec(l)).filter((m): m is RegExpExecArray => !!m && match(m[2]));
  return (
    <>
      {notes.map((n) => <p className="panel small" key={n}>{n}</p>)}
      <label className="info-search">ค้นหาสาขา
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="พิมพ์ชื่อสาขา" />
      </label>
      {!bachelor.length && !graduate.length && <p role="status">ไม่พบสาขาที่ค้นหา</p>}
      {bachelor.length > 0 && <h2>ปริญญาตรี (ปี 1)</h2>}
      <div className="info-grid">
        {bachelor.map(([, name, t1, t2, total, full1, full2, summer]) => (
          <Card key={name} title={name}>
            <dl className="info-price">
              <Price label="เทอม 1" value={t1} />
              <Price label="เทอม 2" value={t2} />
              <Price label="ภาคฤดูร้อน" value={summer} />
              <Price label="ตลอดหลักสูตร (ประมาณ)" value={total} />
            </dl>
            {full1 && <p className="small muted">ราคาปกติ เทอม 1 {full1} บาท, เทอม 2 {full2} บาท</p>}
          </Card>
        ))}
      </div>
      {graduate.length > 0 && <h2>ปริญญาโท และปริญญาเอก</h2>}
      <div className="info-grid">
        {graduate.map(([, level, name, total, extra]) => (
          <Card key={level + name} title={`${level} ${name}`}>
            <dl className="info-price"><Price label="ตลอดหลักสูตร" value={total} /></dl>
            {extra && <p className="small muted">{extra}</p>}
          </Card>
        ))}
      </div>
    </>
  );
}

/* ---------- scholarships ---------- */

const AWARD = /^(ทุน.+?)\s*(?=ทุนการศึกษา|(?:คณะ|วิทยาลัย)[^:]*:\s*ส่วนลด|ส่วนลด|สนับสนุนทุน)(.+)$/;
const NAV = ["FAQs", "How to", "ตารางสรุปทุนการศึกษา", "ชื่อทุนคำอธิบายทุน"];

function Scholarships({ lines }: { lines: string[] }) {
  const steps: { title: string; text: string }[] = [];
  const faqs: { q: string; a: string }[] = [];
  const groups: { title: string; awards: { name: string; text: string }[] }[] = [];
  const rest: string[] = [];
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const step = /^\d\.\s*(.+)$/.exec(line);
    const award = AWARD.exec(line);
    if (NAV.includes(line) || /^(มีคำถาม|ขั้นตอนการขอรับทุน|ทุนการศึกษา มหาวิทยาลัย)/.test(line) || /^\d ขั้นตอน/.test(line)) continue;
    if (step && lines[i + 1]) steps.push({ title: step[1], text: lines[++i] });
    else if (line.endsWith("?") && lines[i + 1]) faqs.push({ q: line, a: lines[++i] });
    else if (/^ทุนการศึกษา DEK\d+$/.test(line) || /^ทุนคณะ /.test(line)) groups.push({ title: line, awards: [] });
    else if (award && groups.length) groups[groups.length - 1].awards.push({ name: award[1], text: award[2] });
    else rest.push(line);
  }
  return (
    <>
      {rest.length > 0 && <div className="panel">{rest.map((l, i) => <p key={i}>{l}</p>)}</div>}
      {groups.map((g) => (
        <div key={g.title}>
          <h2>{g.title}</h2>
          <div className="info-grid">
            {g.awards.map((a) => <Card key={a.name} title={a.name}><p>{a.text}</p></Card>)}
          </div>
        </div>
      ))}
      {steps.length > 0 && <><h2>ขั้นตอนการขอรับทุน</h2><Steps steps={steps} /></>}
      {faqs.length > 0 && (
        <>
          <h2>คำถามที่พบบ่อย</h2>
          {faqs.map((f) => <details className="card info-faq" key={f.q}><summary>{f.q}</summary><p>{f.a}</p></details>)}
        </>
      )}
    </>
  );
}

export const CARD_PAGES: Record<string, (p: { lines: string[] }) => ReactNode> = {
  "how-to-apply": HowToApply,
  fees: Fees,
  scholarships: Scholarships,
};
