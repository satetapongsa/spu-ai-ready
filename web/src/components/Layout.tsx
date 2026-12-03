import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api, type Session } from "../api";
import { usePageSeo } from "../seo";
import { useSession } from "../session";

const NAV = [
  ["/programs", "หลักสูตร"],
  ["/admissions", "รับสมัคร"],
  ["/recommend", "แนะนำสาขา"],
  ["/search", "ค้นหา"],
  ["/chat", "ถามแชทบอท"],
  ["/connect", "เชื่อมต่อ AI"],
] as const;

function ThemeToggle() {
  const [theme, setTheme] = useState(() => document.documentElement.getAttribute("data-theme") ?? "light");
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try { localStorage.setItem("spu_theme", theme); } catch { /* private mode */ }
  }, [theme]);
  return (
    <button type="button" className="theme-toggle" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            aria-label={theme === "dark" ? "เปลี่ยนเป็นโหมดสว่าง" : "เปลี่ยนเป็นโหมดมืด"}>
      {theme === "dark" ? "โหมดสว่าง" : "โหมดมืด"}
    </button>
  );
}

function WakeBanner() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const on = (e: Event) => setSlow((e as CustomEvent<boolean>).detail);
    window.addEventListener("api-slow", on);
    return () => window.removeEventListener("api-slow", on);
  }, []);
  if (!slow) return null;
  return (
    <div className="wake" role="status">
      <span className="spinner" aria-hidden="true" />
      กำลังเชื่อมต่อเซิร์ฟเวอร์ ถ้าไม่มีคนใช้มาสักพัก ครั้งแรกอาจใช้เวลา 30-60 วินาที
    </div>
  );
}

export default function Layout() {
  const { user, set } = useSession();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);

  useEffect(() => { setOpen(false); window.scrollTo(0, 0); }, [pathname]);
  usePageSeo(pathname);

  async function logout() {
    const s = await api<Session>("/api/v1/auth/logout", { body: {} });
    set({ user: null, csrf: s.csrf, consent: false, console_url: null });
    navigate("/");
  }

  return (
    <>
      <a className="skip" href="#main">ข้ามไปเนื้อหา</a>
      <header className="top">
        <div className="wrap top-row">
          <Link to="/" className="brand">SPU <b>AI Ready</b></Link>
          <button type="button" className="menu-btn" aria-expanded={open} aria-controls="mainnav"
                  onClick={() => setOpen(!open)}>เมนู</button>
          <nav id="mainnav" className={open ? "nav open" : "nav"} aria-label="เมนูหลัก">
            {NAV.map(([to, label]) => <NavLink key={to} to={to}>{label}</NavLink>)}
          </nav>
          <div className="acct">
            <ThemeToggle />
            {user ? (
              <>
                <NavLink to="/me" className="who">{user.full_name}</NavLink>
                <button type="button" className="btn link" onClick={logout}>ออกจากระบบ</button>
              </>
            ) : (
              <>
                <NavLink to="/login">เข้าสู่ระบบ</NavLink>
                <Link to="/register" className="btn small">สร้างบัญชีผู้สมัคร</Link>
              </>
            )}
          </div>
        </div>
      </header>
      <WakeBanner />
      <div className="notice">ข้อมูลในระบบนี้เป็นข้อมูลตัวอย่างสำหรับพัฒนาและทดสอบ ยังไม่ใช่ข้อมูลทางการของมหาวิทยาลัย</div>
      <main id="main" className="wrap">
        <Outlet />
      </main>
      <footer className="foot">
        <div className="wrap">
          <p>SPU AI Ready Platform สำหรับมหาวิทยาลัยศรีปทุม พัฒนาโดย{" "}
            <a href="https://taisolution.tech" rel="noopener">บริษัท ที.เอ.ไอ. โซลูชั่นเซอร์วิส จำกัด</a></p>
          <p className="muted">
            <a href="/llms.txt">llms.txt</a> · <a href="/sitemap.xml">sitemap</a> · <Link to="/connect">MCP connector</Link>
          </p>
        </div>
      </footer>
    </>
  );
}
