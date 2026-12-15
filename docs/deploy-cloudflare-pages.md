# หน้าเว็บ React บน Cloudflare (ไม่ต้องมี domain)

หน้าเว็บ (`web/`) เป็นไฟล์ static ที่ Cloudflare ส่งจากเครื่องใกล้ผู้ใช้ทั่วโลก เปิดได้ทันทีแม้หลังบ้านบน Render กำลังหลับ
ได้ที่อยู่ฟรีแบบ `https://<ชื่อโปรเจค>.<บัญชี>.workers.dev` (หรือ `.pages.dev` ถ้าใช้ Pages)

```
browser --> Cloudflare Workers static assets (React app)
              |  /api/*, /llms.txt, /robots.txt, /sitemap.xml
              v
            Worker (web/edge/worker.ts) --HTTPS--> Render: spu-web (FastAPI) --> PostgreSQL
```

Worker ส่งต่อคำขอ API ไปหลังบ้านบนโดเมนเดียวกัน cookie ของ session จึงเป็น first-party ไม่ต้องตั้ง CORS

## ขั้นตอน (Cloudflare Workers, แบบที่ Cloudflare แนะนำตอนนี้)

repo มี `wrangler.jsonc` และ `package.json` ที่ root แล้ว ใช้ค่าตั้งต้นของ Cloudflare ได้เลย

1. Cloudflare dashboard > **Workers & Pages** > **Create** > **Import a repository** > เลือก `spu-ai-ready`
2. ตั้งค่า build (ค่าตั้งต้นใช้ได้):

   | ช่อง | ค่า |
   |---|---|
   | Build command | `npm run build` |
   | Deploy command | `npx wrangler deploy` |
   | Root directory | `/` |

3. กด **Deploy** ได้ที่อยู่ `https://spu-ai-ready.<บัญชี>.workers.dev` (ดูในแท็บ Overview / Domains)
4. Render > **Environment Groups** > `spu-shared` เพิ่ม `SITE_URL` = ที่อยู่จากข้อ 3

ที่อยู่หลังบ้านตั้งไว้ใน `wrangler.jsonc` (`vars.BACKEND_URL`) ถ้าชื่อ service บน Render เปลี่ยน ให้แก้ที่ไฟล์นี้แล้ว push
push ขึ้น `main` เมื่อไร Cloudflare build และ deploy ใหม่ให้เอง

### EDGE_KEY: ให้หลังบ้านรู้ IP จริงของผู้ใช้

Render อยู่หลัง Cloudflare ซึ่งตั้ง `CF-Connecting-IP` เป็นที่อยู่ของ worker ถ้าไม่มี key นี้ ผู้ใช้ทุกคนที่มาทางเว็บจะใช้
rate limit ก้อนเดียวกัน ตั้งค่าเดียวกัน (สุ่มยาว 32 ตัวขึ้นไป) ไว้ 2 ที่:

1. Cloudflare: `npx wrangler secret put EDGE_KEY` (หรือ Worker > Settings > Variables and Secrets > แบบ Secret)
2. Render > `spu-web` > Environment: `EDGE_KEY`

worker ส่ง `X-SPU-Client-IP` พร้อม `X-SPU-Edge-Key` หลังบ้านเชื่อ IP นั้นเฉพาะเมื่อ key ตรง ถ้าไม่ตรงใช้ `CF-Connecting-IP`
และไม่อ่าน `X-Forwarded-For` เลย (คนที่ยิงตรงไปที่ onrender.com ใส่อะไรไว้ต้นรายการก็ได้)

### ถ้าใช้ Cloudflare Pages แทน

Root directory `web`, Build command `npm run build`, Output `dist`, ตั้ง environment variable `BACKEND_URL`
(Pages ใช้ `web/functions/[[path]].ts` ส่วน Workers ใช้ `web/edge/worker.ts` ทั้งคู่เรียกโค้ด proxy ตัวเดียวกัน)

## เปลี่ยนชื่อเว็บ หรือใส่โดเมนของตัวเอง

Worker เปลี่ยนลิงก์ทุกจุดให้เป็นโดเมนที่ผู้ใช้เปิดเข้ามาเอง (canonical, รูปพรีวิวลิงก์, JSON-LD, sitemap.xml,
robots.txt, llms.txt และลิงก์ใน API) หลังบ้านบอกที่อยู่ที่ตัวเองใช้ผ่าน header `X-SPU-Site-Url` แล้ว Worker แทนที่ด้วยโดเมนจริง
หน้าเว็บจึงใช้ได้ทันทีแม้ `SITE_URL` บน Render ยังเป็นชื่อเก่า

- **เปลี่ยนชื่อ workers.dev**: Workers & Pages > Account details > Subdomain (ชื่อนี้ใช้กับทุก worker ในบัญชี ลิงก์เก่าใช้ไม่ได้ทันที)
- **โดเมนที่ซื้อเอง**: ซื้อหรือย้าย DNS มาที่ Cloudflare แล้วไปที่ worker `spu-ai-ready` > Settings > Domains & Routes >
  Add > Custom domain ใส่ เช่น `aiready.example.com` (Cloudflare ออก HTTPS ให้เอง)
- **subdomain ของมหาวิทยาลัย** (เช่น `aiready.spu.ac.th`): ถ้า DNS ของมหาวิทยาลัยอยู่บน Cloudflare ใช้วิธีเดียวกับข้อบน
  ถ้าไม่อยู่ ให้ฝ่าย IT ชี้ CNAME มาที่ worker ผ่าน Cloudflare for SaaS หรือย้ายเฉพาะ subdomain นั้นมาเป็น zone บน Cloudflare

หลังได้โดเมนหลักแล้ว ให้แก้ `SITE_URL` ใน Render > Environment Groups > `spu-shared` (ถ้าตั้งไว้ใน service ใดด้วย ให้แก้ที่นั่นด้วย
เพราะค่าของ service ทับค่าของ group) แล้ว Manual Deploy ทั้ง spu-web, spu-mcp และ spu-mcp-applicant
ค่านี้ใช้กับลิงก์ที่ไม่ได้ผ่าน Worker: ลิงก์ที่ MCP ส่งให้ AI, หน้า OAuth และ IndexNow

## อะไรอยู่ที่ไหน

| ส่วน | ที่อยู่ | หมายเหตุ |
|---|---|---|
| หน้าเว็บสำหรับผู้ใช้ | `https://<project>.pages.dev` | React, เร็ว, ไม่หลับ |
| API + ฐานข้อมูล | Render `spu-web` | ผู้ใช้ไม่ต้องเข้าตรง |
| หน้าจัดการ (ผู้ดูแล / เจ้าหน้าที่) | `https://spu-web-xxxx.onrender.com/admin` | ยังเป็นหน้า server-rendered บน Render |
| MCP สำหรับ AI | `https://spu-mcp-xxxx.onrender.com/mcp`, `https://spu-mcp-applicant-xxxx.onrender.com/mcp` | AI เรียกตรง |
| หน้า login ของ connector (OAuth) | บน Render `spu-web` | AI พาผู้ใช้ไปเอง |

## หลังบ้านหลับ (Render แผนฟรี)

- หน้าเว็บเปิดทันทีเสมอ แต่ข้อมูลครั้งแรกหลังว่างนาน 15 นาทีอาจรอ 30-60 วินาที หน้าเว็บจะขึ้นแถบ "กำลังเชื่อมต่อเซิร์ฟเวอร์"
- ตัวปลุกหลักตอนนี้: **UptimeRobot** เรียก `/healthz` ของทั้ง 3 service ทุก 5 นาที (`/healthz` รับทั้ง GET และ HEAD)
  ใช้ URL `https://spu-web-ezwc.onrender.com/healthz`, `https://spu-mcp.onrender.com/healthz`, `https://spu-mcp-applicant.onrender.com/healthz`
  (อย่าใช้ `/mcp` ได้ 401) ปลุกตลอด 24 ชม. 3 service ใช้ประมาณ 2,200 ชม./เดือน เกินโควตาฟรี 750 ชม. ของ Render
  ถ้ายังใช้แผนฟรี ให้ตั้ง maintenance window ใน UptimeRobot (เช่นหยุดปลุก 22:00-07:00) หรือปลุกเฉพาะ `spu-web`
- ตัวปลุกสำรอง: Worker มี Cron ทุก 5 นาที (`web/edge/wake.ts`) เรียก `/healthz` ของ service บน Render ตามที่ตั้งไว้
  ตั้งค่าได้ที่ Cloudflare > worker `spu-ai-ready` > Settings > Variables and Secrets (แบบ Text) ไม่ต้องแก้โค้ด
  และ deploy ใหม่จะไม่ลบค่าเหล่านี้ (`keep_vars` ใน `wrangler.jsonc`)

| ตัวแปร | ตัวอย่าง | ค่าเริ่มต้น | ความหมาย |
|---|---|---|---|
| `WAKE_ENABLED` | `off` | `on` | ปิด/เปิดตัวปลุก |
| `WAKE_URLS` | `https://spu-web-xxxx.onrender.com,https://spu-mcp.onrender.com` | `BACKEND_URL` | service ที่จะปลุก (https เท่านั้น สูงสุด 5) |
| `WAKE_HOURS` | `8-20` หรือ `0-24` | `8-20` | ช่วงเวลาไทยที่ปลุก (ชั่วโมงเริ่ม-ชั่วโมงจบ) |
| `WAKE_DAYS` | `weekdays` หรือ `mon,wed,fri` | `all` | วันที่ปลุก |
| `WAKE_EVERY_MIN` | `5`, `10`, `15` | `10` | ปลุกทุกกี่นาที (Render หลับหลังว่าง 15 นาที) |

- ผลการปลุกดูได้ที่ worker > Observability > Logs (บรรทัด `wake ...`)
- ถ้าใช้ UptimeRobot อยู่แล้ว ตั้ง `WAKE_ENABLED=off` จะได้ไม่ปลุกซ้ำ
- ชั่วโมงฟรีของ Render รวม 750 ชม./เดือนต่อบัญชี (นับทุก service รวมกัน) ปลุก 1 service 12 ชม./วัน ใช้ประมาณ 372 ชม.
  ปลุก 3 service 12 ชม./วัน ใช้ประมาณ 1,116 ชม. ซึ่งเกินโควตา ถ้าจะปลุกหลาย service ให้ลดชั่วโมง เช่น 2 service `9-18`
  (ประมาณ 560 ชม.) หรือ 3 service `9-16` (ประมาณ 650 ชม.)

## ทดสอบบนเครื่อง

```powershell
docker compose up -d          # หลังบ้านที่ :8300
cd web; npm install; npm run dev   # หน้าเว็บที่ http://localhost:5173 (Vite ส่งต่อ /api ไป :8300)
```

## AI อ่านหน้าเว็บได้ไหม

bot ของ AI ส่วนใหญ่ไม่รัน JavaScript จึงอ่านเนื้อหาในหน้า React ไม่ได้ ระบบจึงเตรียมไว้ 3 ทาง:
`/llms.txt` และ `/sitemap.xml` (ส่งต่อจากหลังบ้านบนโดเมนเดียวกัน), หน้า server-rendered บน Render ที่มี JSON-LD,
และ MCP server ที่ AI เรียกข้อมูลได้ตรงๆ
