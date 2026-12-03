# SPU AI Ready Platform

พัฒนาโดย บริษัท ที.เอ.ไอ. โซลูชั่นเซอร์วิส จำกัด (T.A.I. Solution Service Co., Ltd.) ให้มหาวิทยาลัยศรีปทุม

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
| เว็บ (หน้าสาธารณะ, ผู้สมัคร `/me`, เจ้าหน้าที่ `/staff/applications`, ผู้ดูแล `/admin`) | http://localhost:8300 |
| MCP สาธารณะ (5 tools ไม่ต้องเข้าสู่ระบบ) | http://localhost:8301/mcp |
| MCP ผู้สมัคร (7 tools, OAuth 2.1 หรือ token ส่วนตัว) | http://localhost:8302/mcp |
| ระบบรับสมัครจำลอง (แทนระบบจริงตอนพัฒนา) | http://localhost:8310 |
| PostgreSQL 16 + pgvector | localhost:5433 (เฉพาะเครื่องนี้) |
| Redis 7 | localhost:6380 (เฉพาะเครื่องนี้) |

service อื่นที่ไม่มีหน้าเว็บ: `migrate` (รัน migration + ข้อมูลตัวอย่างแล้วจบ), `worker` (ส่งใบสมัครไประบบรับสมัคร
ดึงสถานะกลับ ลบฉบับร่างเก่า)

บัญชีผู้ดูแลสร้างตอนเริ่มระบบจาก `ADMIN_EMAIL` / `ADMIN_PASSWORD` ใน `.env`
ล้างข้อมูลทั้งหมดแล้วโหลดข้อมูลตัวอย่างใหม่: `docker compose down -v` แล้ว `up -d`

### ลองใช้ตามบทบาท

| บทบาท | ทำอย่างไร |
|---|---|
| ผู้สมัคร | สร้างบัญชีที่ `/register` > ยินยอม PDPA > สร้างใบสมัครฉบับร่าง > กดยืนยัน > ดูสถานะที่ `/me` |
| ผู้ดูแล | เข้าสู่ระบบด้วยบัญชีจาก `.env` > `/admin` |
| เจ้าหน้าที่ | ผู้ดูแลเปลี่ยนสิทธิ์บัญชีเป็น `staff` ที่ `/admin/users` หรือ `docker compose exec web python -m spu.manage set-role <อีเมล> staff` |

จำลองเจ้าหน้าที่รับสมัครเปลี่ยนสถานะในระบบจริง (worker ดึงกลับมาภายใน `STATUS_SYNC_S` วินาที):

```powershell
docker compose exec web python -c "import httpx,os;print(httpx.post('http://mock-admissions:8310/applications/ADM-2027-000001/status',json={'status':'accepted','note':'ยินดีด้วย'},headers={'Authorization':'Bearer '+os.environ['MOCK_ADMISSIONS_KEY']}).json())"
```

### คำสั่งดูแลระบบ

```powershell
docker compose exec web python -m spu.manage migrate          # migration ใหม่
docker compose exec web python -m spu.manage reindex          # หลังเปลี่ยน EMBEDDING_PROVIDER
docker compose exec web python -m spu.manage import-catalog /path/catalog.json
docker compose exec web alembic revision --autogenerate -m "อธิบายการเปลี่ยนแปลง"
```

### Deploy

ใช้ Cloudflare Tunnel: `docker compose --profile cloudflare up -d --build` ดูขั้นตอนเต็มที่ [docs/deploy-cloudflare.md](docs/deploy-cloudflare.md)
สัญญา API กับระบบรับสมัครจริงอยู่ที่ [docs/integration.md](docs/integration.md)

ใช้พอร์ตไม่ชนกับระบบ MES เดิม (1521, 5080, 8100, 8000, 3000) จึงเปิดพร้อมกันได้

## ทดสอบ

```powershell
docker compose run --rm --no-deps mcp python -m pytest -q tests      # unit tests
docker compose run --rm --no-deps mcp python scripts/smoke.py         # ทดสอบทั้งระบบ (ต้องเปิด stack ก่อน)
```

ทดสอบ tools ด้วยตัวเอง: `npx @modelcontextprotocol/inspector` เลือก Streamable HTTP ใส่ `http://localhost:8301/mcp`

## โครงสร้าง

```
spu-ai-ready/
  docker-compose.yml      db, redis, migrate, web, mcp, mcp-applicant, worker, mock-admissions, cloudflared
  docs/                   integration.md (สัญญา API ระบบรับสมัคร), deploy-cloudflare.md
  .github/workflows/      CI: unit tests + smoke test + pip-audit
  app/alembic.ini, app/migrations/   database migrations
  app/spu/
    config.py             ค่าจาก environment
    models.py             ตาราง 3 กลุ่ม: ข้อมูลมหาวิทยาลัย, ฐานความรู้, ข้อมูลบุคคลและ log
    embedding.py          embedding แบบ offline (character n-gram) ใช้กับภาษาไทยได้
    knowledge.py          แบ่ง chunk, hybrid search (vector + pg_trgm)
    recommend.py          แนะนำสาขาจากความสนใจ ทักษะ อาชีพ
    aeo.py                AEO Builder
    services.py           กติกาใบสมัคร, PDPA consent, token, audit
    ingest.py             นำเข้าหน้าเว็บ (กัน SSRF)
    mcp_server.py         SPU MCP Server (MCP_MODE=public 5 tools | applicant 7 tools + OAuth)
    oauth.py              OAuth 2.1 authorization server (PKCE S256, DCR, refresh rotation)
    integrations/         adapters: admissions (local | http), embeddings (ngram | openai-compatible)
    worker.py             outbox -> ระบบรับสมัคร, sync สถานะ, retention
    mock_admissions.py    ระบบรับสมัครจำลอง
    manage.py             CLI: migrate, init, reindex, set-role, import-catalog
    web/                  FastAPI + Jinja2 (public, account, oauth, staff, admin)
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
| `start_application` | ผู้สมัคร (8302) | สร้างฉบับร่าง + ลิงก์ยืนยัน 30 นาที |
| `get_application_status` | ผู้สมัคร (8302) | สถานะใบสมัครของตนเอง พร้อมหมายเหตุและเลขอ้างอิง |

ไม่มี tool ที่ส่งใบสมัครได้ ผู้ใช้ต้องเปิดลิงก์และกดยืนยันบนเว็บเอง

## ความปลอดภัย

- รหัสผ่าน bcrypt, session cookie แบบ httpOnly + SameSite=Lax (+Secure เมื่อ `COOKIE_SECURE=true`), CSRF token ทุกฟอร์ม
- rate limit ด้วย Redis: เข้าสู่ระบบ 10 ครั้ง/15 นาที, tools สาธารณะ 60/นาที, tools ใบสมัคร 10/นาที
- token ของ connector และลิงก์ยืนยันเก็บเป็น SHA-256 เท่านั้น แสดงค่าจริงครั้งเดียว ยกเลิกได้
- ต้องยินยอม PDPA ก่อนสร้าง token หรือใบสมัคร ประวัติความยินยอมเก็บแบบเพิ่มอย่างเดียว
- `tool_calls`, `audit_logs`, `consents` แก้หรือลบไม่ได้ (trigger ในฐานข้อมูล) ผู้เรียก tool เก็บเป็น HMAC hash
- เอกสารภายใน (`is_public = false`) ไม่ถูกค้นหา ไม่อยู่ใน llms.txt หรือ sitemap
- นำเข้าหน้าเว็บ: https เท่านั้น, โดเมนตาม allowlist, ปฏิเสธที่อยู่ภายใน, ไม่ตาม redirect, จำกัดขนาดและเวลา
- CSP `default-src 'self'`, X-Frame-Options, nosniff, หน้า `/me` `/admin` `/staff` `/oauth` ไม่ cache และ noindex
- OAuth 2.1: PKCE S256 บังคับ, code ใช้ครั้งเดียว 10 นาที, refresh token หมุนทุกครั้ง ใช้ซ้ำแล้วยกเลิกทั้งชุด,
  redirect URI ต้องเป็น https (http เฉพาะ localhost), หน้าอนุญาตมี CSRF และบอกว่าแอปทำอะไรได้/ไม่ได้
- สิทธิ์ 3 ระดับ applicant / staff / admin ตรวจที่ server ทุกหน้า เจ้าหน้าที่เปิดดูใบสมัครแล้วบันทึกใน audit log
- ลบบัญชีตาม PDPA (ยืนยันด้วยรหัสผ่าน): ลบชื่อ อีเมล ข้อมูลในใบสมัคร ยกเลิก token ทุกตัว
- ข้อมูลส่วนบุคคลใน outbox ถูกล้างทันทีหลังส่งสำเร็จ ฉบับร่างเกิน `DRAFT_RETENTION_DAYS` ถูกยกเลิกและล้างข้อมูล

## งานถัดไป

- ใช้ embedding model จริงแทน n-gram เมื่อได้ API key (`EMBEDDING_PROVIDER=openai` แล้ว `manage reindex`)
- นำเข้าข้อมูลจริงจากเว็บไซต์มหาวิทยาลัย (เมื่อได้รับอนุญาต) และเปลี่ยน `ADMISSIONS_API_URL` เป็นระบบรับสมัครจริง
- ยืนยันอีเมลตอนสมัคร และลืมรหัสผ่าน (ต้องมีบริการส่งอีเมล)
- ชุดคำถามวัดผลก่อน-หลัง กับ ChatGPT, Gemini, Claude
- ขยาย tools สำหรับนักศึกษา อาจารย์ ผู้บริหาร
