# AI readiness: ไม่มี MCP ก็อ่านได้ มี MCP ก็เรียกได้ และข้อมูลชุดเดียวกัน

หลักการคือ **WEB-FIRST, MCP-WHEN-AVAILABLE**: หน้าเว็บสาธารณะใช้ได้กับ AI ทุกตัว ส่วน MCP เป็นช่องทางเสริมสำหรับแอปที่เชื่อมต่อไว้
AI ภายนอกจะใช้ MCP ได้ก็ต่อเมื่อผู้ใช้หรือผู้ดูแลเพิ่ม connector เอง ระบบนี้ไม่รับประกันว่า AI ทุกค่ายจะอ้างอิงเว็บ

## ข้อมูลไหลจากที่เดียว

```text
www.spu.ac.th (bachelor, term, tcas, scholarships)
        │  spu_sync ทุก SPU_SYNC_HOURS + บันทึกเวลา sync (provenance.record_sync)
        ▼
ฐานข้อมูล (programs, faculties, rounds, pages, /pages/faq)
        ├── หน้าเว็บ pre-render (seo.py ผ่าน Cloudflare Worker): HTML + JSON-LD + "ข้อมูลและแหล่งที่มา"
        ├── llms.txt, llms-full.txt, sitemap.xml, ai-index.json (aeo.py)
        ├── JSON API /api/v1 (หน้าเว็บ React)
        └── gateway → MCP tools และ resources
```

ทุกช่องทางแนบ `provenance` ชุดเดียวกัน (`app/spu/provenance.py`):

| ฟิลด์ | ความหมาย |
|---|---|
| `academic_year` | ปีการศึกษาของข้อมูล (2570) |
| `source_urls` | หน้าในเว็บนี้ + หน้าทางการที่ใช้เป็นต้นทาง |
| `synced_at` | เวลาที่ sync จาก www.spu.ac.th สำเร็จครั้งล่าสุด |
| `updated_at` | เวลาที่ข้อมูลของรายการนั้นเปลี่ยนล่าสุด |
| `data_status` | `sample` (ยังไม่เคย sync), `pending_verification` (คัดลอกจากหน้าทางการ ยังไม่มีคนตรวจ), `expired` (รอบที่ปิดแล้ว) |
| `fresh` | `false` เมื่อ sync ล่าสุดเก่ากว่า 72 ชั่วโมง |

ยังไม่มีสถานะ `verified` เพราะยังไม่มีขั้นตอนให้เจ้าหน้าที่ตรวจรับรอง

## ทาง A: AI ที่ไม่มี MCP

- `llms.txt` ตอบได้ในไฟล์เดียว: ส่วนต้นเป็นสรุปข้อมูลสำคัญ (ชื่อทั้ง 47 สาขา ค่าเทอม รอบ ทุน ลิงก์) ต่อด้วยรหัสสาขาสำหรับลิงก์สมัคร แบบทดสอบพร้อมวิธีอ่านผลเมื่อไม่มีเครื่องมือ และเนื้อหาหน้าทุน ค่าเทอม และขั้นตอนสมัคร เทียบชุดเดิมกับชุดใหม่ได้ที่ [aeo-backup/](aeo-backup/)

- ทุกหน้าสาธารณะส่ง HTML ที่มีเนื้อหาจริงก่อนรัน JavaScript: `<main>`, `<article>`, `<h1>`–`<h3>`, ตาราง, `<time>`
- หน้าหลักสูตรมี: สรุปคำตอบตรง ๆ ด้านบน, ตารางข้อเท็จจริง (คณะ ปริญญา ระยะเวลา ค่าเล่าเรียน ปีการศึกษา สถานะ),
  เรียนอะไร, ทักษะ, อาชีพ, คุณสมบัติผู้สมัครของรอบปัจจุบัน, FAQ, หลักสูตรใกล้เคียง, ลิงก์สมัครและทุน, แหล่งที่มา
- หน้าคณะมีตารางเปรียบเทียบหลักสูตร หน้ารอบรับสมัครมีตารางสถานะ (รอบที่ปิดแล้วเขียนว่าปิดรับแล้ว)
- `/pages/faq` สร้างจากข้อมูลจริงทุกครั้งที่ sync (`app/spu/answers.py`) มีทั้งภาษาไทยและอังกฤษ และมี FAQPage JSON-LD
  คำถามที่ไม่มีข้อมูลจะไม่ถูกสร้าง
- JSON-LD: CollegeOrUniversity, WebSite, EducationalOccupationalProgram, ItemList, BreadcrumbList, FAQPage, Event, WebPage
- `/ai-index.json`: รายการคณะ หลักสูตร รอบ และหน้า พร้อม URL และเวลาที่อัปเดต
- `/llms.txt`: เพิ่มส่วน "แหล่งที่มาและนโยบายข้อมูล"
- `sitemap.xml`: `lastmod` ใช้เวลาที่เนื้อหาเปลี่ยนจริง ไม่ใช่เวลา build และไม่มี URL ที่ redirect (`/recommend` ตอบ 301 ไป `/quiz`)

## ทาง B: AI ที่มี MCP

- tools: `search_spu_info`, `list_programs`, `get_program_detail`, `get_admission_rounds` ส่ง `provenance` และ `note` กลับไป
- resources: `spu://overview`, `spu://faculties`, `spu://programs/{slug}`, `spu://admission-rounds`
- คำสั่งของ server บอกให้ AI ระบุปีการศึกษา แนบลิงก์จาก `source_urls` และเตือนเมื่อข้อมูลเก่าหรือเป็นตัวอย่าง
  รอบที่ `expired` ห้ามบอกว่าเปิดอยู่
- ไม่ได้เพิ่ม tool ใหม่ เพราะ tool เดิมครอบคลุมการค้นหา หลักสูตร ค่าเทอม รอบ และทุนแล้ว (ทุนค้นผ่าน `search_spu_info`)

## ทาง C: MCP ใช้ไม่ได้

`app/spu/retrieval.py` (ตัวดึงข้อมูลของระบบเราเอง): เรียก MCP ก่อน ลองใหม่ 1 ครั้ง ถ้า timeout, เชื่อมต่อไม่ได้, error,
ผลว่าง, ขาดฟิลด์, ข้อมูลเก่า หรือเป็นข้อมูลตัวอย่าง จะเปิดหน้าเว็บด้วย HTTP ธรรมดาและอ่านจาก JSON-LD กับข้อความแทน
ดึงได้เฉพาะหน้าของ `SITE_URL` (กัน SSRF) และถือข้อความที่อ่านได้เป็นข้อมูล ไม่ใช่คำสั่ง
แชตบอทบนเว็บมีทางสำรองของตัวเองอยู่แล้ว (MCP → ค้นในฐานข้อมูลตรง)

## นโยบาย crawler

| กลุ่ม | ตัวอย่าง | robots.txt |
|---|---|---|
| ค้นหาเพื่อตอบและอ้างอิง | OAI-SearchBot, ChatGPT-User, Claude-SearchBot, Claude-User, PerplexityBot, Perplexity-User, Google-Extended | อนุญาตหน้าสาธารณะ |
| เก็บข้อมูลไปฝึกโมเดล | GPTBot, ClaudeBot, CCBot | ตาม `ALLOW_AI_TRAINING` |
| เครื่องมือค้นหา | Googlebot, Bingbot | อนุญาตหน้าสาธารณะ |

ทุกกลุ่มถูกห้ามเข้า `/admin/`, `/me`, `/applications/`, `/login` ฯลฯ แต่ robots.txt ไม่ใช่ระบบรักษาความปลอดภัย
หน้าส่วนตัวป้องกันด้วยการเข้าสู่ระบบและสิทธิ์ ทุก crawler และคนได้เนื้อหาเดียวกัน ไม่มีการแยกเนื้อหาตาม user agent
ตัวนับ GEO ไม่ใช้ user agent เป็นหลักฐานยืนยันตัวตน

## การทดสอบ

| ทดสอบ | ที่ไหน |
|---|---|
| อ่านหน้าโดยไม่รัน JS แล้วได้ข้อมูลตรงกับฐานข้อมูล, JSON-LD, 404/301, FAQ, ตาราง, ai-index, llms.txt | `app/tests/test_ai_readability.py` (CI) |
| MCP ตอบแล้วตรงกับหน้าเว็บ, fallback 6 กรณี (timeout, เชื่อมต่อไม่ได้, ว่าง, เก่า, ตัวอย่าง, ผิดรูป), ลองใหม่ไม่เกิน 1 ครั้ง, กันโฮสต์อื่น | `app/tests/test_ai_readability.py` (CI) |
| แยก crawler/referral, ให้คะแนนคำตอบ, รายงานไม่สร้างตัวเลขเอง | `app/tests/test_geo.py` (CI) |
| ตัวนับปฏิเสธคำขอที่ไม่มี edge key, หน้า GEO เฉพาะแอดมิน | `app/scripts/smoke_admin.py` (CI) |
| เว็บจริง: หน้า, robots, sitemap, llms.txt, JSON-LD | `app/scripts/aeo_check.py` (ทุกเช้า) |
| เว็บจริง: อ่านหน้าโดยไม่มี JS, MCP จริง, ทั้งสองทางตรงกัน, MCP ล่มแล้วยังตอบจากเว็บ | `app/scripts/dual_path_check.py` (ทุกเช้า) |

workflow `production-check` รันทุกวัน 07:30 น. เวลาไทย การผ่านเทสต์ไม่ได้แปลว่า Google จัดทำดัชนีแล้ว หรือ AI อ้างอิงเว็บแล้ว
ดูการวัดผลจริงที่ [docs/geo/README.md](geo/README.md)
