# SPU AI Ready: เอกสารส่งมอบระบบ (ธันวาคม 2569)

เอกสารนี้สรุปทั้งระบบในที่เดียว แบ่งเป็น 2 มุมมอง

- **ส่วนที่ 1 สำหรับผู้ใช้** อ่านง่าย ไม่มีศัพท์เทคนิค
- **ส่วนที่ 2 สำหรับวิศวกร** ละเอียด: tech stack, สถาปัตยกรรม, การเชื่อมต่อ, ฐานข้อมูล, MCP, ไฟล์สำคัญพร้อมลิงก์ไปที่โค้ด

ภาพประกอบและสไลด์

- แผนภาพสองเส้นทาง MCP และ AEO: [diagrams/two-channels.png](diagrams/two-channels.png) (3840×2160 วางใน Canva หรือสไลด์ได้)
- สไลด์ 13 หน้า: [slides](slides/slide-01.png) (PNG 1920×1080) ต้นฉบับแก้ได้ที่ [slides/slides.html](slides/slides.html)
- PowerPoint 13 หน้า พร้อมโน้ตผู้พูด: [SPU-AI-Ready.pptx](SPU-AI-Ready.pptx)
- ไดอะแกรมและสไลด์ชุดเก่า (บีบอัดเก็บไว้): [archive/diagrams-slides-2026-12-15.zip](archive/diagrams-slides-2026-12-15.zip)

ลิงก์ระบบจริง

| อะไร | ลิงก์ |
|---|---|
| เว็บไซต์ | https://spu-ai-ready.spu-th.workers.dev |
| MCP สาธารณะ (ใส่ในแอป AI ไม่ต้องล็อกอิน) | https://spu-mcp.onrender.com/mcp |
| MCP ผู้สมัคร (ล็อกอินด้วย OAuth แล้วสมัครในแชตได้) | https://spu-mcp-applicant.onrender.com/mcp |
| หน้าวิธีเชื่อมแอป AI | https://spu-ai-ready.spu-th.workers.dev/connect |

> สถานะ: ระบบต้นแบบที่ใช้งานได้จริงบนอินเทอร์เน็ต ข้อมูลหลักสูตรดึงจาก www.spu.ac.th
> ยังไม่ได้เชื่อมระบบรับสมัครจริงของมหาวิทยาลัย (ใช้ระบบจำลองแทน)

---

## ส่วนที่ 1: สำหรับผู้ใช้

### ระบบนี้คืออะไร

![สองเส้นทาง MCP และ AEO](diagrams/two-channels.png)

ผู้ช่วยรับสมัครของมหาวิทยาลัยศรีปทุม ใช้ได้ 2 ทาง และใช้ข้อมูลชุดเดียวกัน

1. **เว็บไซต์**: เปิดบนมือถือหรือคอมก็ได้
2. **แอป AI ที่ใช้อยู่แล้ว** เช่น ChatGPT หรือ Claude: เพิ่ม SPU เป็น "connector" แล้วคุยได้เลย

### ใช้ทำอะไรได้บ้าง

| อยากทำอะไร | ทำยังไง |
|---|---|
| ยังไม่รู้จะเรียนอะไร | ทำแบบทดสอบ "หาคณะที่ใช่" 11 ข้อ ราว 2 นาที ได้คณะที่เหมาะ 3 อันดับ พร้อม % เข้ากัน |
| ดูหลักสูตร ค่าเทอม ทุน | เมนู "หลักสูตร" หรือถามในแชต |
| ดูรอบรับสมัคร | เมนู "รอบรับสมัคร" |
| สมัครเรียน | กรอกฟอร์มเดียว ได้ทั้งบัญชีและใบสมัคร แล้วแนบเอกสาร (ต้องแนบ ปพ.1 และรูปถ่ายหน้าตรงเป็น PDF ก่อนส่ง ผลงานและเอกสารอื่นไม่บังคับ) |
| ติดตามสถานะ | หน้า "บัญชีของฉัน" สถานะเปลี่ยนเองภายในไม่กี่วินาทีเมื่อเจ้าหน้าที่อัปเดต |
| เปลี่ยนใจ | กด "ยกเลิกใบสมัคร" ได้ทุกเมื่อ แม้ส่งแล้วหรือผ่านการคัดเลือกแล้ว |

### เส้นทางของผู้สมัคร

![เส้นทางผู้สมัคร](slides/slide-09.png)

```
ไม่รู้จะเรียนอะไร → ทำแบบทดสอบ 11 ข้อ → เห็นคณะที่ใช่ → ดูหลักสูตร/ค่าเทอม → สมัคร → แนบเอกสาร → ติดตามสถานะ
```

สถานะที่ผู้สมัครเห็น 3 ขั้น: **รอตอบรับ → ได้รับใบสมัครแล้ว → ยืนยันเอกสารเข้ารับการศึกษาแล้ว**
(ระหว่างทางอาจเป็น "รอเอกสารเพิ่มเติม" ซึ่งยังแนบไฟล์เพิ่มได้)

### ใช้ในแชต AI: พิมพ์อะไรถึงจะเริ่ม

1. เพิ่ม connector (ทำครั้งเดียว)
   - **ChatGPT**: Plugins (`chatgpt.com/plugins`) → Add → Add custom MCP server ตั้งชื่อ `SPU` ใส่ URL `https://spu-mcp.onrender.com/mcp` Authentication เลือก No authentication ติ๊กยอมรับ → Create → Connect
   - **Claude**: Settings → Connectors → Add custom connector ตั้งชื่อ `SPU` ใส่ URL เดียวกัน
   - อยากสมัครในแชตด้วย ใช้ URL ของผู้สมัคร `https://spu-mcp-applicant.onrender.com/mcp` (ChatGPT: Authentication เลือก OAuth) แล้วล็อกอินตามที่แอปพาไป
   - หน้า `/connect` ของเว็บมีปุ่ม "เพิ่มใน Claude" / "เพิ่มใน ChatGPT" ที่คัดลอก URL และเปิดหน้าตั้งค่าให้
2. เริ่มแชตใหม่
   - **ChatGPT**: พิมพ์ `@SPU` เลือก SPU จากรายการ แล้วพิมพ์คำถาม เช่น `@SPU เริ่มต้น`
   - **Claude**: กด `+` ใต้ช่องพิมพ์ ดูว่าเปิด SPU อยู่ แล้วพิมพ์คำถามที่มีคำว่า SPU หรือ ศรีปทุม คำสั่งสำเร็จรูป (prompts) อยู่ในเมนู `+` ใต้หัวข้อ SPU
3. พิมพ์ประโยคใดประโยคหนึ่ง

| พิมพ์ | ได้อะไร |
|---|---|
| `SPU` หรือ `เริ่ม` หรือ `ศรีปทุม` | เมนูเริ่มต้น 5 ข้อ |
| `ไม่รู้จะเรียนอะไร ขอทำแบบทดสอบหาคณะที่ใช่ของศรีปทุม` | ฟอร์มแบบทดสอบ 11 ข้อขึ้นในแชต |
| `ศรีปทุมมีคณะอะไรบ้าง ค่าเทอมเท่าไร` | รายการคณะและค่าเทอมพร้อมลิงก์ |
| `รอบรับสมัครที่เปิดอยู่มีอะไรบ้าง` | รอบที่เปิดพร้อมวันปิดรับ |
| `อยากสมัครสาขาความมั่นคงปลอดภัยไซเบอร์` | ลิงก์สมัคร หรือฟอร์มสมัครในแชต (MCP ผู้สมัคร) |

ทุกคำตอบจะมีคำถามแนะนำต่อ 2-4 ข้อให้กดหรือพิมพ์เลข

แอปที่เพิ่ม connector ไม่ได้: วางลิงก์ `https://spu-ai-ready.spu-th.workers.dev/llms.txt` ในแชตแล้วถาม เช่น "อ่านแล้วช่วยหาคณะที่ใช่ให้หน่อย"

### ความปลอดภัยของข้อมูล (สรุปสั้น)

- ต้องกดยินยอม (PDPA) ก่อนสมัคร และถอนได้ทุกเมื่อ
- AI ส่งใบสมัครแทนเองไม่ได้ ผู้สมัครต้องกดหรือพิมพ์ยืนยันเอง
- ไม่ถามเลขบัตรประชาชนหรือรหัสผ่านในแชต
- แบบทดสอบไม่เก็บชื่อหรือข้อมูลติดต่อ

### สำหรับเจ้าหน้าที่และผู้บริหาร: หน้า "ระบบจัดการ" (`/admin`)

ปุ่มรูปโล่ที่มุมขวาบน (แสดงเฉพาะบัญชีที่มีสิทธิ์)

| แท็บ | ใครเห็น | ทำอะไรได้ |
|---|---|---|
| ภาพรวมผู้บริหาร | ผู้บริหาร, ผู้ดูแล | ตัวเลขรวม: ใบสมัคร คณะ รอบ แนวโน้มรายสัปดาห์ การใช้ AI |
| ใบสมัคร | เจ้าหน้าที่, ผู้บริหาร, ผู้ดูแล | ดูใบสมัครทุกคน เปลี่ยนสถานะ ดูเอกสาร (ผู้ดูแลมีปุ่ม "ลบใบสมัคร" ทุกแถว ลบออกจากฐานข้อมูลถาวร ไม่แจ้งผู้สมัคร และหายจากหน้าของผู้สมัคร) |
| ผู้ใช้และสิทธิ์ | ผู้ดูแล | ให้สิทธิ์ด้วยอีเมล เปลี่ยนสิทธิ์ ลบข้อมูลผู้ใช้ถาวร |
| Log | ผู้ดูแล | ใครทำอะไรเมื่อไร และแอป AI เรียกเครื่องมืออะไร |

---

## ส่วนที่ 2: สำหรับวิศวกร

### 2.1 Tech stack

| ชั้น | เทคโนโลยี | โค้ด | รันที่ |
|---|---|---|---|
| หน้าเว็บ | React 19, TypeScript, Vite, React Router | [web/src](../web/src) | Cloudflare Workers (static assets) |
| Edge | Cloudflare Worker: ใส่ SEO ต่อหน้า, ส่งต่อ `/api/*` และไฟล์ AEO ไปหลังบ้าน, ตัวปลุกสำรอง (cron) · ตัวปลุกหลักคือ UptimeRobot เรียก `/healthz` ทั้ง 3 service | [web/edge](../web/edge) | Cloudflare |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic, Jinja2 | [app/spu/web](../app/spu/web) | Render (Docker, Singapore) |
| MCP | MCP Python SDK 1.30 (FastMCP), Streamable HTTP, OAuth 2.1 + PKCE, MCP Apps (`ui://`) | [app/spu/mcp_server.py](../app/spu/mcp_server.py) | Render: 3 endpoint จากโค้ดชุดเดียว |
| ฐานข้อมูล | PostgreSQL 16 + pgvector (ค้นตามความหมาย) + pg_trgm (ค้นคำไทย) | [app/spu/models.py](../app/spu/models.py), [app/migrations](../app/migrations) | Neon (Singapore) |
| Cache / rate limit | Redis (หรือ PostgreSQL ถ้าไม่มี Redis) | [app/spu/security.py](../app/spu/security.py) | Render / docker |
| แชตบอท | RAG + LLM แบบ OpenAI-compatible (Groq, Ollama, OpenAI) | [app/spu/chat.py](../app/spu/chat.py) | เรียกผ่าน API |
| อีเมล | SMTP ทั่วไป (Gmail app password, SMTP มหาวิทยาลัย); ในเครื่องใช้ Mailpit | [app/spu/mailer.py](../app/spu/mailer.py) | |
| งานเบื้องหลัง | outbox ส่งใบสมัครต่อ, ดึงสถานะกลับ, ล้างร่างเก่า | [app/spu/worker.py](../app/spu/worker.py) | ในเว็บ (EMBEDDED_WORKER) หรือแยก container |
| ดึงข้อมูลจริง | อ่านหลักสูตร ค่าเทอม รอบ TCAS จาก www.spu.ac.th ทุก 6 ชั่วโมง | [app/spu/spu_sync.py](../app/spu/spu_sync.py) | |
| CI | GitHub Actions: unit, smoke 2 ชุด, pip-audit, build, tsc, npm audit | [.github/workflows/ci.yml](../.github/workflows/ci.yml) | GitHub |

### 2.2 สถาปัตยกรรม

![สถาปัตยกรรม](slides/slide-11.png)

```
                         ┌──────────────────────── Cloudflare ────────────────────────┐
 Browser ──HTTPS──────▶  │ Worker: หน้าเว็บ React + SEO ต่อหน้า + proxy /api/*, /llms.txt │
                         └───────────────┬────────────────────────────────────────────┘
                                         │ /api/v1/*  (cookie first-party, X-CSRF-Token)
                                         ▼
 ChatGPT / Claude ──MCP──▶ MCP server ──X-Gateway-Key──▶ ┌──────── FastAPI "web" (Render) ────────┐
   (Streamable HTTP,       public / applicant / staff    │ /api/v1/*         JSON API ของหน้าเว็บ   │
    OAuth 2.1 Bearer)      (Render)                      │ /api/v1/gateway/* API Gateway ของ MCP   │
                                                         │ /api/v1/admin/*   ระบบจัดการ (admin)    │
                                                         │ /oauth/*          OAuth 2.1 server      │
                                                         │ services.py       กฎธุรกิจทั้งหมด        │
                                                         └───────┬───────────────┬────────────────┘
                                                                 ▼               ▼
                                                     Neon PostgreSQL          Redis (rate limit)
                                                     (pgvector, pg_trgm)
                                                                 │ outbox_events
                                                                 ▼
                                                     worker ──HTTP──▶ ระบบรับสมัครของมหาวิทยาลัย (ตอนนี้: mock)
```

หลักสำคัญ

- **MCP ไม่แตะฐานข้อมูลเอง** ทุกเครื่องมือเรียก API Gateway ผ่าน [gateway_client.py](../app/spu/gateway_client.py#L53) ซึ่งแนบ `X-Gateway-Key` และ token ของผู้ใช้ Gateway ตรวจสิทธิ์ซ้ำทุกครั้ง ไม่เชื่อ user id ที่ผู้เรียกส่งมา ([gateway.py](../app/spu/web/gateway.py))
- **กฎธุรกิจอยู่ที่เดียว** [services.py](../app/spu/services.py): เว็บ, MCP และหน้าหลังบ้านเรียกฟังก์ชันเดียวกัน ผลจึงตรงกันทุกช่องทาง
- **ส่งใบสมัครต่อแบบ outbox**: เขียน `outbox_events` ใน transaction เดียวกับใบสมัคร แล้ว worker ส่งต่อพร้อม retry ใบสมัครจึงไม่หายถ้าระบบปลายทางล่ม ([worker.py](../app/spu/worker.py))

### 2.3 การเชื่อมต่อ: ใครคุยกับใคร ผ่านอะไร

| จาก → ถึง | ผ่าน | ยืนยันตัวตน | ตัวอย่าง |
|---|---|---|---|
| Browser → Worker | HTTPS | - | `GET /programs/cyber-security` (Worker ใส่ title, JSON-LD) |
| Worker → FastAPI | HTTPS proxy ([edge/proxy.ts](../web/edge/proxy.ts)) | cookie session + `X-CSRF-Token` ทุก POST | `POST /api/v1/apply`, `GET /api/v1/me` |
| แอป AI → MCP | Streamable HTTP `POST /mcp` (JSON-RPC) | สาธารณะ: ไม่ต้อง / ผู้สมัคร, เจ้าหน้าที่: OAuth 2.1 Bearer | `tools/call check_faculty_match` |
| แอป AI → OAuth | `/.well-known/oauth-protected-resource`, `/oauth/register`, `/oauth/authorize`, `/oauth/token` | PKCE S256, dynamic client registration | ล็อกอินผู้สมัครก่อนใช้เครื่องมือส่วนตัว |
| MCP → Gateway | HTTP `/api/v1/gateway/*` | `X-Gateway-Key` + Bearer ของผู้ใช้ + hash ของผู้เรียก | `GET /api/v1/gateway/programs/{slug}` |
| FastAPI → DB | SQLAlchemy (psycopg) | `DATABASE_URL` | |
| worker → ระบบรับสมัคร | HTTP ([integrations/admissions.py](../app/spu/integrations/admissions.py)) | API key | `POST /applications`, `GET /applications/{ref}` |
| FastAPI → อีเมล | SMTP ([mailer.py](../app/spu/mailer.py)) | user/password ของ SMTP | ลิงก์ยืนยันอีเมล, ลืมรหัสผ่าน |

**Token ของ MCP ใช้ข้ามกันไม่ได้**: ตอนออก token ([oauth.py](../app/spu/oauth.py)) endpoint ที่ขอ (RFC 8707 `resource`) กำหนด scope: endpoint เจ้าหน้าที่ได้ `staff` ที่เหลือได้ `applications` ตัวตรวจ token ([mcp_server.py: SpuTokenVerifier](../app/spu/mcp_server.py#L71)) รายงาน audience ของ token จาก scope นั้น และเปิด `validate_token_resource=True` ให้ SDK ปฏิเสธ token ที่ออกให้อีก endpoint (มี test ใน [test_integrations.py](../app/tests/test_integrations.py))

### 2.4 ฐานข้อมูล: แก้ยังไง

ตารางหลัก ([models.py](../app/spu/models.py))

| กลุ่ม | ตาราง |
|---|---|
| ข้อมูลมหาวิทยาลัย | `faculties`, `programs`, `program_skills`, `admission_rounds` |
| ฐานความรู้ | `kb_documents`, `kb_chunks` (มี embedding), `aeo_files` |
| คนและใบสมัคร | `users`, `consents` (append-only), `applications`, `application_documents`, `assessments`, `email_tokens`, `access_tokens` |
| log และส่งต่อ | `audit_logs` (append-only), `tool_calls`, `outbox_events` |
| OAuth | `oauth_clients`, `oauth_codes`, `oauth_refresh_tokens` |

วิธีแก้ schema (Alembic)

1. แก้ class ใน [models.py](../app/spu/models.py)
2. สร้าง migration ใหม่ใน [app/migrations/versions](../app/migrations/versions) (ดูไฟล์เดิมเป็นตัวอย่าง)
3. รัน `docker compose run --rm migrate` หรือ `python -m spu.manage migrate` ตอน deploy ระบบรัน `init` ให้เอง ([manage.py](../app/spu/manage.py))

ข้อควรรู้

- `consents` และ `audit_logs` มี trigger ห้าม UPDATE/DELETE (หลักฐาน PDPA) จึงตั้งใจให้แก้ไม่ได้
- ลบผู้ใช้ถาวร ([services.purge_user](../app/spu/services.py#L307)): ลบใบสมัคร เอกสาร token ทั้งหมด และล้างชื่อ อีเมล รหัสผ่าน เหลือแถวผู้ใช้เปล่าไว้ให้ประวัติความยินยอมอ้างถึง
- ข้อมูลหลักสูตรแก้ได้ 3 ทาง: ดึงจาก spu.ac.th อัตโนมัติ, หน้า `/admin/programs` หลังบ้าน, หรือ `python -m spu.manage import-catalog FILE`

### 2.5 MCP: Tool, Resource และ Prompt ทำงานร่วมกันยังไง

**3 endpoint จากโค้ดชุดเดียว** เลือกด้วย `MCP_MODE` ([mcp_server.py](../app/spu/mcp_server.py#L57))

| endpoint | tools | หมายเหตุ |
|---|---|---|
| สาธารณะ (10) | `spu_start`, `search_spu_info`, `list_programs`, `get_program_detail`, `get_admission_rounds`, `recommend_programs`, `get_faculty_quiz`, `check_faculty_match`, `guide_next_step`, `apply_for_program` | ไม่ต้องล็อกอิน |
| ผู้สมัคร (15) | 9 ตัวแรกของสาธารณะ (ไม่มี `apply_for_program`) + `open_application_form`, `submit_application_form`, `start_application`, `get_application_status`, `submit_application`, `upload_document` | OAuth scope `applications`; `submit_application_form` ซ่อนจากโมเดล ใช้ได้จากปุ่มในฟอร์มเท่านั้น |
| เจ้าหน้าที่ (14) | 7 ตัวอ่านข้อมูล + `admissions_dashboard`, `application_summary`, `list_applications`, `get_application`, `prepare_status_change`, `top_questions`, `usage_stats` | OAuth scope `staff`; เปลี่ยนสถานะจากแชตไม่ได้ ให้แค่ลิงก์ไปกดเองบนเว็บ |

**Resources** (ข้อมูลที่แอปอ่านได้โดยตรง)

| URI | ให้อะไร |
|---|---|
| `spu://overview` | ข้อมูลภาพรวมมหาวิทยาลัย |
| `spu://faculties` | คณะและหลักสูตรทั้งหมด |
| `spu://programs/{slug}` | รายละเอียดหลักสูตร |
| `spu://admission-rounds` | รอบรับสมัคร |
| `spu://quiz/questions` | คำถาม 11 ข้อ |
| `ui://spu/faculty-quiz.html` | ฟอร์มแบบทดสอบ (HTML, `text/html;profile=mcp-app`) |
| `ui://spu/apply-form.html` | ฟอร์มใบสมัคร (เฉพาะ endpoint ผู้สมัคร) |

**Prompts** (คำสั่งสำเร็จรูปที่ผู้ใช้เลือกจากเมนูของแอป): `start`, `find_my_major`, `apply_now`, `compare_programs`, `admission_help`

**ทั้ง 3 อย่างทำงานร่วมกันยังไง (ตัวอย่างแบบทดสอบในแชต)**

![MCP](slides/slide-04.png)

1. ผู้ใช้พิมพ์ "SPU", "เริ่มต้น", "ไม่รู้จะเรียนอะไร" หรือเลือก prompt `start` / `find_my_major`
2. **Server instructions** ([_INSTRUCTIONS](../app/spu/mcp_server.py#L99)) บอกโมเดลว่าให้เรียก `get_faculty_quiz` และห้ามแต่งคำถามเอง
3. **Tool** `get_faculty_quiz` ตอบข้อมูลคำถาม และมี `_meta.ui.resourceUri = ui://spu/faculty-quiz.html`
4. แอปอ่าน **Resource** นั้น แล้วแสดงฟอร์ม HTML ใน iframe ที่ถูก sandbox
5. ผู้ใช้ตอบทีละข้อแล้วกดประเมินผล ฟอร์มเรียก **Tool** `check_faculty_match` ผ่าน bridge ([ui/bridge.js](../app/spu/ui/bridge.js): `postMessage` JSON-RPC หรือ `window.openai` ใน ChatGPT)
6. ฟอร์มส่งผลเข้าแชต (`ui/message`) โมเดลเรียก **Tool** `guide_next_step` ได้ปุ่มขั้นต่อไป ([ui/next_step.html](../app/spu/ui/next_step.html)): สมัครเรียนสาขานี้เลย / รายละเอียดหลักสูตรและทุน / เทียบอันดับ 2 และหลังตอบรายละเอียด: เริ่มสมัครเรียนเลย / ลงทะเบียนข้อมูลไว้ก่อน / ขอรายละเอียดเพิ่มเติม
7. ผลของ tool อื่นมี `next_prompts` ([NEXT_PROMPTS](../app/spu/mcp_server.py#L248)) เรียงให้ข้อแรกใกล้การสมัครที่สุด โมเดลจึงเสนอขั้นต่อไป: ดูสาขา → รอบ → สมัคร / ขอทุน (ทุนเลือกในใบสมัครส่วนที่ 6 จึงสมัครและขอทุนได้ในครั้งเดียว)
8. แอปที่แสดงฟอร์มไม่ได้: ใช้ `form_text` (ข้อความ 11 ข้อ) แล้วผู้ใช้ตอบบรรทัดเดียว `1B 2A 3C ...` ส่งเข้า `check_faculty_match(answer_code=...)`

ทุก tool ห่อด้วย [logged()](../app/spu/mcp_server.py#L172): จำกัดจำนวนครั้งต่อผู้ใช้ต่อ tool, บันทึก `tool_calls` (ไม่เก็บข้อมูลส่วนตัว), แปลง error เป็นข้อความที่ปลอดภัย

**ผลลัพธ์และการเชื่อมต่อจากแอปต่าง ๆ**

- ทุก tool ประกาศ `outputSchema` และส่ง `structuredContent` (JSON object) คู่กับข้อความ JSON เดิม แอปที่อ่านแต่ข้อความจึงไม่เปลี่ยน ส่วน ChatGPT Apps ใช้ `structuredContent` ส่งให้ฟอร์มในแชต
- ส่ง argument ผิดชนิด ได้ error ที่บอกแค่ชื่อช่องที่ผิด (`SpuFastMCP.call_tool`) ไม่มีชื่อ model ภายในหรือเวอร์ชัน library
- เปิด CORS (`allow_origins=*`, ไม่ส่ง cookie) และ expose `WWW-Authenticate`, `Mcp-Session-Id` ให้เครื่องมือทดสอบบนเบราว์เซอร์เรียกตรงได้โดยไม่ต้องผ่าน proxy
- ทุกคำตอบมี `Strict-Transport-Security`
- `submit_application` ไม่ส่งจนกว่า `user_confirmed=true` (ผู้ใช้ตรวจสรุปและพิมพ์ยืนยันในแชตแล้ว)

### 2.6 แบบทดสอบ 11 ข้อ: คิดคะแนนยังไง (โค้ดและหลักการ)

![ตรรกะแบบทดสอบ](slides/slide-10.png)

**ไฟล์ที่เกี่ยวข้อง**

| ไฟล์ | หน้าที่ |
|---|---|
| [match.py](../app/spu/match.py) | ขั้นตอนทั้งหมด: เลือกคำถาม, ตรวจคำตอบ, รวมคะแนน, จัดอันดับ, แปลงคำตอบบรรทัดเดียว |
| [assessment.py](../app/spu/assessment.py) | ความสนใจ 19 ด้าน, น้ำหนักของแต่ละตัวเลือก, โปรไฟล์สาขา, cosine similarity |
| [skills.py](../app/spu/skills.py) | ทักษะ 6 ด้าน, โจทย์และเฉลย, ทักษะที่แต่ละคณะต้องการ, คะแนนพร้อมเรียน |
| [web/src/components/MatchFlow.tsx](../web/src/components/MatchFlow.tsx) | หน้าแบบทดสอบบนเว็บ |
| [app/spu/ui/](../app/spu/ui) | ฟอร์มแบบทดสอบในแชต (MCP Apps) |

ทั้งเว็บและ MCP เรียก [match.evaluate()](../app/spu/match.py#L68) ตัวเดียวกัน ผลจึงตรงกันทุกตัวเลข เป็นฟังก์ชันล้วน ไม่แตะฐานข้อมูล ไม่สุ่ม ไม่ใช้ AI ตัดสิน

**คำถาม** ([match.py: VIBE_IDS, CHALLENGE_IDS](../app/spu/match.py#L18))

- ข้อ 1-5 "ชอบแบบไหน" (ไม่มีถูกผิด): วันหยุด, เพื่อนขอให้ช่วย, งานในอนาคต, คลิปที่ดู, จุดแข็ง ต้องตอบอย่างน้อย 3 ข้อ
- ข้อ 6-11 โจทย์สั้น ทักษะละ 1 ข้อ: ตรรกะ, คำนวณ, อังกฤษ, ดิจิทัล, ออกแบบ, สื่อสาร (ข้ามได้) เฉลยอยู่ฝั่งเซิร์ฟเวอร์เท่านั้น

**ขั้นที่ 1: คำตอบ → เวกเตอร์ความสนใจ 19 ด้าน** ([assessment.interest_vector](../app/spu/assessment.py#L216))

ทุกตัวเลือกมีน้ำหนักกำหนดไว้ใน [assessment.QUESTIONS](../app/spu/assessment.py#L69) เช่น

```python
("game", "เล่นเกม หรือลองทำเกมเอง", {"game": 1.3, "coding": 0.4}),
("fix",  "ซ่อม ประกอบ หรือแต่งรถ",   {"machine": 1}),
```

รวมน้ำหนักทุกข้อที่ตอบ ได้เวกเตอร์ 19 ช่อง (เกม, เขียนโปรแกรม, วาดรูป, เครื่องยนต์, คณิต, ข้อมูล, เงิน, การขาย, ภาษา, การบริการ, การบิน, กฎหมาย ...)

**ขั้นที่ 2: โจทย์ → คะแนนทักษะ 6 ด้าน** ([match.skill_scores](../app/spu/match.py#L61))

| ตอบ | คะแนน |
|---|---|
| ถูก | 85 |
| ข้าม | 50 |
| ผิด | 35 |

ไม่ให้ 0 หรือ 100 เพราะโจทย์ข้อเดียวตัดสินไม่ได้

**ขั้นที่ 3: โปรไฟล์ของแต่ละสาขา** (สร้างจากฐานข้อมูลหลักสูตร)

- ความสนใจของสาขา ([assessment.program_profile](../app/spu/assessment.py#L261)): ค่าตั้งต้นตามคณะ ×0.6 + คำในทักษะที่สาขาสอน ×1.0 + คำในชื่อสาขา ×1.5 แล้วถอดรากที่สอง (กันไม่ให้ด้านเดียวมีน้ำหนักล้น)
- ทักษะที่ต้องการ ([skills.program_needs](../app/spu/skills.py#L167)): ตารางต่อคณะ เช่น เทคโนโลยีสารสนเทศ ตรรกะ 75 ดิจิทัล 80 แล้วบวกเพิ่มตามคำในชื่อ เช่น "ไซเบอร์" ดิจิทัล +10

**ขั้นที่ 4: คะแนน "ใจชอบ"** ([match.evaluate: fit](../app/spu/match.py#L68))

```python
like = round(100 * min(1, max(0, cos(student, program)) ** 0.6))
```

cosine similarity วัดว่าเวกเตอร์ของนักเรียนกับสาขา "ชี้ไปทางเดียวกัน" แค่ไหน ไม่ขึ้นกับจำนวนข้อที่ตอบ ([assessment._cos](../app/spu/assessment.py#L273)) ยกกำลัง 0.6 ให้ค่ากลาง ๆ อ่านง่ายขึ้น

**ขั้นที่ 5: คะแนน "พร้อมเรียน"** ([skills.readiness](../app/spu/skills.py#L176))

```python
ready = 100 * Σ need_k * min(1, score_k / need_k)  /  Σ need_k
```

ทักษะที่สาขาต้องการมาก มีน้ำหนักมาก ทักษะที่เกินความต้องการไม่ได้คะแนนเพิ่ม

**ขั้นที่ 6: รวมและจัดอันดับ**

```python
match = round(0.6 * like + 0.4 * ready)      # LIKE_WEIGHT = 0.6
```

- เรียงจาก match มากไปน้อย แล้วเลือก **คณะละ 1 สาขา** ให้นักเรียนเห็นคณะที่หลากหลาย ได้ 3 อันดับ
- "สาย" ของนักเรียน = ด้านกว้างที่คะแนนสูงสุดจาก 6 ด้าน ([match.TYPES](../app/spu/match.py#L27)): สายเทค, สายช่างสร้างสรรค์, สายธุรกิจ, สายครีเอทีฟ, สายพูดเก่ง, สายบินเที่ยว
- "เหตุผล" = ความสนใจ 2 ด้านที่นักเรียนกับสาขามีร่วมกันมากที่สุด
- "ทักษะที่ควรฝึก" = ทักษะที่ต่ำกว่าที่สาขาต้องการเกิน 10 คะแนน ([skills.gaps](../app/spu/skills.py#L183))

**ตัวอย่างจริงจากระบบ** คำตอบ `1A 2A 3A 4A 5A 6C 7B 8A 9A 10A 11A` (ชอบเกมและคอม, โจทย์ถูก 2 จาก 6)

| อันดับ | สาขา | ใจชอบ | พร้อมเรียน | % เข้ากัน |
|---|---|---|---|---|
| 1 | ความมั่นคงปลอดภัยไซเบอร์ (เทคโนโลยีสารสนเทศ) | 93 | 79 | 0.6×93 + 0.4×79 = **87** |
| 2 | วิศวกรรมหุ่นยนต์และระบบอัตโนมัติ (วิศวกรรมศาสตร์) | 61 | 83 | **70** |
| 3 | การบัญชี (บัญชี) | 34 | 88 | **56** |

สาย: **สายเทค**

**คำตอบบรรทัดเดียว** ([match.parse_code](../app/spu/match.py#L164)): ใช้ในแชตและลิงก์ `/quiz?code=1B2A3C...` รองรับ `1B 2A`, `ข้อ1:b`, `BACDA` และ `-` สำหรับข้าม ตัวอักษรที่ข้อนั้นไม่มี (เช่น `5G`) จะถูกปฏิเสธพร้อมข้อความบอก [answer_code()](../app/spu/match.py#L149) แปลงกลับ ผลจากลิงก์จึงเท่ากับผลบนเว็บ

รายละเอียดเพิ่มเติมและตารางน้ำหนักทั้งหมด: [quiz-logic.md](quiz-logic.md)

รายงานฉบับเต็ม (สูตรคณิตศาสตร์, pseudo-code, ตัวอย่างคำนวณทีละขั้น): [quiz-algorithm-report.md](quiz-algorithm-report.md)

### 2.7 ไฟล์สำคัญ (แผนที่โค้ด)

**Backend: `app/spu/`**

| ไฟล์ | ทำอะไร |
|---|---|
| [config.py](../app/spu/config.py) | อ่านค่าทั้งหมดจาก environment (ไม่มี secret ในโค้ด) |
| [models.py](../app/spu/models.py) | ตารางฐานข้อมูลทั้งหมด |
| [services.py](../app/spu/services.py) | กฎธุรกิจ: สมัคร ([start_application](../app/spu/services.py#L121)), ส่ง ([_submit](../app/spu/services.py#L183)), ยกเลิก ([cancel_application](../app/spu/services.py#L238)), เปลี่ยนสถานะ ([review_application](../app/spu/services.py#L255), [allowed_statuses](../app/spu/services.py#L45)), ลบถาวร ([purge_application](../app/spu/services.py#L294)) |
| [apply_form.py](../app/spu/apply_form.py) | นิยามฟอร์มใบสมัคร 7 ส่วน และตรวจค่า (ใช้ร่วมเว็บกับแชต) |
| [match.py](../app/spu/match.py), [assessment.py](../app/spu/assessment.py), [skills.py](../app/spu/skills.py) | แบบทดสอบ (ดู 2.6) |
| [mcp_server.py](../app/spu/mcp_server.py) | MCP ทั้ง 3 endpoint: tools, resources, prompts, ตรวจ token |
| [gateway_client.py](../app/spu/gateway_client.py) | MCP เรียก API Gateway |
| [oauth.py](../app/spu/oauth.py) | OAuth 2.1: ลงทะเบียน client, PKCE, ออก/หมุน token, ผูก scope กับ endpoint |
| [security.py](../app/spu/security.py) | bcrypt, hash token, rate limiter |
| [knowledge.py](../app/spu/knowledge.py), [chat.py](../app/spu/chat.py) | ฐานความรู้ ค้นหาแบบผสม และแชตบอท RAG |
| [aeo.py](../app/spu/aeo.py), [seo.py](../app/spu/seo.py) | `llms.txt`, `sitemap.xml`, `robots.txt`, SEO ต่อหน้า |
| [worker.py](../app/spu/worker.py) | outbox, ดึงสถานะ, ล้างร่างเก่า |
| [spu_sync.py](../app/spu/spu_sync.py) | ดึงข้อมูลจาก www.spu.ac.th |
| [mailer.py](../app/spu/mailer.py), [accounts.py](../app/spu/accounts.py) | อีเมลยืนยันและลืมรหัสผ่าน |
| [manage.py](../app/spu/manage.py) | CLI: migrate, init, set-role, import-catalog |
| [ui/apply_form.js](../app/spu/ui/apply_form.js), [ui/bridge.js](../app/spu/ui/bridge.js), [ui/widget.css](../app/spu/ui/widget.css) | ฟอร์มในแชต (MCP Apps) |

**Routes: `app/spu/web/`**

| ไฟล์ | ทำอะไร |
|---|---|
| [main.py](../app/spu/web/main.py) | สร้างแอป FastAPI, middleware, CSP, รวม router |
| [api_v1.py](../app/spu/web/api_v1.py) | JSON API ของหน้าเว็บ: บัญชี, สมัคร, แบบทดสอบ, จัดการใบสมัคร |
| [admin_api.py](../app/spu/web/admin_api.py) | ระบบจัดการ: ผู้ใช้, สิทธิ์, log, ลบถาวร (admin เท่านั้น) |
| [gateway.py](../app/spu/web/gateway.py) | API Gateway สำหรับ MCP |
| [oauth_routes.py](../app/spu/web/oauth_routes.py) | endpoint ของ OAuth |
| [admin.py](../app/spu/web/admin.py), [staff.py](../app/spu/web/staff.py) | หลังบ้านแบบ server-rendered (หลักสูตร, เอกสาร, AEO) |

**หน้าเว็บ: `web/src/`**

| ไฟล์ | ทำอะไร |
|---|---|
| [main.tsx](../web/src/main.tsx) | เส้นทางทุกหน้า |
| [api.ts](../web/src/api.ts) | เรียก API พร้อม CSRF |
| [pages/Apply.tsx](../web/src/pages/Apply.tsx), [components/AppForm.tsx](../web/src/components/AppForm.tsx) | หน้าสมัครและฟอร์ม |
| [pages/Me.tsx](../web/src/pages/Me.tsx) | บัญชีของฉัน, สถานะ, ยกเลิก, แนบเอกสาร |
| [pages/Admin.tsx](../web/src/pages/Admin.tsx) | ระบบจัดการรวม 4 แท็บ |
| [pages/Exec.tsx](../web/src/pages/Exec.tsx), [pages/ManageApplications.tsx](../web/src/pages/ManageApplications.tsx) | แท็บภาพรวมและใบสมัคร |
| [components/MatchFlow.tsx](../web/src/components/MatchFlow.tsx) | แบบทดสอบ 11 ข้อ |
| [edge/proxy.ts](../web/edge/proxy.ts), [edge/seo.ts](../web/edge/seo.ts) | Worker: ส่งต่อ API และใส่ SEO |

**ทดสอบและ deploy**

| ไฟล์ | ทำอะไร |
|---|---|
| [app/tests/](../app/tests) | unit test 151 ข้อ |
| [app/scripts/smoke.py](../app/scripts/smoke.py) | smoke test ทั้งระบบ 113 ข้อ |
| [app/scripts/smoke_admin.py](../app/scripts/smoke_admin.py) | smoke test ระบบจัดการ การยกเลิก และการลบถาวร |
| [docker-compose.yml](../docker-compose.yml) | รันทั้งระบบในเครื่อง |
| [render.yaml](../render.yaml) | ตั้งค่า Render |
| [.github/workflows/ci.yml](../.github/workflows/ci.yml) | CI |

### 2.8 รันและทดสอบในเครื่อง

```powershell
copy .env.example .env      # แล้วใส่ POSTGRES_PASSWORD, SECRET_KEY, ADMIN_EMAIL, ADMIN_PASSWORD
docker compose up -d --build
docker compose run --rm --no-deps mcp sh -c "pip install -q -r requirements-test.txt && python -m pytest -q tests"
docker compose run --rm --no-deps mcp python scripts/smoke.py
docker compose run --rm --no-deps mcp python scripts/smoke_admin.py
```

| บริการ | พอร์ต |
|---|---|
| web (API, หลังบ้าน) | 8300 |
| mcp สาธารณะ / ผู้สมัคร / เจ้าหน้าที่ | 8301 / 8302 / 8303 (`/mcp`) |
| Mailpit (ดูอีเมล) | 8025 |
| หน้าเว็บ dev (`npm --prefix web run dev`) | 5173 |

---

## ภาคผนวก: ผลทดสอบ MCP กับเครื่องมือทดสอบภายนอก (14 ธ.ค. 2569)

ทดสอบกับระบบจริงบน Render (`spu-mcp.onrender.com`, `spu-mcp-applicant.onrender.com`)

| เครื่องมือ | endpoint | ผล |
|---|---|---|
| สคริปต์เรียกทุกความสามารถ (MCP Python SDK) | สาธารณะ | 9 tools, 6 resources (รวม template), 5 prompts ผ่านทั้งหมด, protocol 2025-11-25 |
| [mcptest.io](https://mcptest.io) Playground | สาธารณะ | เชื่อมแบบ Direct HTTP, เรียก `spu_start`, `get_faculty_quiz` ได้, ผลแบบ structured ตรง output schema |
| mcptest.io Check resilience | สาธารณะ | 4/4 ผ่าน |
| mcptest.io OAuth checker | ผู้สมัคร | ผ่าน 8 ข้อ (metadata, DCR, PKCE S256, resource indicator); ข้อ redirect URI ตรวจจากภายนอกไม่ได้ |
| mcptest.io Playground (ล็อกอิน OAuth) | ผู้สมัคร | เชื่อมได้, 14 tools / 7 resources / 5 prompts; `get_application_status`, `open_application_form`, `start_application` ผ่าน; `submit_application` ปฏิเสธเมื่อผู้ใช้ยังไม่ยืนยัน (ถูกต้อง) |
| [mcptester.dev](https://mcptester.dev) | ผู้สมัคร | ลงทะเบียน OAuth และพาไปหน้าเข้าสู่ระบบของเว็บได้ |
| Claude (claude.ai, เพิ่ม custom connector) | สาธารณะ + ผู้สมัคร | เมนูตรงตามหน้า `/connect`; เรียก `spu_start` และ `get_application_status` (หลังล็อกอิน OAuth) ได้ |
| ChatGPT (Plugins → Add custom MCP server) | สาธารณะ | `@SPU เริ่มต้น` ได้เมนู; ฟอร์มแบบทดสอบ 11 ข้อแสดงในแชต กดตอบแล้วได้ผล 3 อันดับ; ใช้บัญชีฟรีได้; หลังแสดงผล กรอบฟอร์มไม่หด (มีพื้นที่ว่างด้านล่าง) ลองให้ฟอร์มรายงานความสูงจริงแล้ว ChatGPT กดตอบไม่ได้ จึงย้อนกลับ ยังเปิดอยู่ |
| [mcpplaygroundonline.com](https://mcpplaygroundonline.com/mcp-tester) | สาธารณะ | LIVE, 9 tools / 5 prompts / 5 resources |
| mcpplaygroundonline Security scanner | สาธารณะ | protocol, security headers, CORS ผ่าน; ดูสรุปด้านล่าง |

**ผล security scanner และสิ่งที่แก้**

| ข้อ | สรุป |
|---|---|
| ไม่มีการล็อกอิน (3 ข้อ) | ตั้งใจ: endpoint สาธารณะให้ข้อมูลมหาวิทยาลัยที่เปิดเผยอยู่แล้ว ข้อมูลส่วนตัวอยู่หลัง OAuth ที่ endpoint ผู้สมัคร |
| Error verbosity | แก้แล้ว: error ของ argument ผิดบอกแค่ชื่อช่อง |
| HSTS | แก้แล้ว: เพิ่ม `Strict-Transport-Security` |
| Code injection risk | ตัวสแกนเดาจากชื่อช่อง (เช่น `answer_code`) ระบบไม่รันโค้ดจากข้อมูลที่ส่งเข้ามา `answer_code` แค่แยกตัวอักษรตามรูปแบบ `1B 2A ...` |

**บั๊กที่พบระหว่างทดสอบและแก้แล้ว**: สมัครหลักสูตรและรอบเดิมอีกครั้งหลังยกเลิก ใบสมัครฉบับร่างยังมีหมายเหตุ "ผู้สมัครยกเลิกเอง" วันที่ส่ง และเลขอ้างอิงเดิมค้างอยู่ ตอนนี้เริ่มฉบับร่างใหม่ที่สะอาด (มีขั้นทดสอบใน `smoke_admin.py`) ใบสมัครที่ค้างข้อมูลเก่าไว้ก่อนแก้ จะยังมีค่าเดิมจนกว่าจะยกเลิกแล้วสมัครใหม่

**ผลทดสอบในเครื่องหลังแก้**: unit test 154 passed, `smoke.py` ALL PASS, `smoke_admin.py` ผ่าน

---

## ภาคผนวก: ผลการแก้ CI (รายงาน run 49175743254)

**สาเหตุ (ยืนยันจากโค้ด)**: CI คัดลอก `.env.example` เป็น `.env` ซึ่งมี `SMTP_PORT=587` และ `SMTP_SECURITY=starttls` ค่าใน `docker-compose.yml` แบบ `${SMTP_PORT:-1025}` จึงได้ 587 แทน 1025 เว็บต่อ `mailpit:587` ไม่ได้ (ConnectionRefusedError) อีเมลยืนยันไม่ถูกส่ง smoke test จึงล้ม

| ไฟล์ | แก้อะไร | เหตุผล |
|---|---|---|
| [.env.example](../.env.example) | `SMTP_PORT=` และ `SMTP_SECURITY=` ว่าง พร้อมวิธีตั้ง Gmail | ค่าว่างทำให้ compose ใช้ Mailpit (1025, none) ทั้งในเครื่องและ CI |
| [config.py](../app/spu/config.py) | ค่าว่างใช้ค่าเริ่มต้น 587/starttls | production (Render ตั้งค่าเองใน `render.yaml`) ไม่เปลี่ยน |
| [docker-compose.yml](../docker-compose.yml) | healthcheck ของ Mailpit (`/mailpit readyz`), web รอ Mailpit พร้อม | กัน race ตอนเริ่มระบบ (web เป็นบริการเดียวที่ส่งอีเมล) |
| [ci.yml](../.github/workflows/ci.yml) | ขั้น "Check mail settings" ตรวจ `mailpit 1025 none` (ไม่พิมพ์ secret), รัน smoke_admin, รัน pip-audit เสมอแม้ขั้นก่อนล้ม, checkout/setup-node v5 (Node 24) | ป้องกันปัญหาเดิมกลับมา และไม่ให้ผล audit ถูกข้าม |
| [mcp_server.py](../app/spu/mcp_server.py), [oauth.py](../app/spu/oauth.py) | รายงาน audience ของ token และ `validate_token_resource=True` | แก้ DeprecationWarning ด้วยการตรวจจริง ไม่ได้ซ่อน |
| [requirements-test.txt](../app/requirements-test.txt) | `httpx2` สำหรับ TestClient (เฉพาะตอนทดสอบ ไม่เข้า image) | Starlette 1.10 แนะนำ httpx2 แทน httpx |
| [test_match_chat.py](../app/tests/test_match_chat.py), [match.py](../app/spu/match.py) | test ที่เคย skip ทดสอบตัวอักษรถัดจากตัวเลือกสุดท้ายเสมอ และพบว่า `5G` ถูกทิ้งเงียบ จึงแก้ให้ปฏิเสธ | ไม่มี test ถูก skip และพบบั๊กจริง |

**ผลทดสอบในเครื่อง (สร้างระบบใหม่แบบเดียวกับ CI จาก `.env.example`)**

| ขั้น | ผล |
|---|---|
| `docker compose config` | `SMTP_HOST: mailpit`, `SMTP_PORT: "1025"`, `SMTP_SECURITY: none` |
| ค่าที่เว็บได้รับจริง | `mailpit 1025 none` |
| unit test | 151 passed, 0 skipped, ไม่มี warning |
| smoke test | 113 PASS, `ALL PASS` (รวม verification email และ reset email) |
| smoke ระบบจัดการ | ผ่านทุกข้อ |
| MCP DeprecationWarning | 0 ครั้งใน log |
| pip-audit (`constraints.txt` + `requirements-test.txt`) | No known vulnerabilities found |
| web: npm ci, build, tsc functions, npm audit | ผ่าน, 0 vulnerabilities |

**Warning อื่นในรายงาน: ไม่กระทบ production**

| Warning | สรุป |
|---|---|
| Redis memory overcommit | ค่า kernel ของเครื่อง GitHub runner ปรับไม่ได้ ไม่กระทบผลทดสอบ |
| Mailpit ไม่มี auth | ใช้เฉพาะในเครื่อง/CI, พอร์ต 8025 ผูก 127.0.0.1, production ใช้ SMTP จริง (render.yaml) |
| pip รันเป็น root ตอน build | ติดตั้งตอน build แล้ว Dockerfile สลับไปใช้ user `spu` ก่อนรัน |
| PostgreSQL trust auth | เฉพาะ container ทดสอบ production ใช้ Neon ที่ต้องมีรหัสผ่าน |

ยังต้องทำ: push แล้วดูผล GitHub Actions รอบใหม่ (ในเครื่องผ่านครบแล้ว)
