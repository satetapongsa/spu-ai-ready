# SPU AI Ready Platform

แพลตฟอร์มให้ผู้ช่วย AI ค้นหาและสืบค้นข้อมูลมหาวิทยาลัยศรีปทุมได้ถูกต้อง ผ่าน 2 ช่องทาง

1. **AEO**: ระบบสร้าง `robots.txt`, `sitemap.xml`, `llms.txt`, `llms-full.txt` และ JSON-LD (Schema.org) จากฐานความรู้ ทุกครั้งที่ข้อมูลเปลี่ยน
2. **SPU MCP Server**: ผู้ใช้เพิ่ม connector ใน AI ของตน แล้ว AI เรียก tools ค้นหา แนะนำสาขา และเริ่มใบสมัครได้

ข้อมูลใน seed เป็นข้อมูลตัวอย่าง (ค่าเล่าเรียนและวันที่สมมติ) ยังไม่ใช่ข้อมูลทางการของมหาวิทยาลัย

## เริ่มใช้งาน

```powershell
cd spu-ai-ready
copy .env.example .env      # แล้วเปลี่ยนค่า change-me ทุกตัว
docker compose up -d --build
```

| บริการ | URL |
|---|---|
| เว็บ (หน้าสาธารณะ, ผู้สมัคร, ผู้ดูแล `/admin`) | http://localhost:8300 |
| MCP Server (Streamable HTTP) | http://localhost:8301/mcp |
| PostgreSQL 16 + pgvector | localhost:5433 (เฉพาะเครื่องนี้) |
| Redis 7 | localhost:6380 (เฉพาะเครื่องนี้) |

บัญชีผู้ดูแลสร้างตอนเริ่มระบบจาก `ADMIN_EMAIL` / `ADMIN_PASSWORD` ใน `.env`
ล้างข้อมูลทั้งหมดแล้วโหลดข้อมูลตัวอย่างใหม่: `docker compose down -v` แล้ว `up -d`

ใช้พอร์ตไม่ชนกับระบบ MES เดิม (1521, 5080, 8100, 8000, 3000) จึงเปิดพร้อมกันได้

## ทดสอบ

```powershell
docker compose run --rm --no-deps web python -m pytest -q tests      # unit tests
docker compose run --rm --no-deps mcp python scripts/smoke.py         # ทดสอบทั้งระบบ (ต้องเปิด stack ก่อน)
```

ทดสอบ tools ด้วยตัวเอง: `npx @modelcontextprotocol/inspector` เลือก Streamable HTTP ใส่ `http://localhost:8301/mcp`

## โครงสร้าง

```
spu-ai-ready/
  docker-compose.yml      db (pgvector), redis, web, mcp
  app/spu/
    config.py             ค่าจาก environment
    models.py             ตาราง 3 กลุ่ม: ข้อมูลมหาวิทยาลัย, ฐานความรู้, ข้อมูลบุคคลและ log
    embedding.py          embedding แบบ offline (character n-gram) ใช้กับภาษาไทยได้
    knowledge.py          แบ่ง chunk, hybrid search (vector + pg_trgm)
    recommend.py          แนะนำสาขาจากความสนใจ ทักษะ อาชีพ
    aeo.py                AEO Builder
    services.py           กติกาใบสมัคร, PDPA consent, token, audit
    ingest.py             นำเข้าหน้าเว็บ (กัน SSRF)
    mcp_server.py         SPU MCP Server, 7 tools
    web/                  FastAPI + Jinja2 (public, account, admin)
  app/tests/              unit tests
  app/scripts/smoke.py    ทดสอบปลายทางถึงปลายทาง
```

## MCP tools

| tool | สิทธิ์ | หน้าที่ |
|---|---|---|
| `search_spu_info` | สาธารณะ | ค้นหาข้อมูล ตอบพร้อมลิงก์ |
| `list_programs` | สาธารณะ | รายชื่อหลักสูตรตามคณะ |
| `get_program_detail` | สาธารณะ | รายละเอียดหลักสูตร |
| `get_admission_rounds` | สาธารณะ | รอบรับสมัคร |
| `recommend_programs` | สาธารณะ | แนะนำ 3-5 สาขาพร้อมเหตุผล |
| `start_application` | token | สร้างฉบับร่าง + ลิงก์ยืนยัน 30 นาที |
| `get_application_status` | token | สถานะใบสมัครของตนเอง |

ไม่มี tool ที่ส่งใบสมัครได้ ผู้ใช้ต้องเปิดลิงก์และกดยืนยันบนเว็บเอง

## ความปลอดภัย

- รหัสผ่าน bcrypt, session cookie แบบ httpOnly + SameSite=Lax (+Secure เมื่อ `COOKIE_SECURE=true`), CSRF token ทุกฟอร์ม
- rate limit ด้วย Redis: เข้าสู่ระบบ 10 ครั้ง/15 นาที, tools สาธารณะ 60/นาที, tools ใบสมัคร 10/นาที
- token ของ connector และลิงก์ยืนยันเก็บเป็น SHA-256 เท่านั้น แสดงค่าจริงครั้งเดียว ยกเลิกได้
- ต้องยินยอม PDPA ก่อนสร้าง token หรือใบสมัคร ประวัติความยินยอมเก็บแบบเพิ่มอย่างเดียว
- `tool_calls`, `audit_logs`, `consents` แก้หรือลบไม่ได้ (trigger ในฐานข้อมูล) ผู้เรียก tool เก็บเป็น HMAC hash
- เอกสารภายใน (`is_public = false`) ไม่ถูกค้นหา ไม่อยู่ใน llms.txt หรือ sitemap
- นำเข้าหน้าเว็บ: https เท่านั้น, โดเมนตาม allowlist, ปฏิเสธที่อยู่ภายใน, ไม่ตาม redirect, จำกัดขนาดและเวลา
- CSP `default-src 'self'`, X-Frame-Options, nosniff, หน้า `/me` `/admin` ไม่ cache และ noindex

## งานถัดไป

- OAuth 2.1 สำหรับ MCP (ให้ Claude.ai / ChatGPT ใช้ tools ใบสมัครได้โดยไม่ต้องคัดลอก token)
- ใช้ embedding model จริงแทน n-gram เมื่อได้ API key ของบริษัท
- นำเข้าข้อมูลจริงจากเว็บไซต์มหาวิทยาลัย (เมื่อได้รับอนุญาต) และเชื่อมระบบรับสมัครจริง
- CI/CD (GitHub Actions) และ deploy ขึ้น Cloud
- ชุดคำถามวัดผลก่อน-หลัง กับ ChatGPT, Gemini, Claude
- ขยาย tools สำหรับนักศึกษา อาจารย์ ผู้บริหาร
