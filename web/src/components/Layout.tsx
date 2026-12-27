import { useEffect, useState, type FormEvent } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api, type Session } from "../api";
import Icon, { type IconName } from "./Icon";
import { usePageSeo } from "../seo";
import { useSession } from "../session";

// each menu item has an icon and a tint, like the service row of the university's e-Student site
const NAV: [string, string, IconName, string][] = [
  ["/quiz", "หาคณะที่ใช่", "star", "purple"],
  ["/programs", "หลักสูตร", "book", "blue"],
  ["/admissions", "รอบรับสมัคร", "calendar", "pink"],
  ["/chat", "ถาม AI", "chat", "green"],
  ["/apply", "สมัครเรียน", "user", "amber"],
];

function ThemeToggle() {
  const [theme, setTheme] = useState(() => document.documentElement.getAttribute("data-theme") ?? "light");
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try { localStorage.setItem("spu_theme", theme); } catch { /* private mode */ }
  }, [theme]);
  return (
    <button type="button" className="icon-btn" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            aria-label={theme === "dark" ? "เปลี่ยนเป็นโหมดสว่าง" : "เปลี่ยนเป็นโหมดมืด"}
            title={theme === "dark" ? "โหมดสว่าง" : "โหมดมืด"}>
      <Icon name={theme === "dark" ? "sun" : "moon"} />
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

/** Shown once any answer came from the saved copy because the backend is down. */
function FallbackBanner() {
  const [savedAt, setSavedAt] = useState("");
  useEffect(() => {
    const on = (e: Event) => setSavedAt((e as CustomEvent<string>).detail);
    window.addEventListener("api-fallback", on);
    return () => window.removeEventListener("api-fallback", on);
  }, []);
  if (!savedAt) return null;
  return (
    <div className="wake" role="status">
      อยู่ระหว่างปรับปรุงระบบ: ข้อมูลหลักสูตรและการรับสมัคร ณ วันที่
      {" "}{new Date(savedAt).toLocaleDateString("th-TH", { dateStyle: "long" })} และแบบทดสอบใช้งานได้ตามปกติ
      การสมัครเรียนฝากข้อมูลไว้ก่อนได้ ส่วนแชต AI และการเข้าสู่ระบบจะกลับมาให้บริการโดยเร็ว
    </div>
  );
}

export default function Layout() {
  const { user, set, can_manage } = useSession();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const chat = pathname === "/chat"; // the chat takes the whole window: no menu row, no footer
  const [q, setQ] = useState("");

  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  usePageSeo(pathname);

  async function logout() {
    const s = await api<Session>("/api/v1/auth/logout", { body: {} });
    set({ user: null, csrf: s.csrf, consent: false, console_url: null });
    navigate("/");
  }

  function search(e: FormEvent) {
    e.preventDefault();
    if (q.trim()) navigate(`/search?q=${encodeURIComponent(q.trim())}`);
  }

  return (
    <>
      <a className="skip" href="#main">ข้ามไปเนื้อหา</a>
      <header className="top">
        <div className="wrap top-row">
          <Link to="/" className="brand" aria-label="SPU AI Ready หน้าแรก">
            <img src="/favicon.svg" alt="" width="44" height="44" />
            <span>
              <span className="brand-name">SPU AI Ready <em>AI</em></span>
              <span className="brand-sub">Sripatum University</span>
            </span>
          </Link>
          <form className="top-search" role="search" onSubmit={search}>
            <Icon name="search" size={18} />
            <label htmlFor="topq" className="sr-only">ค้นหา</label>
            <input id="topq" value={q} onChange={(e) => setQ(e.target.value)} maxLength={200}
                   placeholder="ค้นหาหลักสูตร ค่าเทอม ทุน รอบสมัคร" />
          </form>
          <div className="acct">
            <ThemeToggle />
            {user ? (
              <>
                {can_manage && (
                  <NavLink to="/admin" className="icon-btn" aria-label="ระบบจัดการ" title="ระบบจัดการ"><Icon name="shield" /></NavLink>
                )}
                <NavLink to="/me" className="who" title="ใบสมัครของฉัน"><Icon name="user" size={18} /> {user.full_name}</NavLink>
                <button type="button" className="icon-btn" onClick={logout} aria-label="ออกจากระบบ" title="ออกจากระบบ">
                  <Icon name="logout" />
                </button>
              </>
            ) : (
              <>
                <NavLink to="/login" className="login-link">เข้าสู่ระบบ</NavLink>
                <Link to="/apply" className="btn small">สมัครเรียน</Link>
              </>
            )}
          </div>
        </div>
        {!chat && (
          <nav className="services" aria-label="เมนูหลัก">
            <div className="wrap services-row">
              {NAV.map(([to, label, icon, tint]) => (
                <NavLink key={to} to={to} end={to === "/"} className={`svc tint-${tint}`}>
                  <span className="svc-ico"><Icon name={icon} /></span>
                  <span>{label}</span>
                </NavLink>
              ))}
            </div>
          </nav>
        )}
      </header>
      <WakeBanner />
      <FallbackBanner />
      <main id="main" className={chat ? "chat-main" : "wrap"}>
        <Outlet />
      </main>
      {!chat && (
        <footer className="foot">
          <p className="wrap foot-line">
            พัฒนาโดย <a href="https://www.spu.ac.th" rel="noopener">คณะเทคโนโลยีสารสนเทศ สาขาวิชาวิศวกรรมคอมพิวเตอร์ มหาวิทยาลัยศรีปทุม</a>
            {" · "}ข้อมูลจาก <a href="https://www.spu.ac.th" rel="noopener">spu.ac.th</a> (ระบบทดลอง ตรวจสอบก่อนสมัคร)
          </p>
        </footer>
      )}
    </>
  );
}
