# หน้าเว็บ React บน Cloudflare Pages (ไม่ต้องมี domain)

หน้าเว็บ (`web/`) เป็นไฟล์ static ที่ Cloudflare ส่งจากเครื่องใกล้ผู้ใช้ทั่วโลก เปิดได้ทันทีแม้หลังบ้านบน Render กำลังหลับ
ได้ที่อยู่ฟรีแบบ `https://<ชื่อโปรเจค>.pages.dev`

```
browser --> Cloudflare Pages (React app, ไฟล์ static)
              |  /api/*, /llms.txt, /robots.txt, /sitemap.xml
              v
            Pages Function (functions/[[path]].ts) --HTTPS--> Render: spu-web (FastAPI) --> PostgreSQL
```

Pages Function ส่งต่อคำขอ API ไปหลังบ้านบนโดเมนเดียวกัน cookie ของ session จึงเป็น first-party ไม่ต้องตั้ง CORS

## ขั้นตอน (ครั้งแรก)

1. Cloudflare dashboard > **Workers & Pages** > **Create** > แท็บ **Pages** > **Connect to Git** > เลือก repo `spu-ai-ready`
2. ตั้งค่า build:

   | ช่อง | ค่า |
   |---|---|
   | Framework preset | `React (Vite)` หรือ None |
   | Root directory | `web` |
   | Build command | `npm run build` |
   | Build output directory | `dist` |

3. **Environment variables** (Production) เพิ่ม `BACKEND_URL` = `https://spu-web-xxxx.onrender.com` (ที่อยู่จริงของ spu-web, ไม่มี `/` ท้าย)
4. กด **Save and Deploy** ได้ที่อยู่ `https://spu-ai-ready.pages.dev` (ชื่อจริงดูในหน้าโปรเจค)
5. กลับไป Render > **Environment Groups** > `spu-shared` เพิ่ม `SITE_URL` = ที่อยู่ pages.dev จากข้อ 4 แล้ว Save
   (ลิงก์ที่ AI และอีเมลส่งให้ผู้ใช้ เช่น หน้ายืนยันใบสมัคร จะชี้มาที่หน้าเว็บนี้)

หลังจากนี้ push ขึ้น `main` เมื่อไร Cloudflare build ใหม่ให้เอง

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
- ปลุกล่วงหน้าอัตโนมัติ: workflow `.github/workflows/keep-awake.yml` เรียก `/healthz` ทุก 10 นาทีช่วง 08:00-20:00 น.
  เปิดใช้โดยตั้ง GitHub repo > Settings > Secrets and variables > Actions > **Variables** > `SPU_WEB_URL` = ที่อยู่ spu-web
- ชั่วโมงฟรีของ Render รวม 750 ชม./เดือนต่อบัญชี การปลุก 12 ชม./วัน ใช้ประมาณ 370 ชม. ถ้าบัญชีมี service อื่นที่ไม่หลับด้วยให้ระวังโควตา

## ทดสอบบนเครื่อง

```powershell
docker compose up -d          # หลังบ้านที่ :8300
cd web; npm install; npm run dev   # หน้าเว็บที่ http://localhost:5173 (Vite ส่งต่อ /api ไป :8300)
```

## AI อ่านหน้าเว็บได้ไหม

bot ของ AI ส่วนใหญ่ไม่รัน JavaScript จึงอ่านเนื้อหาในหน้า React ไม่ได้ ระบบจึงเตรียมไว้ 3 ทาง:
`/llms.txt` และ `/sitemap.xml` (ส่งต่อจากหลังบ้านบนโดเมนเดียวกัน), หน้า server-rendered บน Render ที่มี JSON-LD,
และ MCP server ที่ AI เรียกข้อมูลได้ตรงๆ
