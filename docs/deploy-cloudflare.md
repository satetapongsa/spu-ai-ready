# Deploy ด้วย Cloudflare

ระบบนี้ใช้ Python + PostgreSQL + Redis ซึ่งรันบน Cloudflare Workers/Pages โดยตรงไม่ได้
วิธีที่ใช้คือ **Cloudflare Tunnel**: รันทั้งระบบด้วย Docker บนเครื่อง server (VPS, เครื่องในมหาวิทยาลัย หรือ cloud ใดก็ได้)
แล้วให้ `cloudflared` ต่อออกไปหา Cloudflare ไม่ต้องเปิด port ใดๆ บน server Cloudflare ทำ HTTPS, WAF และกัน DDoS ให้

```
ผู้ใช้ / AI app --HTTPS--> Cloudflare --tunnel--> cloudflared --> web :8300 / mcp :8301 / mcp-applicant :8302
                                                                 (ทั้งหมดอยู่ใน docker network เดียวกัน)
```

## สิ่งที่ต้องมี

- domain ที่ใช้ DNS ของ Cloudflare (เช่น `spu-ai.example.ac.th` หรือ domain ทดสอบ)
- server ที่มี Docker (RAM 2 GB ขึ้นไป)

## ขั้นตอน

### 1. สร้าง tunnel

Cloudflare dashboard > Zero Trust > Networks > Tunnels > Create a tunnel > Cloudflared > ตั้งชื่อ `spu-ai-ready`
คัดลอก **token** (ข้อความยาวหลัง `--token`) เก็บไว้

### 2. ผูก hostname (Public Hostnames ของ tunnel)

| Public hostname | Service |
|---|---|
| `spu-ai.example.ac.th` | `http://web:8300` |
| `mcp.spu-ai.example.ac.th` | `http://mcp:8301` |
| `apply-mcp.spu-ai.example.ac.th` | `http://mcp-applicant:8302` |

ชื่อ `web`, `mcp`, `mcp-applicant` คือชื่อ service ใน docker compose

### 3. ตั้งค่า `.env` บน server

```
PUBLIC_BASE_URL=https://spu-ai.example.ac.th
MCP_PUBLIC_URL=https://mcp.spu-ai.example.ac.th/mcp
MCP_APPLICANT_URL=https://apply-mcp.spu-ai.example.ac.th/mcp
COOKIE_SECURE=true
TRUST_PROXY_HEADERS=true
BIND_ADDR=127.0.0.1
CLOUDFLARE_TUNNEL_TOKEN=<token จากข้อ 1>
```

สร้างรหัสผ่านและ key ใหม่ทั้งหมด (`POSTGRES_PASSWORD`, `SECRET_KEY`, `ADMIN_PASSWORD`, `ADMISSIONS_API_KEY`) อย่าใช้ค่าจากเครื่องพัฒนา

### 4. รัน

```
docker compose --profile cloudflare up -d --build
docker compose ps
```

เปิด `https://spu-ai.example.ac.th/readyz` ต้องได้ `{"status":"ok",...}`

### 5. ตั้งค่าแนะนำใน Cloudflare

- SSL/TLS: Full, Always Use HTTPS: เปิด
- Security > WAF: rate limiting rule สำหรับ `/login`, `/register`, `/oauth/*` (ระบบมี rate limit ของตัวเองอยู่แล้ว นี่คือชั้นที่สอง)
- Caching: ไม่ cache `/me*`, `/admin*`, `/staff*`, `/oauth/*` (ระบบส่ง `Cache-Control: no-store` ให้อยู่แล้ว)
- Bot Fight Mode: ระวัง อาจบล็อก AI app ที่เรียก MCP ถ้าเปิดให้ยกเว้น hostname ของ MCP

## ทำไม `TRUST_PROXY_HEADERS=true` ปลอดภัยในแบบนี้

port ทั้งหมดผูกกับ `127.0.0.1` (`BIND_ADDR`) คนภายนอกเข้าได้ทาง tunnel เท่านั้น จึงเชื่อ IP จาก `CF-Connecting-IP` ได้
ถ้าเปิด port ออก internet ตรงๆ ต้องตั้งเป็น `false`

## สำรองข้อมูล

```
docker compose exec -T db pg_dump -U spu spu | gzip > backup-$(date +%F).sql.gz
```

ตั้ง cron ทุกวัน และเก็บไว้นอก server

## อัปเดตเวอร์ชัน

```
git pull
docker compose --profile cloudflare up -d --build
```

service `migrate` รัน migration ใหม่ก่อน web เริ่มทุกครั้ง

## ทางเลือกอื่นในอนาคต

- ย้ายฐานข้อมูลไปบริการ managed (Neon, Supabase, RDS): เปลี่ยน `DATABASE_URL` และลบ service `db`
- Cloudflare Containers: ใช้ image เดียวกันนี้ได้ เมื่อบริการพร้อมใช้งานทั่วไป
