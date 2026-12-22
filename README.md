# SPU AI Ready Platform

แพลตฟอร์มที่ทำให้ผู้ช่วย AI (ChatGPT, Claude, Gemini และอื่นๆ) ค้นหาข้อมูลของมหาวิทยาลัยศรีปทุมได้ถูกต้อง และให้ผู้สนใจเรียนถาม แนะนำสาขา และยื่นใบสมัครได้ทั้งจากเว็บและจากแอป AI ของตนเอง

พัฒนาโดย **คณะเทคโนโลยีสารสนเทศ สาขาวิชาวิศวกรรมคอมพิวเตอร์ มหาวิทยาลัยศรีปทุม**

| อ่านอะไร | สำหรับ |
|---|---|
| [docs/project-overview.md](docs/project-overview.md) | สรุปโปรเจคสำหรับอาจารย์และผู้บริหาร |
| [docs/SPU-AI-Ready.pptx](docs/SPU-AI-Ready.pptx) | สไลด์นำเสนอ 13 หน้า พร้อมโน้ตผู้พูด (ต้นฉบับ [docs/slides/slides.html](docs/slides/slides.html)) |
| [docs/system-guide.md](docs/system-guide.md) | เอกสารระบบและการเชื่อมต่อ: ส่วนผู้ใช้ และส่วนนักพัฒนา |
| [docs/quiz-logic.md](docs/quiz-logic.md) | แบบทดสอบหาคณะที่ใช่คิดยังไง พร้อมตัวอย่างคำนวณ |
| [docs/quiz-calculation.md](docs/quiz-calculation.md) | คำนวณอัลกอริทึมหาคณะทีละขั้น พร้อมตารางทุกสูตร (u, s, p, r, Like, Ready, Match) |
| [docs/slides/quiz-algorithm.html](docs/slides/quiz-algorithm.html) | สไลด์อัลกอริทึม 10 หน้า ขั้นละหน้าพร้อมตารางคำนวณและโน้ตผู้พูด (ภาพแต่ละหน้า [docs/slides/quiz-algorithm/](docs/slides/quiz-algorithm/)) |
| [docs/quiz-algorithm-report.md](docs/quiz-algorithm-report.md) | รายงานอัลกอริทึมฉบับเต็ม |
| [docs/aeo-backup/](docs/aeo-backup/) | เทียบไฟล์ AEO (llms.txt, robots.txt, ai-index.json) ชุดเดิมกับชุดใหม่ หลังทดสอบกับ Gemini |
| [docs/mcp-auto-install.md](docs/mcp-auto-install.md) | ผลศึกษาการติดตั้ง MCP อัตโนมัติจากแชท แยกตามค่าย และทางเลือกสำหรับ SPU |
| [docs/review-2026-12-21.md](docs/review-2026-12-21.md) | สถานะงานเทียบกับที่อาจารย์ขอ ผลทดสอบ ข้อจำกัด และเช็กลิสต์ก่อนสาธิต |
| [docs/aeo-report.md](docs/aeo-report.md) | รายงานผลพัฒนา llms.txt: แบ็กอัป v0-v7 ความเปลี่ยนแปลงแต่ละรุ่น และผล Gemini 10 คำถาม |
| [docs/compare-official-site.md](docs/compare-official-site.md) | เทียบข้อมูลที่ AI ดึงได้ ความครบ และความเร็ว ระหว่างเว็บเรากับ spu.ac.th |
| [docs/aeo-method.md](docs/aeo-method.md) | วิธีการและเทคนิคที่ทำให้ AI อย่าง Gemini อ่านข้อมูลเราได้โดยไม่ใช้ MCP ตั้งแต่ดึงข้อมูลจนถึงคำตอบ |

### ไฟล์สำคัญ

| ส่วน | ไฟล์ |
|---|---|
| อัลกอริทึมหาคณะ | [app/spu/match.py](app/spu/match.py) (Like, Match, อันดับ) · [app/spu/assessment.py](app/spu/assessment.py) (คำถาม 11 ข้อ น้ำหนัก ทักษะ) · [app/spu/skills.py](app/spu/skills.py) (ทักษะที่สาขาต้องการ, Ready) |
| MCP server และฟอร์มในแชต | [app/spu/mcp_server.py](app/spu/mcp_server.py) · [app/spu/apply_form.py](app/spu/apply_form.py) (ฟอร์มสมัคร ทุน 7 ทุน) |
| API และหน้าเว็บหลังบ้าน | [app/spu/web/](app/spu/web/) · [app/spu/services.py](app/spu/services.py) (กติกาใบสมัคร consent audit) |
| AEO / SEO / GEO | [app/spu/aeo.py](app/spu/aeo.py) · [app/spu/seo.py](app/spu/seo.py) · [web/edge/](web/edge/) (Cloudflare Worker) |
| หน้าเว็บ React | [web/src/pages/](web/src/pages/) · [web/src/api.ts](web/src/api.ts) |
| ฐานข้อมูล | [app/migrations/](app/migrations/) |
| ทดสอบและตรวจระบบ | [app/tests/](app/tests/) · [app/scripts/smoke.py](app/scripts/smoke.py) · [app/scripts/aeo_check.py](app/scripts/aeo_check.py) · [app/scripts/quiz_coverage.py](app/scripts/quiz_coverage.py) |
| แผนภาพ | [docs/diagrams/](docs/diagrams/) (ไฟล์ `.html` คือต้นฉบับ `.png` คือภาพ) |
| Deploy | [render.yaml](render.yaml) · [wrangler.jsonc](wrangler.jsonc) · [docker-compose.yml](docker-compose.yml) |

![ใช้งานยังไง](docs/diagrams/user-journey.png)

> ระบบต้นแบบ ไม่ใช่เว็บไซต์ทางการ ข้อมูลหลักสูตร ค่าเล่าเรียน รอบรับสมัคร และทุน ปีการศึกษา 2570 คัดลอกจาก spu.ac.th อัตโนมัติ (สถานะ `pending_verification` จนกว่าเจ้าหน้าที่จะตรวจ) ทุกหน้ามีลิงก์แหล่งทางการ ตรวจสอบกับมหาวิทยาลัยก่อนสมัคร

## สารบัญ

- [ความสามารถ](#ความสามารถ)
- [สถาปัตยกรรม](#สถาปัตยกรรม)
- [ฐานข้อมูล](#ฐานข้อมูล)
- [ลำดับการทำงานหลัก](#ลำดับการทำงานหลัก)
- [เริ่มใช้งานบนเครื่อง](#เริ่มใช้งานบนเครื่อง)
- [Deploy](#deploy)
- [MCP tools](#mcp-tools)
- [ความปลอดภัยและ PDPA](#ความปลอดภัยและ-pdpa)
- [ทดสอบ](#ทดสอบ)
- [โครงสร้างโปรเจค](#โครงสร้างโปรเจค)
- [งานถัดไป](#งานถัดไป)

## ความสามารถ

| ส่วน | รายละเอียด |
|---|---|
| **AEO** (Answer Engine Optimization) | สร้าง `llms.txt`, `llms-full.txt`, `robots.txt`, `sitemap.xml` และ JSON-LD (Schema.org) จากฐานความรู้อัตโนมัติทุกครั้งที่ข้อมูลเปลี่ยน ให้ AI อ่านและอ้างอิงข้อมูลมหาวิทยาลัยได้ถูกต้อง ทุกหน้าอ่านได้โดยไม่ต้องรัน JavaScript มีคำตอบสรุป ตาราง และส่วน "ข้อมูลและแหล่งที่มา" (ปีการศึกษา วันที่ตรวจล่าสุด ลิงก์หน้าทางการ) มี `/pages/faq` ที่สร้างจากข้อมูลจริง และ `/ai-index.json` สำหรับ AI ที่ไม่มี MCP (เช่น Gemini): หน้าแรกบอกขั้นตอนหาคณะ 4 ขั้น หน้า `/quiz` มีคำถามครบ 11 ข้อ ตัวอย่างผลจริง 6 แบบ และวิธีคิดผล หน้าสาขาทุกหน้ามีขั้นสมัคร 3 ขั้นและคำถาม "ขอทุนอะไรได้บ้าง" ตามเงื่อนไขเกรดจากหน้าทุนทางการ (รายละเอียด [docs/ai-readiness.md](docs/ai-readiness.md)) |
| **ข้อมูลชุดเดียวทุกช่องทาง** | หน้าเว็บ, JSON API, MCP, llms.txt และ ai-index.json ส่ง `provenance` เดียวกัน: ปีการศึกษา, แหล่งที่มา, เวลา sync, สถานะข้อมูล (`sample` / `pending_verification` / `expired`) และความสดใหม่ ถ้า MCP ใช้ไม่ได้ ตัวดึงข้อมูลของระบบจะอ่านหน้าเว็บแทน |
| **GEO** | นับ AI crawler และคนที่กดลิงก์มาจากแอป AI ต่อวันและต่อหน้า (ไม่เก็บ IP) ชุดคำถามมาตรฐานไทย/อังกฤษ และรายงาน visibility + content gap ที่ไม่สร้างตัวเลขเอง ดูได้ที่แท็บ **AEO / GEO** ในแอดมิน (`/admin?tab=geo`): ครั้งที่ AI อ่านเว็บ คนที่มาจากแอป AI แยกตาม AI และหน้า ความสดของข้อมูล และไฟล์สำหรับ AI (รายละเอียด [docs/geo/README.md](docs/geo/README.md)) |
| **ข้อมูลจริงจาก spu.ac.th** | ดึงหลักสูตร 47 สาขา ค่าเทอมปี 2570 รอบ TCAS และข้อมูลทุน จากเว็บไซต์มหาวิทยาลัยทุก 6 ชั่วโมง (รายละเอียด [docs/data-sync.md](docs/data-sync.md)) |
| **SEO** | Cloudflare Worker เขียน title, description, canonical, Open Graph, JSON-LD (หลักสูตร, รอบรับสมัคร, breadcrumb) และเนื้อหา HTML ของหน้านั้นลงใน `index.html` ก่อนส่ง ให้ Google และพรีวิวลิงก์เห็นเนื้อหาจริงโดยไม่ต้องรัน JavaScript; หน้าส่วนตัวเป็น `noindex` หน้าที่ไม่มีได้ 404 มีหน้าคณะ ลิงก์หลักสูตรที่เกี่ยวข้อง รูปพรีวิวลิงก์ และรองรับ Search Console (รายละเอียด [docs/seo.md](docs/seo.md)) |
| **ยืนยันอีเมลและลืมรหัสผ่าน** | สมัครแล้วได้อีเมลยืนยัน (`/verify-email`) หน้า `/forgot-password` ส่งลิงก์ตั้งรหัสใหม่ (`/reset-password`, ใช้ได้ 30 นาที ครั้งเดียว) เก็บเฉพาะค่า hash ของลิงก์ ตั้งรหัสใหม่แล้วทุกเครื่องถูกออกจากระบบ ส่งผ่าน SMTP ทั่วไป (Gmail app password หรือ SMTP ของมหาวิทยาลัย) ในเครื่องใช้ Mailpit ดูอีเมลที่ http://localhost:8025 |
| **แดชบอร์ดผู้บริหาร** | `/exec` สำหรับบทบาท executive/admin: ยอดใบสมัคร ผู้สมัคร เส้นทางผู้สมัคร คณะ หลักสูตร รอบ แนวโน้มรายสัปดาห์ สาขาที่แบบทดสอบแนะนำ และการใช้งาน AI (7/30/90 วัน) ตัวเลขรวมเท่านั้น ถามผ่านแอป AI ได้ด้วยเครื่องมือ `admissions_dashboard` |
| **MCP Server ครบ 3 ระดับ + UI** | ผู้ใช้เพิ่ม SPU เป็น connector ในแอป AI แล้วใช้ได้ทั้ง **tools** (เมนูเริ่มต้น ค้นหา แบบทดสอบ สมัคร แนบเอกสาร ส่งใบสมัคร), **resources** (คณะ หลักสูตร รอบรับสมัคร คำถามแบบทดสอบ) **prompts** (เริ่มต้น หาคณะที่ใช่ สมัครเลย เทียบหลักสูตร ถามเรื่องรับสมัคร) และ **ฟอร์มในแชต** (MCP Apps `ui://spu/faculty-quiz.html`) สาธารณะ 10 tools, ผู้สมัคร 15 tools ผ่าน OAuth 2.1 (รวมใบสมัครในแชต `ui://spu/apply-form.html`) |
| **ไกด์นำทางในแชต AI** | พิมพ์ "SPU" / "เริ่มต้น" หรือขอให้แนะนำคณะ AI เปิดแบบทดสอบทันที (`get_faculty_quiz`, prompt `start`) ได้ผลแล้วบอกค่าเทอมและทุนที่ขอได้ของสาขาอันดับ 1 พร้อมปุ่มขั้นต่อไป (`guide_next_step`: **เริ่มสมัครเรียนที่สาขานี้เลย** / ดูทุนที่ขอได้ของสาขานี้ / เทียบกับอันดับ 2) ฟอร์มสมัครเลือกสาขาอันดับ 1 ไว้ให้และเปลี่ยนได้ ส่งใบสมัครแล้วฟอร์มแจ้งแชตเอง (ไม่มีข้อมูลส่วนตัว) แล้วขึ้นปุ่ม ดูทุนอื่น ๆ / ทำแบบทดสอบใหม่ / ติดตามสถานะ (`stage=after_apply`) ห้าม AI แต่งคำถามเพิ่มเอง ทุกผลลัพธ์ของ tool มี `next_prompts` และ server instructions สั่งให้ AI ปิดท้ายทุกคำตอบด้วยคำถามแนะนำ 2–4 ข้อ นำผู้ใช้จากยังไม่รู้จะเรียนอะไร ไปถึงสาขาที่ใช่ รอบรับสมัคร และการสมัครพร้อมขอทุน (คำแนะนำข้อแรกพาไปสมัครเสมอเมื่อคุยถึงสาขาแล้ว) |
| **แบบทดสอบหาคณะที่ใช่ (หน้าเดียว)** | หน้าแรกและ `/quiz` ตอบ 11 ข้อแบบแตะครั้งเดียวราว 2 นาที: 5 ข้อแรกถามว่าชอบแบบไหน (เช่น วันหยุดชอบทำอะไร) อีก 6 ข้อเป็นโจทย์สั้น ๆ 1 ข้อต่อทักษะ (ตรรกะ คำนวณ อังกฤษ ดิจิทัล ออกแบบ สื่อสาร) ข้ามได้ ผลบอก "สาย" ของผู้ใช้ และคณะที่ใช่ 3 อันดับ (คณะละ 1 สาขา) แต่ละสาขามี % เข้ากัน = 60% ใจชอบ (cosine similarity ของความสนใจ 19 ด้านกับโปรไฟล์หลักสูตร) + 40% พร้อมเรียน (ทักษะเทียบกับระดับที่สาขาต้องการ) พร้อมทักษะที่ควรฝึก เฉลยอยู่ฝั่งเซิร์ฟเวอร์ ไม่เก็บคำตอบ (`app/spu/match.py`) `/skills` เดิมพามาหน้านี้ |
| **แบบทดสอบในแชต AI** | 11 ข้อชุดเดียวกับเว็บ ได้ผลเดียวกันทุกตัวเลข (smoke test ตรวจ): แอปที่แสดงฟอร์มได้ (Claude, ChatGPT) ตอบทีละข้อในกรอบสูงคงที่ กดประเมินผล เห็นผล 3 อันดับ แล้วฟอร์มส่งผลเข้าแชตเอง แอปอื่นได้คำถามครบในข้อความเดียว แล้วตอบบรรทัดเดียว เช่น `1B 2A 3C ...` (`get_faculty_quiz`, `check_faculty_match(answer_code=...)`) วิธีคิดคะแนน: [docs/quiz-logic.md](docs/quiz-logic.md) |
| **ใบสมัคร 7 ส่วนแบบมหาวิทยาลัย** | `/apply` กรอกตามแบบฟอร์มรับสมัครของมหาวิทยาลัย: 1 ข้อมูลผู้สมัคร 2 ที่อยู่ 3 จบการศึกษา 4 คณะ/สาขา 5 กยศ. 6 ทุน 7 ประกันอุบัติเหตุ ปุ่ม "ยื่นใบสมัครไว้ก่อน" (บันทึกร่าง) หรือแนบเอกสารแล้วส่ง ช่องบังคับตรวจตอนส่งเท่านั้น ฟอร์มนิยามที่เดียว (`app/spu/apply_form.py`) ใช้ทั้งเว็บ แชต และการตรวจฝั่ง server เลขบัตรประชาชนไม่บังคับ ตรวจ checksum และไม่ถามในแชต |
| **ใบสมัครในแชต AI** | พิมพ์ "สมัคร" ในแอป AI (connector ผู้สมัคร) ได้ฟอร์มครบ 7 ส่วนในแชต กรอกต่อจากครั้งก่อนได้ กด "ยืนยันส่งใบสมัคร" แล้วข้อมูลเข้าระบบทันที (`open_application_form`, `submit_application_form` ที่โมเดลเรียกเองไม่ได้ ต้องเป็นการกดของผู้ใช้) ผลแบบทดสอบในแชตมีปุ่ม "เริ่มสมัครเรียนที่สาขานี้เลย" เปิดฟอร์มนี้โดยเลือกสาขาอันดับ 1 ไว้ให้ |
| **จัดการใบสมัครและสถานะเรียลไทม์** | `/exec/applications` สำหรับ staff/executive/admin: ใบสมัครที่ส่งแล้วทุกคน กรองสถานะ ค้นชื่อ/อีเมล ดูใบสมัครทั้ง 7 ส่วนและเอกสาร (บันทึก audit log) เปลี่ยนสถานะ รอตอบรับ → ได้รับใบสมัครแล้ว → ยืนยันเอกสารเข้ารับการศึกษาแล้ว (ย้อนได้ 1 ขั้น) หน้า "บัญชีของฉัน" ของผู้สมัครดึงสถานะทุก 5 วินาทีและแสดงแถบ 3 ขั้นโดยไม่ต้องรีเฟรช |
| **API Gateway** | MCP ทุกตัวเรียกข้อมูลผ่าน `/api/v1/gateway/*` เท่านั้น ตรวจ `X-Gateway-Key` สิทธิ์ผู้ใช้ (bearer token + scope) และจำกัดจำนวนคำขอ ก่อนอ่าน/เขียนฐานข้อมูล |
| **แชทบอท (RAG)** | หน้า `/chat` มีคำถามสำเร็จรูป 4 หมวดให้แตะ หรือพิมพ์เอง บนมือถือช่องพิมพ์อยู่เหนือแป้นพิมพ์เสมอ; ค้นฐานความรู้แล้วให้โมเดลภาษา (Groq, Ollama หรือ OpenAI-compatible) ตอบพร้อมอ้างแหล่ง ใช้งานได้แม้ไม่มีโมเดล (ตอบจากผลค้นหา) |
| **Hybrid search** | ค้นด้วยความหมาย (pgvector, HNSW) ร่วมกับความใกล้เคียงของคำ (pg_trgm) รองรับภาษาไทยไม่ต้องตัดคำ |
| **แนะนำสาขา** | จับคู่ความสนใจ ทักษะ และอาชีพที่อยากเป็น กับหลักสูตร พร้อมเหตุผล |
| **รับสมัคร** | ยินยอม PDPA สร้างฉบับร่าง แนบเอกสาร 1–4 (PDF/JPG/PNG ไม่เกิน 5 MB) แล้วยืนยันส่ง ทำได้ทั้งบนเว็บหรือในแชต AI (AI ต้องได้คำยืนยันจากผู้สมัครก่อนส่ง) ระบบส่งต่อไประบบรับสมัครด้วย outbox + worker และดึงสถานะกลับ |
| **หลังบ้าน** | ผู้ดูแลจัดการหลักสูตร เอกสาร ไฟล์ AEO ผู้ใช้ ดู log; เจ้าหน้าที่พิจารณาใบสมัคร ทุกการกระทำบันทึก audit log |

## สถาปัตยกรรม

![ระบบและการเชื่อมต่อ](docs/diagrams/system-connections.png)

| แผนภาพ | ใช้กับ |
|---|---|
| [user-journey.png](docs/diagrams/user-journey.png) | ผู้ใช้ทั่วไป: ใช้งานยังไง จากไม่รู้จะเรียนอะไร ถึงสมัครเสร็จ |
| [system-connections.png](docs/diagrams/system-connections.png) | นักพัฒนา (16:9): ทุกบริการและการเชื่อมต่อ เส้น AEO และ MCP ทั้งสองตัวผ่าน API Gateway, แอดมินและงานเบื้องหลัง, flow ในแชต 6 ขั้น, วิธีคิดคะแนนแบบทดสอบ และขั้นพัฒนา/deploy |
| [quiz-logic.png](docs/diagrams/quiz-logic.png) | แบบทดสอบหาคณะที่ใช่คิดยังไง |
| [quiz-algorithm.png](docs/diagrams/quiz-algorithm.png) | อัลกอริทึมหาคณะที่ใช่พร้อมสูตร (16:9): เวกเตอร์ความสนใจ, cosine similarity, คะแนนพร้อมเรียน, % เข้ากัน = 0.6 ใจชอบ + 0.4 พร้อมเรียน และตัวอย่างจริง |
| [two-channels.png](docs/diagrams/two-channels.png) | สองเส้นทางที่ AI พานักเรียนมาสมัคร: MCP (Claude, ChatGPT) และ AEO (Gemini, Google AI) |

แก้แผนภาพ: แก้ไฟล์ `.html` ใน `docs/diagrams/` แล้ว render เป็น PNG ใหม่

```mermaid
flowchart LR
    subgraph Users["ผู้ใช้"]
        B["Browser"]
        AI["แอป AI<br/>Claude / ChatGPT"]
        BOT["AI crawler<br/>GPTBot, ClaudeBot ..."]
    end

    subgraph CF["Cloudflare Workers"]
        SPA["React app<br/>(web/)"]
        FN["Edge worker<br/>/api/* proxy"]
    end

    subgraph Render["Render (Singapore)"]
        WEB["spu-web<br/>FastAPI: JSON API, API Gateway,<br/>OAuth 2.1, admin/staff, AEO, worker"]
        MCP["spu-mcp<br/>MCP public (10 tools + ฟอร์มแบบทดสอบ + ปุ่มขั้นต่อไป)"]
        MCPA["spu-mcp-applicant<br/>MCP + OAuth (15 tools)"]
    end

    DB[("Neon PostgreSQL<br/>pgvector + pg_trgm")]

    LLM["LLM API<br/>Groq / Ollama"]
    SMTP["SMTP<br/>อีเมลยืนยัน / รีเซ็ต"]
    ADM["ระบบรับสมัคร<br/>ของมหาวิทยาลัย"]

    B --> SPA
    SPA --> FN --> WEB
    BOT -->|llms.txt, sitemap| FN
    AI -->|Streamable HTTP| MCP
    AI -->|Bearer token| MCPA
    AI -.->|OAuth login + consent| WEB
    WEB --> DB
    MCP -->|gateway key| WEB
    MCPA -->|gateway key + bearer| WEB
    WEB -->|chat ผ่าน MCP| MCP
    WEB -->|chat| LLM
    WEB -->|outbox worker| ADM
    WEB -->|ลิงก์ในอีเมล| SMTP
```

| ชั้น | เทคโนโลยี | อยู่ที่ |
|---|---|---|
| หน้าเว็บ | React 19, TypeScript, Vite, React Router | `web/` บน Cloudflare |
| Edge proxy | Cloudflare Worker (หรือ Pages Function) | `web/edge/` |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Jinja2 (หน้าหลังบ้าน) | `app/spu/` บน Render |
| MCP | MCP Python SDK (FastMCP), Streamable HTTP, MCP Apps (ฟอร์มในแชต) | `app/spu/mcp_server.py`, `app/spu/ui/` |
| อีเมล | SMTP ทั่วไป (Gmail / มหาวิทยาลัย), Mailpit บนเครื่อง | `app/spu/mailer.py` |
| ฐานข้อมูล | PostgreSQL 16+ พร้อม pgvector และ pg_trgm | Neon (Singapore) / Docker บนเครื่อง ([docs/database-neon.md](docs/database-neon.md)) |
| Rate limit | Redis (ถ้ามี) หรือตาราง `rate_limits` ใน PostgreSQL | `app/spu/security.py` |
| แชทบอท | OpenAI-compatible API (Groq, Ollama, OpenAI) | `app/spu/chat.py` |
| CI | GitHub Actions: unit test, smoke test, pip-audit, web build, npm audit | `.github/workflows/` |

**หลักการออกแบบ**

- **หน้าเว็บกับหลังบ้านแยกกัน แต่โดเมนเดียวกัน**: React app เรียก `/api/*` บนโดเมนตัวเอง worker ที่ edge ส่งต่อไป Render ทำให้ session cookie เป็น first-party ไม่ต้องเปิด CORS
- **AI → MCP → API Gateway → ฐานข้อมูล**: MCP ไม่แตะฐานข้อมูลเอง ทุกคำขอผ่าน gateway ที่ตรวจ key สิทธิ์ และ rate limit; แชทบอทบนเว็บก็ค้นข้อมูลผ่าน MCP ตัวเดียวกัน (`CHAT_VIA_MCP=true`) ถ้า MCP ไม่ตอบจะค้นฐานข้อมูลตรงแทน
- **AI ส่งใบสมัครแทนไม่ได้ถ้าผู้สมัครไม่ยืนยัน**: `submit_application` ต้องได้ `user_confirmed=true` หลังผู้สมัครตอบยืนยันในแชต ตรวจ consent และรอบเปิดรับก่อนส่ง
- **เชื่อมระบบภายนอกแบบไม่สูญหาย**: การส่งใบสมัครเขียนลง `outbox_events` ใน transaction เดียวกับใบสมัคร แล้ว worker ส่งต่อพร้อม retry (exponential backoff)
- **เปลี่ยนผู้ให้บริการได้ด้วย config**: embedding, LLM และระบบรับสมัครเป็น adapter เลือกผ่าน environment

## ฐานข้อมูล

PostgreSQL ตารางทั้งหมดสร้างด้วย Alembic migration (`app/migrations/versions/`)

```mermaid
erDiagram
    faculties ||--o{ programs : "มี"
    programs ||--o{ program_skills : "ทักษะ"
    programs ||--o{ applications : "ถูกสมัคร"
    admission_rounds ||--o{ applications : "รอบ"
    users ||--o{ applications : "ยื่น"
    users ||--o{ consents : "ให้ความยินยอม"
    users ||--o{ access_tokens : "ถือ"
    users ||--o{ oauth_codes : "อนุญาต"
    users ||--o{ oauth_refresh_tokens : "อนุญาต"
    oauth_clients ||--o{ access_tokens : "client_id"
    kb_documents ||--o{ kb_chunks : "แบ่งเป็น"
    applications ||--o{ outbox_events : "aggregate_id"

    faculties {
        int id PK
        string slug UK
        string name_th
        string name_en
    }
    programs {
        int id PK
        int faculty_id FK
        string slug UK
        string name_th
        numeric tuition_per_term
        bool is_open
    }
    program_skills {
        int id PK
        int program_id FK
        string skill
        float weight
    }
    admission_rounds {
        int id PK
        int year
        string name
        timestamptz open_at
        timestamptz close_at
    }
    users {
        int id PK
        string email UK
        string password_hash
        string role
        timestamptz deleted_at
    }
    consents {
        int id PK
        int user_id FK
        string purpose
        string version
        bool accepted
    }
    applications {
        int id PK
        int user_id FK
        int program_id FK
        int round_id FK
        string status
        json form
        string external_ref
    }
    access_tokens {
        int id PK
        int user_id FK
        string token_hash UK
        string kind
        string client_id
        timestamptz expires_at
    }
    oauth_clients {
        int id PK
        string client_id UK
        json redirect_uris
    }
    oauth_codes {
        int id PK
        string code_hash UK
        int user_id FK
        string code_challenge
        timestamptz used_at
    }
    oauth_refresh_tokens {
        int id PK
        string token_hash UK
        int user_id FK
        timestamptz revoked_at
    }
    kb_documents {
        int id PK
        string url UK
        string title
        string source_type
        bool is_public
        string content_hash
    }
    kb_chunks {
        int id PK
        int doc_id FK
        text text
        vector embedding
    }
    aeo_files {
        string name PK
        text content
        timestamptz built_at
    }
    outbox_events {
        int id PK
        string kind
        int aggregate_id
        json payload
        string status
        int attempts
    }
    tool_calls {
        int id PK
        string tool
        string subject
        int result_count
        int latency_ms
    }
    audit_logs {
        int id PK
        string actor
        string action
        string target
        json detail
    }
    rate_limits {
        string bucket PK
        int count
        timestamptz expires_at
    }
```

| กลุ่ม | ตาราง | ใช้ทำอะไร | ใช้ที่ไหน |
|---|---|---|---|
| ข้อมูลมหาวิทยาลัย | `faculties`, `programs`, `program_skills` | คณะ หลักสูตร ค่าเล่าเรียน ทักษะ (ใช้คำนวณการแนะนำสาขา) | หน้าเว็บ, `/api/v1/home`, MCP `list_programs`, `recommend_programs`, JSON-LD |
| | `admission_rounds` | รอบรับสมัครและช่วงเวลา | หน้ารับสมัคร, MCP `get_admission_rounds`, ตรวจตอนสร้างใบสมัคร |
| ฐานความรู้ | `kb_documents` | เอกสารต้นฉบับ: หลักสูตร หน้าข้อมูล หน้าเว็บที่นำเข้า (`is_public` แยกเอกสารภายใน) | ผู้ดูแลจัดการที่ `/admin/documents`, หน้า `/pages/*` |
| | `kb_chunks` | ข้อความที่แบ่งเป็นช่วงละ ~600 ตัวอักษร พร้อม embedding (`vector(384)`) | hybrid search: index HNSW (vector) + GIN trigram |
| | `aeo_files` | ไฟล์ AEO ที่สร้างแล้ว พร้อมเวลา build และแถว `sync-state` (เวลา sync ล่าสุด) | `/llms.txt`, `/robots.txt`, `/sitemap.xml`, `/ai-index.json` |
| | `ai_visits` | จำนวนคำขอจาก AI crawler และ AI referral ต่อวัน agent และหน้า (ไม่มี IP) | รายงาน GEO, `/api/v1/admin/geo` |
| ผู้ใช้และสิทธิ์ | `users` | บัญชี, bcrypt hash, บทบาท applicant / staff / admin, `deleted_at` สำหรับลบตาม PDPA | login เว็บ, OAuth, หลังบ้าน |
| | `consents` | ประวัติความยินยอม PDPA (เพิ่มอย่างเดียว) | ต้องมีก่อนสมัครหรือเชื่อม AI |
| | `access_tokens` | token ของ connector (OAuth หรือสร้างเอง) เก็บเป็น SHA-256 | MCP ผู้สมัคร ตรวจทุกคำขอ |
| | `oauth_clients`, `oauth_codes`, `oauth_refresh_tokens` | OAuth 2.1: client ที่ลงทะเบียนเอง, authorization code (PKCE), refresh token ที่หมุนทุกครั้ง | `/oauth/*` |
| รับสมัคร | `applications` | ใบสมัคร: draft > submitted > received > under_review > accepted / rejected / waitlisted | หน้า `/me`, MCP, เจ้าหน้าที่ |
| | `outbox_events` | งานที่ต้องส่งไประบบรับสมัคร พร้อม retry และ error ล่าสุด | worker, `/admin/integration` |
| บันทึกและควบคุม | `tool_calls` | log การเรียก MCP tool และแชทบอท (ผู้เรียกเก็บเป็น HMAC hash, ไม่เก็บข้อความแชท) | dashboard ผู้ดูแล, รายงานคำถามที่ยังตอบไม่ได้ |
| | `audit_logs` | ใครทำอะไรกับข้อมูลใด (เพิ่มอย่างเดียว) | ตรวจสอบย้อนหลัง |
| | `rate_limits` | ตัวนับ rate limit แบบ UNLOGGED เมื่อไม่มี Redis | ทุก endpoint ที่จำกัดอัตรา |

`tool_calls`, `audit_logs`, `consents` มี trigger ห้าม UPDATE / DELETE เพื่อให้หลักฐานแก้ไขไม่ได้

## ลำดับการทำงานหลัก

**จากแบบทดสอบถึงสมัคร: สองเส้นทาง**

![สองเส้นทาง](docs/diagrams/two-channels.png)

```mermaid
flowchart LR
    S["พิมพ์ SPU / เริ่ม"] --> Q["แบบทดสอบ 11 ข้อ"]
    Q --> R["ผล 3 อันดับ<br/>+ ค่าเทอมและทุนของอันดับ 1"]
    R -->|เริ่มสมัครเรียนที่สาขานี้เลย| F["ใบสมัคร<br/>เลือกสาขาอันดับ 1 ไว้ เปลี่ยนได้"]
    F -->|ส่งแล้ว| N["ดูทุนอื่น ๆ / ทำแบบทดสอบใหม่ / ติดตามสถานะ"]
```

| | ChatGPT / Claude (MCP) | Gemini / Google AI (AEO) |
|---|---|---|
| AI ได้ข้อมูลจาก | เรียก tool ของเราสด ๆ | หน้าที่ Google index ไว้ (ไม่เปิดเว็บสด) |
| แบบทดสอบ | ฟอร์มในแชต | ข้อความ 11 ข้อ หรือลิงก์ `/quiz` |
| สมัคร | ฟอร์มในแชต (connector ผู้สมัคร) | ลิงก์ `/apply?program=<id>` ไปสมัครบนเว็บ |
| ทำให้ดีขึ้นได้ด้วย | Refresh connector หลัง deploy | Search Console ขอ index หน้าใหม่ + sitemap |


**แชทบอท (Retrieval-Augmented Generation)**

```mermaid
sequenceDiagram
    participant U as ผู้ใช้
    participant W as React app
    participant A as spu-web
    participant D as PostgreSQL
    participant L as LLM (Groq)
    U->>W: พิมพ์คำถาม
    W->>A: POST /api/chat (JSON)
    A->>D: hybrid search 4 ข้อความที่ตรงที่สุด
    D-->>A: ข้อความ + แหล่งที่มา
    A->>L: system prompt + sources (เป็นข้อมูล ไม่ใช่คำสั่ง) + คำถาม
    L-->>A: คำตอบพร้อม [1] [2]
    A-->>W: answer + sources
    Note over A,L: LLM ล่มหรือไม่ได้ตั้งค่า: ตอบจากผลค้นหาแทน
```

**AI ช่วยยื่นใบสมัคร (MCP + OAuth 2.1)**

```mermaid
sequenceDiagram
    participant U as ผู้สมัคร
    participant C as แอป AI
    participant M as spu-mcp-applicant
    participant W as spu-web (OAuth)
    C->>M: เรียก tool (ไม่มี token)
    M-->>C: 401 + ที่อยู่ authorization server
    C->>W: ลงทะเบียน client + authorize (PKCE)
    W->>U: หน้าเข้าสู่ระบบ + ขออนุญาต + PDPA
    U->>W: อนุญาต
    W-->>C: authorization code > access token
    C->>M: start_application (Bearer token)
    M-->>C: ฉบับร่าง + ลิงก์ยืนยัน (30 นาที)
    U->>W: เปิดลิงก์ ตรวจข้อมูล กดยืนยัน
    Note over W: outbox > worker > ระบบรับสมัคร
```

## เริ่มใช้งานบนเครื่อง

ต้องมี Docker Desktop และ Node.js 20+

```powershell
cd spu-ai-ready
copy .env.example .env          # แล้วเปลี่ยนค่า change-me ทุกตัว
docker compose up -d --build    # หลังบ้านทั้งหมด
cd web; npm install; npm run dev  # หน้าเว็บ React ที่ http://localhost:5173
```

| บริการ | URL |
|---|---|
| หน้าเว็บ React (dev) | http://localhost:5173 |
| Backend + หน้าหลังบ้าน (`/admin`, `/staff/applications`) | http://localhost:8300 |
| MCP สาธารณะ | http://localhost:8301/mcp |
| MCP ผู้สมัคร (OAuth) | http://localhost:8302/mcp |
| ระบบรับสมัครจำลอง | http://localhost:8310 |
| PostgreSQL / Redis | localhost:5433 / localhost:6380 (เฉพาะเครื่องนี้) |

- บัญชีผู้ดูแลสร้างจาก `ADMIN_EMAIL` / `ADMIN_PASSWORD` ใน `.env`
- แชทบอท: ตั้ง `CHAT_PROVIDER=groq` และ `CHAT_API_KEY` ใน `.env` (ดู [docs/chatbot.md](docs/chatbot.md))
- ล้างข้อมูลแล้วโหลดข้อมูลตัวอย่างใหม่: `docker compose down -v` แล้ว `up -d`

คำสั่งดูแลระบบ

```powershell
docker compose exec web python -m spu.manage migrate              # migration ใหม่
docker compose exec web python -m spu.manage set-role <อีเมล> staff       # หรือ executive / admin
docker compose exec web python -m spu.manage reindex              # หลังเปลี่ยน EMBEDDING_PROVIDER
docker compose exec web python -m spu.manage import-catalog /path/catalog.json
```

## Deploy

ส่งอีเมลจริง: ตั้งค่าใน Render (spu-web) `SMTP_HOST` (เช่น smtp.gmail.com) `SMTP_USER` `SMTP_PASSWORD` (Gmail app password) `SMTP_FROM` ถ้าไม่ตั้ง ระบบยังทำงานแต่ไม่ส่งอีเมล บริการหลังบ้านบน Render สร้างใหม่เฉพาะเมื่อไฟล์ใน `app/` หรือ `render.yaml` เปลี่ยน

| ส่วน | ที่ | คู่มือ |
|---|---|---|
| หน้าเว็บ React | Cloudflare Workers (`*.workers.dev` ไม่ต้องมี domain) | [docs/deploy-cloudflare-pages.md](docs/deploy-cloudflare-pages.md) |
| Backend, MCP | Render Blueprint (`render.yaml`) | [docs/deploy-render.md](docs/deploy-render.md) |
| ฐานข้อมูล | Neon PostgreSQL (ใส่ `DATABASE_URL` ใน Render) | [docs/database-neon.md](docs/database-neon.md) |
| ทั้งระบบบน server ของตัวเอง | Docker + Cloudflare Tunnel | [docs/deploy-cloudflare-tunnel.md](docs/deploy-cloudflare-tunnel.md) |
| เชื่อมระบบรับสมัครจริง | สัญญา API | [docs/integration.md](docs/integration.md) |

สำเนาสำรองสำหรับ search engine: Render แบบฟรีหลับตอนกลางคืน ถ้า Googlebot หรือ AI crawler มาตอนนั้น worker จะตอบด้วยสำเนาใน `web/public/_snapshot` (sitemap, robots, llms.txt และเนื้อหาทุกหน้าใน sitemap) แทนหน้าเปล่าหรือ 503 แล้วปลุก backend ต่อเบื้องหลัง หลังข้อมูลเปลี่ยนให้รัน `node scripts/snapshot-seo.mjs` แล้ว commit กับ deploy ใหม่

## MCP tools

| tool | สิทธิ์ | หน้าที่ |
|---|---|---|
| `spu_start` | สาธารณะ | เมนู 5 ทาง เรียกเมื่อผู้ใช้ขอเมนู (พิมพ์ SPU / เริ่มต้น จะเข้าแบบทดสอบทันที) |
| `guide_next_step` | สาธารณะ + ผู้สมัคร | ปุ่มขั้นต่อไปในแชต (`ui://spu/next-step.html`): หลังแบบทดสอบ สมัครเลย / หลักสูตรและทุน / เทียบอันดับ 2 หลังตอบรายละเอียด เริ่มสมัคร / ลงทะเบียนไว้ก่อน / ขอรายละเอียดเพิ่ม |
| `search_spu_info` | สาธารณะ | ค้นหาข้อมูล กรองประเภทได้ ตอบพร้อมลิงก์ |
| `list_programs` | สาธารณะ | รายชื่อหลักสูตรตามคณะ |
| `get_program_detail` | สาธารณะ | รายละเอียดหลักสูตร |
| `get_admission_rounds` | สาธารณะ | รอบรับสมัคร |
| `recommend_programs` | สาธารณะ | แนะนำ 3-5 สาขาจากความสนใจที่ผู้ใช้พิมพ์เอง |
| `get_faculty_quiz` | สาธารณะ | แบบทดสอบ 11 ข้อชุดเดียวกับเว็บ: เปิดฟอร์มในแชต (MCP Apps) หรือให้ `form_text` ครบในข้อความเดียว (ไม่มีเฉลย) |
| `check_faculty_match` | สาธารณะ | ตรวจคำตอบจาก `answer_code` (`1B 2A ...`) หรือ `picks` ได้ "สาย" คณะที่ใช่ 3 อันดับ % ใจชอบ/พร้อมเรียน และ `chart` |
| `apply_for_program` | สาธารณะ | ลิงก์สมัครที่เลือกสาขาและรอบไว้แล้ว |
| `start_application` | ผู้สมัคร | สร้างฉบับร่าง (ต้องยินยอม PDPA) |
| `get_application_status` | ผู้สมัคร | สถานะใบสมัครและเอกสารของตนเอง |
| `upload_document` | ผู้สมัคร | แนบเอกสาร 1–4 (base64, ตรวจชนิดไฟล์จากเนื้อไฟล์) |
| `submit_application` | ผู้สมัคร | ส่งใบสมัคร เมื่อผู้สมัครยืนยันในแชตแล้วเท่านั้น |
| `open_application_form` | ผู้สมัคร | เปิดใบสมัคร 7 ส่วนในแชต (MCP Apps) เลือกสาขาไว้ให้และเติมคำตอบเดิม |
| `submit_application_form` | ผู้สมัคร (เฉพาะฟอร์ม) | ส่งใบสมัครจากปุ่มในฟอร์ม ซ่อนจากโมเดล (`visibility: app`) |

**Resources**

| URI | เนื้อหา |
|---|---|
| `spu://overview` | ภาพรวมมหาวิทยาลัย |
| `spu://faculties` | คณะและหลักสูตรทั้งหมด |
| `spu://programs/{slug}` | รายละเอียดหลักสูตร |
| `spu://admission-rounds` | รอบรับสมัคร |
| `spu://quiz/questions` | คำถามแบบทดสอบ 11 ข้อ |
| `ui://spu/faculty-quiz.html` | ฟอร์มแบบทดสอบในแชต (`text/html;profile=mcp-app`) |
| `ui://spu/next-step.html` | ปุ่มขั้นต่อไปในแชต (สมัครเรียนที่สาขานี้เลย / ดูทุน / ทำแบบทดสอบใหม่) |
| `ui://spu/apply-form.html` | ใบสมัครในแชต (เฉพาะ connector ผู้สมัคร) |

**Prompts** (แอป AI แสดงเป็นเมนูให้กดเลือก)

| prompt | ใช้เมื่อ |
|---|---|
| `start` | เมนูเริ่มต้น |
| `find_my_major` | หาคณะที่ใช่: ตอบ 11 ข้อทีเดียว แล้วสรุปผลพร้อม % |
| `apply_now` | สนใจสมัครเลย: พาไล่ PDPA ฉบับร่าง เอกสาร และยืนยันส่ง |
| `compare_programs` | เทียบ 2 หลักสูตร |
| `admission_help` | ถามเรื่องการรับสมัคร |

**MCP สำหรับเจ้าหน้าที่** (`MCP_MODE=staff`, พอร์ต 8303, ตอนนี้รันบนเครื่องเท่านั้น ยังไม่อยู่ใน `render.yaml`)
มี 7 tools อ่านข้อมูลสาธารณะ + 7 tools ด้านล่าง (รวม 14) เชื่อมต่อผ่าน OAuth ที่ได้ scope `staff` ซึ่งอนุญาตได้เฉพาะบัญชี staff/admin
และตรวจสิทธิ์ใหม่ทุกครั้งที่เรียก token ของผู้สมัครใช้กับ endpoint นี้ไม่ได้ และกลับกันก็ใช้ไม่ได้

| tool | หน้าที่ |
|---|---|
| `application_summary` | จำนวนใบสมัครตามสถานะ หลักสูตร และรอบ |
| `list_applications` | รายการใบสมัคร กรองสถานะ/หลักสูตร ชื่อผู้สมัครเป็นอักษรย่อ |
| `get_application` | รายละเอียดและประวัติ อีเมลปิดบังบางส่วน ไม่มีเบอร์โทร (การเปิดดูบันทึก audit log) |
| `prepare_status_change` | ตรวจว่าเปลี่ยนสถานะได้ แล้วตอบลิงก์หน้าเว็บที่กรอกไว้ให้ เจ้าหน้าที่ต้องกดบันทึกเอง |
| `top_questions` | คำค้นยอดนิยมจากผู้ใช้ทุกแอป |
| `usage_stats` | สถิติการใช้ MCP ตามเครื่องมือ แพลตฟอร์ม และวัน |
| `admissions_dashboard` | ตัวเลขรวมแบบแดชบอร์ดผู้บริหาร (บทบาท executive/admin) |

เชื่อมต่อ: Claude > Settings > Connectors > Add custom connector แล้ววางที่อยู่ `/mcp` ของ service (รายละเอียดที่หน้า `/connect`)

**ใช้กับ ChatGPT ให้ฟอร์มขึ้น**

1. ใช้ ChatGPT บนเว็บ ด้วยบัญชีที่เปิด Developer mode ได้ (แผนเสียเงิน) แล้วเปิดที่ Settings > Apps > Advanced settings > Developer mode
2. Create app แล้ววางที่อยู่ `https://spu-mcp.onrender.com/mcp` (ผู้สมัคร: `https://spu-mcp-applicant.onrender.com/mcp`)
3. ในแชตใหม่ กด `+` แล้วเลือก app ของ SPU ก่อนพิมพ์ "SPU" หรือ "เริ่ม"
4. หลัง deploy tool ใหม่ ให้กด Refresh ที่ app

ถ้าไม่ได้เลือก app ในแชต (หรือบัญชีใช้ app ไม่ได้) ChatGPT จะค้นเว็บแล้วแต่งคำถามขึ้นเอง ไม่ใช่แบบทดสอบ 11 ข้อของเรา
สังเกตได้จากข้อ 1: ของเราคือ "วันหยุดว่าง ๆ ชอบทำอะไรที่สุด" และฟอร์มจะขึ้นเป็นกรอบในแชต ไม่ใช่ข้อความ A/B/C/D

## ความปลอดภัยและ PDPA

- รหัสผ่าน bcrypt; session cookie httpOnly + SameSite=Lax + Secure; สร้าง session ใหม่ทุกครั้งที่เข้าสู่ระบบ
- CSRF token ทุกฟอร์มและทุก POST ของ JSON API (header `X-CSRF-Token`), API รับเฉพาะ JSON
- สิทธิ์ applicant / staff / admin ตรวจที่ server ทุกคำขอ ผู้สมัครเห็นเฉพาะข้อมูลของตนเอง
- rate limit: เข้าสู่ระบบ 10 ครั้ง/15 นาที, สมัคร 5 ครั้ง/ชม., แชท 12 ครั้ง/นาที, tools สาธารณะ 60/นาที, ดึงสถานะ 60/นาที, หน้าจัดการ 120/นาที (เปลี่ยนสถานะ 60/นาที)
- เลขบัตรประชาชน: ไม่บังคับ ตรวจ checksum ไม่ส่งผ่านแชต AI (ตัดทิ้งที่ gateway) และแสดงแบบปิดบังในหน้าจัดการ
- OAuth 2.1: PKCE S256 บังคับ, code ใช้ครั้งเดียว 10 นาที, refresh token หมุนทุกครั้ง (ใช้ซ้ำแล้วยกเลิกทั้งชุด), redirect URI ต้องเป็น https
- token และลิงก์ยืนยันเก็บเป็น SHA-256 เท่านั้น
- แชทบอท: แหล่งข้อมูลส่งเป็นข้อมูลที่โมเดลต้องไม่ทำตามคำสั่งในนั้น (กัน prompt injection), แสดงผลเป็นข้อความธรรมดา, ไม่เก็บข้อความที่ผู้ใช้พิมพ์, API key อยู่ฝั่ง server เท่านั้น
- นำเข้าหน้าเว็บ: https เท่านั้น, โดเมนตาม allowlist, ปฏิเสธที่อยู่ภายใน (กัน SSRF), ไม่ตาม redirect
- Security headers: CSP `default-src 'self'`, X-Frame-Options DENY, nosniff, HSTS; หน้าส่วนตัวไม่ cache และ noindex
- PDPA: ต้องยินยอมก่อนสมัครหรือเชื่อม AI, ถอนได้, ลบบัญชีได้เอง (ลบชื่อ อีเมล ข้อมูลใบสมัคร ยกเลิก token ทุกตัว), ข้อมูลใน outbox ล้างทันทีหลังส่ง, ฉบับร่างเก่าถูกล้างตามกำหนด
- secrets อ่านจาก environment เท่านั้น (`.env` ไม่อยู่ใน git, มี `.env.example`)

## ทดสอบ

```powershell
docker compose run --rm --no-deps mcp python -m pytest -q tests   # unit tests (187)
docker compose run --rm --no-deps mcp python scripts/smoke.py      # end-to-end (114 checks, ต้องเปิด stack ก่อน)
cd web; npm run build; npx tsc -p functions                         # type check + build หน้าเว็บ
```

ตรวจเว็บจริง (รันอัตโนมัติทุกเช้าใน workflow `production-check`):

```powershell
cd app; python scripts/aeo_check.py                  # หน้า, robots, sitemap, llms.txt, JSON-LD
cd app; python scripts/dual_path_check.py            # อ่านหน้าโดยไม่มี JS กับ MCP ได้ข้อมูลตรงกัน และ MCP ล่มแล้วยังตอบได้
```

ทดสอบ MCP ด้วยตัวเอง: `npx @modelcontextprotocol/inspector` เลือก Streamable HTTP แล้วใส่ `http://localhost:8301/mcp`

## โครงสร้างโปรเจค

```
spu-ai-ready/
├── web/                         หน้าเว็บ React (Cloudflare)
│   ├── src/pages/               หน้า: หน้าแรก หลักสูตร รับสมัคร ค้นหา แนะนำสาขา แชท เชื่อมต่อ AI บัญชี
│   ├── src/api.ts               client ของ /api/v1 (CSRF, แจ้งเมื่อหลังบ้านกำลังตื่น)
│   ├── edge/                    worker: proxy /api/* และไฟล์ AEO ไปหลังบ้าน, ใส่ SEO ให้แต่ละหน้า (seo.ts)
│   └── functions/               ตัวเดียวกันสำหรับ Cloudflare Pages
├── app/                         Backend (Docker image เดียว ใช้ทุก service)
│   ├── spu/
│   │   ├── web/                 FastAPI: api_v1 (React), public, account, oauth, staff, admin
│   │   ├── mcp_server.py        MCP server (MCP_MODE = public | applicant)
│   │   ├── oauth.py             OAuth 2.1 authorization server
│   │   ├── knowledge.py         chunking + hybrid search
│   │   ├── chat.py              แชทบอท RAG
│   │   ├── recommend.py         แนะนำสาขา
│   │   ├── aeo.py               สร้างไฟล์ AEO และ JSON-LD
│   │   ├── seo.py               title, description, JSON-LD และ HTML ของแต่ละหน้า สำหรับ SEO
│   │   ├── services.py          กติกาใบสมัคร, consent, token, audit
│   │   ├── worker.py            outbox > ระบบรับสมัคร, sync สถานะ, retention
│   │   ├── integrations/        adapters: admissions, embeddings
│   │   └── manage.py            CLI: migrate, init, serve, set-role, import-catalog
│   ├── migrations/              Alembic
│   ├── tests/                   unit tests
│   └── scripts/smoke.py         end-to-end test
├── docs/                        คู่มือ deploy, แชทบอท, สัญญา API, อัลกอริทึมหาคณะ
│   ├── diagrams/                แผนภาพ (.html ต้นฉบับ, .png ภาพ)
│   └── slides/                  สไลด์นำเสนอ และสไลด์อัลกอริทึม (quiz-algorithm.html)
├── wrangler.jsonc               Cloudflare Workers deploy
├── render.yaml                  Render Blueprint
├── docker-compose.yml           ทั้งระบบบนเครื่อง
└── .github/workflows/           CI
```

## งานถัดไป

- เชื่อมระบบรับสมัครจริงและฐานข้อมูลนักศึกษาของมหาวิทยาลัย (เมื่อได้รับอนุญาต)
- embedding model จริงแทน n-gram (`EMBEDDING_PROVIDER=openai` แล้ว `manage reindex`)
- ชุดคำถามวัดผลความถูกต้องของคำตอบ AI ก่อน-หลังใช้ AEO และ MCP (มีชุดคำถามแล้วที่ `docs/geo` รอเก็บผลจริงจากแต่ละแอป)
- รอ Google index หน้าย่อยครบ แล้วทดสอบว่า Gemini ตอบเรื่องแบบทดสอบและทุนพร้อมลิงก์ได้
- แนบเอกสารจาก ChatGPT แล้วส่งกลับไปที่เว็บ (เฟสถัดไปตามที่อาจารย์ให้)
- ขยาย tools สำหรับนักศึกษาและอาจารย์ (ผู้บริหารมีแดชบอร์ดแล้ว)
- ให้อาจารย์แต่ละคณะตรวจตารางทักษะที่สาขาต้องการ แล้วปรับน้ำหนักแบบทดสอบจากข้อมูลนักศึกษาจริง
