-- ฝากข้อมูลสมัครตอนหลังบ้านหยุด (web/edge/pending.ts)
-- 1) รันใน Neon > SQL Editor โดยเปลี่ยน CHANGE_ME เป็นรหัสผ่านสุ่มยาว ๆ ของคุณ (อย่า commit รหัสจริง)
-- 2) ที่ Cloudflare > worker spu-ai-ready > Settings > Variables and Secrets เพิ่ม Secret ชื่อ APPLY_DATABASE_URL:
--    postgresql://pending_writer:<รหัสผ่าน>@<host เดิมของ Neon>/<database>?sslmode=require
-- ดูรายชื่อที่ฝากไว้ (ด้วยบัญชีเจ้าของใน SQL Editor):  SELECT * FROM pending_applications ORDER BY created_at;
-- ลบเมื่อนำเข้าระบบรับสมัครแล้ว หรือเมื่อเจ้าของข้อมูลขอ:  DELETE FROM pending_applications WHERE email = '...';

CREATE TABLE IF NOT EXISTS pending_applications (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name    varchar(100) NOT NULL,
    phone        varchar(10)  NOT NULL,
    email        varchar(254) NOT NULL,
    program_slug varchar(120) NOT NULL,
    created_at   timestamptz  NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_pending_email_program ON pending_applications (email, program_slug);

-- บัญชีสำหรับเว็บ: เพิ่มได้อย่างเดียว อ่าน แก้ หรือลบไม่ได้
CREATE ROLE pending_writer LOGIN PASSWORD 'CHANGE_ME';
GRANT USAGE ON SCHEMA public TO pending_writer;
GRANT INSERT ON pending_applications TO pending_writer;
