# เอกสารระบบและการเชื่อมต่อ SPU AI Ready

เอกสารนี้มี 2 ส่วน

- **ส่วน A** สำหรับผู้ใช้และผู้บริหาร: ใช้งานยังไง ไม่มีศัพท์เทคนิค
- **ส่วน B** สำหรับนักพัฒนา: stack, บริการ, การเชื่อมต่อ และความปลอดภัย

---

## ส่วน A: สำหรับผู้ใช้

![ใช้งานยังไง](diagrams/user-journey.png)

### เข้าได้ 2 ทาง ใช้ข้อมูลชุดเดียวกัน

| ทาง | เหมาะกับ | เริ่มยังไง |
|---|---|---|
| **เว็บไซต์** | ทุกคน ใช้ได้บนมือถือ, iPad และคอม | เปิดเว็บ แล้วกด "หาคณะที่ใช่" ที่หน้าแรก หรือ "ถาม AI" |
| **แอป AI ที่ใช้อยู่แล้ว** (ChatGPT, Claude, Gemini) | คนที่ชอบคุยกับ AI | เพิ่ม SPU เป็น connector (ดูหน้า `/connect` บนเว็บ) แล้วพิมพ์ **SPU** หรือ **เริ่ม** |

### ในแชต AI: ระบบนำทางให้ตลอด

1. **เมนูเริ่มต้น**: พิมพ์ "SPU" หรือ "เริ่ม" แล้ว AI จะแสดง 5 ทางเลือก
   - ไม่รู้จะเรียนอะไร
   - ดูคณะและสาขา
   - ค่าเทอมและทุน
   - รอบรับสมัคร
   - สมัครเรียน
2. **แบบทดสอบ 11 ข้อ ชุดเดียวกับหน้าเว็บ** แสดงได้ 2 แบบตามความสามารถของแอป
   - แอปที่แสดงฟอร์มได้ (Claude, ChatGPT): ฟอร์มขึ้นในแชต กดตอบครบ 11 ข้อ แล้วกด "ดูคณะที่ใช่" ครั้งเดียว ผลแสดงพร้อม % และแท่งกราฟ
   - แอปอื่น: คำถามทั้ง 11 ข้อมาในข้อความเดียว แล้วพิมพ์ตอบบรรทัดเดียว เช่น `1B 2A 3C 4D 5A 6C 7B 8A 9D 10B 11C`
3. **ทุกคำตอบมีคำถามแนะนำต่อ** 2–4 ข้อให้กดหรือพิมพ์เลข ไล่ไปตามลำดับนี้
   - ผลแบบทดสอบ
   - ดูรายละเอียดสาขา
   - เทียบสาขา
   - ค่าเทอมและทุน
   - รอบรับสมัคร
   - สมัคร
4. **สมัคร**: AI ให้ลิงก์สมัครที่เลือกสาขาและรอบไว้แล้ว หรือสมัครในแชตก็ได้ (ต้องเข้าสู่ระบบ) ใบสมัครจะส่งจริงเมื่อผู้สมัครพิมพ์ยืนยันเองเท่านั้น

ประโยคเริ่มต้นที่ใช้ได้ทันที

- `SPU เริ่มต้น`
- `ไม่รู้จะเรียนอะไร ขอทำแบบทดสอบหาคณะที่ใช่ของศรีปทุม 11 ข้อ`
- `ศรีปทุมมีคณะและสาขาอะไรบ้าง ค่าเทอมเท่าไร`
- `รอบรับสมัครของศรีปทุมที่เปิดอยู่มีอะไรบ้าง`

### แอป AI ที่เพิ่ม connector ไม่ได้ (เช่น Gemini บนเว็บ)

วางลิงก์เว็บของเราในแชต แล้วถาม เช่น `อ่าน https://spu-ai-ready.spu-th.workers.dev/llms.txt แล้วช่วยหาคณะที่ใช่ให้หน่อย`

- `robots.txt` อนุญาต Google-Extended (ตัวที่ Gemini ใช้ดึงเนื้อหาไปตอบ) และบอทที่ตอบคำถามของ ChatGPT, Claude, Perplexity
- `llms.txt` บอก AI ว่าต้องตอบพร้อมลิงก์หน้าเว็บทุกครั้ง และมีแบบทดสอบ 11 ข้อครบ
- AI ถาม 11 ข้อในแชต แล้วให้ลิงก์ผล เช่น `/quiz?code=1B2A3C4D5A6C7B8A9D10B11C`
  - เปิดในเบราว์เซอร์: เห็นผลทันที กดสมัครต่อได้
  - AI อ่านลิงก์เอง: หน้านั้นมีผลเป็น HTML ธรรมดา (ไม่ต้องรัน JavaScript) และไม่ถูกเก็บใน Google
- ผลจากลิงก์เท่ากับผลบนเว็บและใน MCP ทุกตัวเลข (ใช้ตัวอ่านคำตอบตัวเดียวกัน)
- ในแชตที่ใช้ MCP ผลก็มี `result_url` ให้เปิดดูบนเว็บหรือส่งต่อให้ผู้ปกครอง

### แบบทดสอบคิดยังไง

สรุปสั้น: `% เข้ากัน = 60% ใจชอบ + 40% พร้อมเรียน` คิดด้วยกฎที่ตรวจสอบได้ ไม่สุ่ม และไม่เก็บคำตอบ

รายละเอียดพร้อมตัวอย่างคำนวณจริง: [quiz-logic.md](quiz-logic.md)

### สำหรับเจ้าหน้าที่และผู้บริหาร

| บทบาท | ทำอะไรได้ |
|---|---|
| เจ้าหน้าที่ (staff) | ตรวจใบสมัคร เปลี่ยนสถานะที่หน้าเว็บหลังบ้าน |
| ผู้บริหาร (executive) | แดชบอร์ด `/exec` ดูยอดใบสมัคร คณะ รอบ แนวโน้ม สาขาที่แบบทดสอบแนะนำ และการใช้ AI เห็นเฉพาะตัวเลขรวม |
| ผู้ดูแล (admin) | ทำได้ทั้งหมด รวมถึงให้สิทธิ์ผู้ใช้ |

---

## ส่วน B: สำหรับนักพัฒนา

![ระบบและการเชื่อมต่อ](diagrams/system-connections.png)

### Stack

| ชั้น | เทคโนโลยี | โค้ด | ที่รัน |
|---|---|---|---|
| หน้าเว็บ | React 19, TypeScript, Vite, React Router | `web/src/` | Cloudflare Workers |
| Edge | Cloudflare Worker: SEO ต่อหน้า และส่งต่อ `/api/*` | `web/edge/` | Cloudflare |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Jinja2 (หลังบ้าน) | `app/spu/web/` | Render (Docker) |
| MCP | MCP Python SDK (FastMCP), Streamable HTTP, OAuth 2.1, MCP Apps (`ui://`) | `app/spu/mcp_server.py`, `app/spu/ui/` | Render |
| แบบทดสอบ | ฟังก์ชันล้วน ไม่แตะฐานข้อมูล | `app/spu/match.py`, `assessment.py`, `skills.py` | ใช้ร่วมกันทั้งเว็บและ MCP |
| ฐานข้อมูล | PostgreSQL + pgvector + pg_trgm | `app/spu/models.py`, `app/migrations/` | Neon (Singapore) |
| แชตบอท | RAG + OpenAI-compatible LLM (Groq, Ollama, OpenAI) | `app/spu/chat.py` | เรียกผ่าน API |
| อีเมล | SMTP ทั่วไป (Gmail app password หรือ SMTP มหาวิทยาลัย) | `app/spu/mailer.py` | ในเครื่องใช้ Mailpit |
| Rate limit | Redis หรือตารางใน PostgreSQL | `app/spu/security.py` | — |
| CI | GitHub Actions: unit, smoke, pip-audit, npm audit, build | `.github/workflows/` | GitHub |

### บริการและพอร์ต (บนเครื่อง: `docker compose up -d`)

| บริการ | พอร์ต | หน้าที่ |
|---|---|---|
| `web` | 8300 | JSON API, API Gateway, OAuth 2.1, หลังบ้าน, AEO |
| `mcp` | 8301 `/mcp` | MCP สาธารณะ 10 tools |
| `mcp-applicant` | 8302 `/mcp` | MCP ผู้สมัคร 15 tools (OAuth, รวมใบสมัครในแชต) |
| `mcp-staff` | 8303 `/mcp` | MCP เจ้าหน้าที่ 14 tools (OAuth scope `staff`) รันบนเครื่องเท่านั้น |
| `worker` | — | outbox ส่งใบสมัครต่อ และดึงข้อมูล spu.ac.th |
| `mailpit` | 8025 | ดูอีเมลที่ระบบส่ง (เฉพาะบนเครื่อง) |
| หน้าเว็บ dev | 5173 | `npm --prefix web run dev` |

### เส้นทางของคำขอ

1. **ผู้ใช้เว็บ**: Browser → Cloudflare Worker → `/api/v1/*` (FastAPI) → PostgreSQL
   - cookie เป็น first-party จึงไม่ต้องเปิด CORS
   - ทุก POST ต้องมี `X-CSRF-Token`
2. **แอป AI**: แอป → MCP (`/mcp`) → `/api/v1/gateway/*` (ต้องมี `X-Gateway-Key` และสิทธิ์ผู้ใช้) → PostgreSQL
   - MCP ไม่แตะฐานข้อมูลเอง
3. **ฟอร์มแบบทดสอบในแชต (MCP Apps)**
   1. `get_faculty_quiz` มี `_meta.ui.resourceUri = ui://spu/faculty-quiz.html`
   2. แอป AI อ่าน resource นั้น (`text/html;profile=mcp-app`) แล้วแสดงใน iframe ที่ถูก sandbox
   3. ฟอร์มคุยกับแอปผ่าน `postMessage` (JSON-RPC): `ui/initialize` → `tools/call check_faculty_match` → `ui/message`
   4. ChatGPT ใช้ `window.openai` แทน ฟอร์มรองรับทั้งสองแบบ
   5. คำถามฝังมาในหน้า ไม่มีการเรียกเครือข่ายจากใน iframe
4. **คำถามแนะนำต่อ**
   - ทุก tool ที่สำเร็จจะได้ `next_prompts` (ตาราง `NEXT_PROMPTS` ใน `mcp_server.py`) ข้อแรกคือขั้นที่ใกล้การสมัครหรือขอทุนที่สุด
   - server instructions สั่งให้ AI ปิดท้ายทุกคำตอบด้วย 2–4 ข้อ
   - พิมพ์ SPU / เริ่มต้น / ขอให้แนะนำคณะ: AI เปิดแบบทดสอบ (`get_faculty_quiz`) ทันที ตอบทีละข้อในกรอบสูงคงที่ แล้วกดประเมินผล
   - ได้ผลแล้วฟอร์มส่งผลเข้าแชตเอง AI เรียก `guide_next_step(after_quiz)` ได้ปุ่ม: สมัครเรียนสาขานี้เลย / รายละเอียดหลักสูตรและทุน / เทียบกับอันดับ 2
   - ตอบรายละเอียดหรือทุนแล้ว เรียก `guide_next_step(after_info)` ได้ปุ่ม: เริ่มสมัครเรียนเลย / ลงทะเบียนข้อมูลไว้ก่อน / ขอรายละเอียดเพิ่มเติม
   - Gemini และ AI ที่ไม่มี MCP ได้ลำดับเดียวกันจาก `llms.txt`
   - tool `spu_start` คือเมนู ใช้เมื่อผู้ใช้ขอเมนู
5. **ส่งใบสมัครต่อ**: เขียน `outbox_events` ใน transaction เดียวกับใบสมัคร → worker ส่งต่อ (retry แบบ backoff) → ดึงสถานะกลับ

### MCP แต่ละ endpoint

| endpoint | tools |
|---|---|
| สาธารณะ (10) | `spu_start`, `search_spu_info`, `list_programs`, `get_program_detail`, `get_admission_rounds`, `recommend_programs`, `get_faculty_quiz`, `check_faculty_match`, `guide_next_step`, `apply_for_program` |
| ผู้สมัคร (15) | 9 tools แรกของสาธารณะ (ไม่มี `apply_for_program`) + `open_application_form`, `submit_application_form`, `start_application`, `upload_document`, `get_application_status`, `submit_application` |
| เจ้าหน้าที่ (14) | 7 tools อ่านข้อมูลสาธารณะ + `application_summary`, `list_applications`, `get_application`, `prepare_status_change`, `top_questions`, `usage_stats`, `admissions_dashboard` |

ส่วนอื่นของ MCP

- **Resources**: `spu://overview`, `spu://faculties`, `spu://programs/{slug}`, `spu://admission-rounds`, `spu://quiz/questions`, `ui://spu/faculty-quiz.html`
- **Prompts**: `start`, `find_my_major`, `apply_now`, `compare_programs`, `admission_help`

### ความปลอดภัย (สรุป)

**รหัสผ่านและ session**

- รหัสผ่านเก็บแบบ bcrypt
- cookie session เป็นแบบ signed
- ทุก POST ต้องมี CSRF token
- ตั้งรหัสผ่านใหม่แล้ว session เก่าทุกเครื่องหมดอายุ

**ลิงก์ในอีเมล**

- เก็บเฉพาะค่า hash ของลิงก์
- ใช้ได้ครั้งเดียว และมีวันหมดอายุ
- รหัสอยู่หลัง `#` จึงไม่ถูกส่งไปที่เซิร์ฟเวอร์

**การจำกัดจำนวนครั้ง**

- จำกัดทุก endpoint ที่ถูกใช้ในทางที่ผิดได้ง่าย
- MCP จำกัดต่อผู้ใช้ ต่อ tool ต่อนาที

**แอป AI**

- ส่งใบสมัครไม่ได้ถ้าผู้สมัครไม่พิมพ์ยืนยัน
- เจ้าหน้าที่เปลี่ยนสถานะจากแชตไม่ได้: ระบบให้แค่ลิงก์ ให้ไปกดบันทึกเองที่หน้าเว็บ
- ข้อมูลผู้สมัครที่ MCP ของเจ้าหน้าที่ส่งออกไป ถูกปิดบังบางส่วน

**ฟอร์มในแชต**

- สร้าง DOM ด้วย `textContent` เท่านั้น ไม่ใช้ HTML จากข้อมูล
- ข้อมูลที่ฝังมา escape `</` ไว้แล้ว
- ไม่ต้องใช้เครือข่ายจากใน iframe

**PDPA**

- ต้องยินยอมก่อนสมัคร
- ลบบัญชีได้เอง
- แบบทดสอบไม่เก็บคำตอบ
- แดชบอร์ดเห็นเฉพาะตัวเลขรวม

**Secrets**

- อ่านจาก environment เท่านั้น
- `.env` ไม่อยู่ใน git และมี `.env.example` ให้ดูชื่อตัวแปร

### ทดสอบ

| ชุดทดสอบ | จำนวน | ตรวจอะไรบ้าง |
|---|---|---|
| unit test | 127 | ฟังก์ชันย่อยแต่ละส่วน |
| smoke test | 107 ข้อ | ทั้งระบบตั้งแต่ต้นจนจบ: สมัคร, ยืนยันอีเมล, ลืมรหัส, MCP ทุก endpoint, ผลแบบทดสอบในแชตตรงกับหน้าเว็บ, แดชบอร์ดผู้บริหาร |

คำสั่งรันอยู่ใน README หัวข้อ "ทดสอบ"
