# Deploy บน Render

ไฟล์ [`render.yaml`](../render.yaml) สร้างทั้งระบบในครั้งเดียว ไม่ต้องมี domain หรือ server ของตัวเอง

| สิ่งที่สร้าง | ที่อยู่หลัง deploy (ชื่อจริงดูใน dashboard) |
|---|---|
| spu-web: หน้าเว็บ, ผู้ดูแล, OAuth, worker | `https://spu-web-xxxx.onrender.com` |
| spu-mcp: MCP สาธารณะ | `https://spu-mcp-xxxx.onrender.com/mcp` |
| spu-mcp-applicant: MCP ผู้สมัคร | `https://spu-mcp-applicant-xxxx.onrender.com/mcp` |
| ฐานข้อมูล: Neon PostgreSQL + pgvector (นอก Render, ดู [database-neon.md](database-neon.md)) | `DATABASE_URL` ใส่เองทั้ง 3 service |

ที่อยู่ของแต่ละ service ถูกส่งให้กันอัตโนมัติ (`PUBLIC_HOST`, `MCP_PUBLIC_HOST`, `MCP_APPLICANT_HOST`) ไม่ต้องตั้งเอง

## ขั้นตอน

1. push โค้ดขึ้น GitHub (repo ส่วนตัวก็ได้)
2. สมัคร https://render.com ด้วยบัญชี GitHub
3. Dashboard > **New** > **Blueprint** > เลือก repo นี้ > Render อ่าน `render.yaml`
4. กรอกค่าที่ระบบถาม (เก็บเป็นความลับใน Render ไม่อยู่ใน git):
   - `ADMIN_EMAIL`: อีเมลผู้ดูแล
   - `ADMIN_PASSWORD`: รหัสผ่านอย่างน้อย 10 ตัว สร้างใหม่ อย่าใช้ซ้ำกับที่อื่น
   - `DATABASE_URL`: connection string ของ Neon (ทั้ง 3 service ค่าเดียวกัน)
5. กด **Apply** รอ build ประมาณ 5-10 นาที
6. เปิด `https://<spu-web>.onrender.com/readyz` ต้องได้ `{"status":"ok",...}` แล้วเข้าสู่ระบบที่ `/login`

หลังจากนี้ push ขึ้น branch `main` เมื่อไร Render deploy ใหม่ให้เอง (migration รันก่อนเปิดเว็บทุกครั้ง)

ไม่ใช้ Redis บน Render เพราะแผนฟรีให้ Key Value ได้บัญชีละ 1 ตัว ระบบเก็บตัวนับ rate limit ในตาราง `rate_limits` ของ PostgreSQL แทน
ถ้าต้องการ Redis ภายหลัง เพิ่ม service `type: keyvalue` แล้วตั้ง `REDIS_URL` ให้ทั้ง 3 service

## ข้อจำกัดของแผนฟรี

| เรื่อง | ผล | ถ้าใช้จริง |
|---|---|---|
| service หลับเมื่อไม่มีคนใช้ 15 นาที | เปิดครั้งแรกช้า 30-60 วินาที | เปลี่ยน `plan: starter` (ประมาณ 7 USD ต่อ service ต่อเดือน) |
| ฐานข้อมูล | อยู่บน Neon แผนฟรี ไม่หมดอายุ (0.5 GB) | อัปเกรดแผน Neon เมื่อข้อมูลเกิน |
| ไม่มี background worker แยก | worker รันในเว็บ (`EMBEDDED_WORKER=true`) | เพิ่ม service `type: worker` คำสั่ง `python -m spu.worker` แล้วปิด `EMBEDDED_WORKER` |
| ชั่วโมงฟรีรวม 750 ชม./เดือน ทุก service | 3 service ที่ไม่หลับเกินโควตา | ใช้แผนเสียเงิน |

เดโมให้อาจารย์ดู: เปิดหน้าเว็บและ MCP ล่วงหน้า 1-2 นาทีให้ตื่นก่อน

## ระบบรับสมัคร

บน Render ตั้ง `ADMISSIONS_BACKEND=local` (เจ้าหน้าที่พิจารณาใบสมัครในระบบนี้ที่ `/staff/applications`)
เมื่อได้ API ของระบบรับสมัครจริง ตั้ง `ADMISSIONS_BACKEND=http`, `ADMISSIONS_API_URL`, `ADMISSIONS_API_KEY`
ใน Environment ของ spu-web ดูสัญญา API ที่ [integration.md](integration.md)

## เชื่อม AI กับระบบบน Render

- Claude.ai / ChatGPT: เพิ่ม connector ด้วยที่อยู่ `spu-mcp` (ข้อมูลสาธารณะ) หรือ `spu-mcp-applicant` (ระบบจะพาไปหน้าอนุญาต)
- ทดสอบ: `npx @modelcontextprotocol/inspector` แล้วใส่ที่อยู่ `/mcp`

## domain ของตัวเอง (ภายหลัง)

Render > spu-web > Settings > Custom Domains ใส่ domain แล้วเพิ่ม CNAME ที่ผู้ให้บริการ DNS (Cloudflare ก็ได้)
แล้วตั้ง `PUBLIC_BASE_URL=https://<domain>` ใน Environment ของทั้ง 3 service
