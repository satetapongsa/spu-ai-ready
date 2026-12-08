# ฐานข้อมูลบน Neon

ระบบเก็บข้อมูลทั้งหมดใน PostgreSQL ก้อนเดียวบน [Neon](https://neon.tech) (serverless PostgreSQL, รองรับ pgvector)
แทนฐานข้อมูลฟรีของ Render ที่หมดอายุใน 30 วัน

## ข้อมูลในฐานข้อมูล

| กลุ่ม | ตาราง | ที่มา |
|---|---|---|
| ข้อมูลมหาวิทยาลัย | `faculties` `programs` `program_skills` `admission_rounds` | ดึงจาก www.spu.ac.th ทุก 6 ชม. |
| ฐานความรู้ (RAG) | `kb_documents` `kb_chunks` (vector + trigram) `aeo_files` | สร้างจากข้อมูลด้านบน |
| แบบทดสอบหาสาขา | `assessments` (คำตอบ คะแนน 6 ด้าน อันดับสาขา ไม่มีชื่อหรือข้อมูลติดต่อ) | เว็บ + MCP |
| ผู้สมัคร | `users` `consents` (PDPA) `applications` `application_documents` (หลักฐาน 1-4) | เว็บ + MCP |
| การเชื่อมต่อ AI | `access_tokens` `oauth_clients` `oauth_codes` `oauth_refresh_tokens` | OAuth 2.1 |
| บันทึก | `audit_logs` `tool_calls` (append-only) `outbox_events` `rate_limits` | ระบบ |

ตารางสร้างด้วย Alembic (`app/migrations`) ตอนเปิดเว็บทุกครั้ง ฐานข้อมูลว่างก็ใช้ได้เลย

## 1. สร้างโปรเจกต์ Neon

1. สมัครที่ https://console.neon.tech (ใช้บัญชี GitHub ได้)
2. **New Project** ตั้งชื่อ `spu-ai-ready`, PostgreSQL 17, region **AWS Asia Pacific (Singapore)** (ใกล้ Render singapore)
3. หน้า **Connection string** เลือก
   - **Direct connection** (ไม่มี `-pooler`) สำหรับย้ายข้อมูล
   - **Pooled connection** (มี `-pooler`) ใช้กับ service ได้ ระบบปิด prepared statement ให้เองเมื่อเห็น `-pooler`
4. คัดลอก connection string (ขึ้นต้น `postgresql://` ลงท้าย `?sslmode=require`) เก็บไว้เป็นความลับ ห้าม commit

## 2. ย้ายข้อมูล (เลือกทางเดียว)

**ทาง A: เริ่มใหม่ (แนะนำสำหรับ PoC)** ไม่ต้องย้ายอะไร เว็บสร้างตาราง ดึงหลักสูตรและรอบรับสมัครจาก spu.ac.th
และสร้างบัญชีผู้ดูแลจาก `ADMIN_EMAIL`/`ADMIN_PASSWORD` ให้เอง บัญชีทดสอบและใบสมัครทดสอบเดิมจะไม่ตามมา

**ทาง B: คัดลอกข้อมูลเดิมทั้งหมด**

1. Render > spu-db > **Access Control** เพิ่ม IP เครื่องตัวเองชั่วคราว แล้วคัดลอก **External Database URL**
2. รัน (ต้องมี Docker):

```bash
SOURCE_DATABASE_URL='postgresql://...render.com/spu' \
NEON_DATABASE_URL='postgresql://...neon.tech/neondb?sslmode=require' \
bash scripts/copy-db-to-neon.sh
```

   ถ้า Neon มีข้อมูลอยู่แล้ว (เว็บเปิดใช้กับ Neon ไปแล้ว) ใส่ `REPLACE_NEON=yes` นำหน้า สคริปต์จะสำรองข้อมูล Neon
   ปัจจุบันไว้ที่ `~/spu-neon-backup-<เวลา>.dump` (นอก repo เพราะมีข้อมูลส่วนตัว) แล้วแทนที่ด้วยข้อมูลเดิม
3. ดูจำนวนแถวที่สคริปต์พิมพ์ออกมา แล้วลบ IP ออกจาก Access Control
4. Render > spu-web > **Restart service** (ตอนเริ่มระบบจะอัปเกรดโครงสร้างตารางให้ตรงกับโค้ดล่าสุด)

## 3. เปลี่ยน Render ให้ใช้ Neon

`render.yaml` ตั้ง `DATABASE_URL` เป็น `sync: false` แล้ว (ไม่ผูกกับ spu-db) ทำตามลำดับนี้

1. Render > **spu-web**, **spu-mcp**, **spu-mcp-applicant** > Environment > `DATABASE_URL` = connection string ของ Neon > Save
2. push โค้ด Render deploy ใหม่ migration รันกับ Neon ตอนเปิดเว็บ
3. เปิด `https://<spu-web>.onrender.com/readyz` ต้องได้ `"status":"ok"`
4. เมื่อใช้งานได้แล้ว ลบ spu-db เดิมใน Render (Render ไม่ลบให้เอง)

## เครื่องตัวเอง

ใส่ `DATABASE_URL=postgresql://...neon.tech/neondb?sslmode=require` ใน `.env` แล้ว `docker compose up -d`
ทุก container จะใช้ Neon แทน container `db` (ลบบรรทัดนี้เพื่อกลับมาใช้ฐานข้อมูลในเครื่อง)
แนะนำให้สร้าง **branch** `dev` ใน Neon สำหรับทดลอง จะได้ไม่แตะข้อมูลจริง

## ข้อควรรู้

- แผนฟรี: พื้นที่ 0.5 GB, compute หยุดเองเมื่อไม่มีคนใช้ 5 นาที (ตื่นภายในประมาณ 1 วินาที) ไม่มีวันหมดอายุ
- ไฟล์หลักฐานเก็บในตาราง `application_documents` (ไม่เกิน 5 MB ต่อไฟล์) ถ้าผู้สมัครจริงเยอะ ควรย้ายไฟล์ไปที่ object storage
- สำรองข้อมูล: Neon เก็บประวัติย้อนหลังให้กู้คืนได้ (restore window ตามแผน) และ `pg_dump` ได้ตามปกติ
- การลบบัญชี (PDPA) ลบไฟล์หลักฐานและตัดความเชื่อมโยงผลแบบทดสอบกับผู้ใช้ทันที
