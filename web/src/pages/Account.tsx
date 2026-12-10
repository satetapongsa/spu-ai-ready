import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api";
import { ErrorBox, Loading } from "../components/Status";
import { useSession } from "../session";

/** The one-time token from the link's #t=... part; removed from the address bar at once (not kept in history). */
function takeToken(): string {
  const t = new URLSearchParams(window.location.hash.slice(1)).get("t") ?? "";
  if (window.location.hash) window.history.replaceState(null, "", window.location.pathname);
  return t;
}

export function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api("/api/v1/auth/forgot", { body: { email } });
      setSent(true);
    } catch (err) {
      setError(err as ApiError);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="narrow">
      <h1>ลืมรหัสผ่าน</h1>
      {sent ? (
        <div className="panel ok" role="status">
          <p>ถ้าอีเมล <b>{email}</b> มีบัญชีอยู่ เราส่งลิงก์ตั้งรหัสผ่านใหม่ไปแล้ว ลิงก์ใช้ได้ 30 นาที</p>
          <p className="muted small">ไม่เห็นอีเมล? ดูในจดหมายขยะ หรือรอสักครู่แล้วขอใหม่</p>
        </div>
      ) : (
        <>
          <p className="muted">กรอกอีเมลที่ใช้สมัคร เราจะส่งลิงก์ตั้งรหัสผ่านใหม่ให้</p>
          {error && <ErrorBox error={error} />}
          <form className="form" onSubmit={submit}>
            <label>อีเมล<input type="email" autoComplete="email" value={email} maxLength={254}
                               onChange={(e) => setEmail(e.target.value)} required /></label>
            <button className="btn" disabled={busy}>{busy ? "กำลังส่ง..." : "ส่งลิงก์ตั้งรหัสผ่านใหม่"}</button>
          </form>
        </>
      )}
      <p><Link to="/login">กลับไปเข้าสู่ระบบ</Link></p>
    </section>
  );
}

export function ResetPassword() {
  const { set } = useSession();
  const token = useRef(takeToken());
  const [pw, setPw] = useState("");
  const [again, setAgain] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (pw !== again) { setError("รหัสผ่านสองช่องไม่ตรงกัน"); return; }
    setBusy(true);
    setError(null);
    try {
      const r = await api<{ csrf: string }>("/api/v1/auth/reset", { body: { token: token.current, password: pw } });
      set({ user: null, csrf: r.csrf, consent: false, console_url: null });
      setDone(true);
    } catch (err) {
      setError(err as ApiError);
    } finally {
      setBusy(false);
    }
  }

  if (!token.current) {
    return (
      <section className="narrow">
        <h1>ตั้งรหัสผ่านใหม่</h1>
        <p className="panel warn">ลิงก์ไม่ครบ กรุณาเปิดจากปุ่มในอีเมลอีกครั้ง หรือ <Link to="/forgot-password">ขอลิงก์ใหม่</Link></p>
      </section>
    );
  }
  return (
    <section className="narrow">
      <h1>ตั้งรหัสผ่านใหม่</h1>
      {done ? (
        <div className="panel ok" role="status">
          <p>ตั้งรหัสผ่านใหม่แล้ว ทุกเครื่องที่เคยเข้าสู่ระบบไว้ถูกออกจากระบบเพื่อความปลอดภัย</p>
          <Link to="/login" className="btn">เข้าสู่ระบบด้วยรหัสผ่านใหม่</Link>
        </div>
      ) : (
        <>
          {error && <ErrorBox error={error} />}
          <form className="form" onSubmit={submit}>
            <label>รหัสผ่านใหม่ (อย่างน้อย 10 ตัวอักษร)<input type="password" autoComplete="new-password" minLength={10}
                     maxLength={200} value={pw} onChange={(e) => setPw(e.target.value)} required /></label>
            <label>พิมพ์รหัสผ่านใหม่อีกครั้ง<input type="password" autoComplete="new-password" minLength={10}
                     maxLength={200} value={again} onChange={(e) => setAgain(e.target.value)} required /></label>
            <button className="btn" disabled={busy}>{busy ? "กำลังบันทึก..." : "ตั้งรหัสผ่านใหม่"}</button>
          </form>
          <p className="muted small">ลิงก์หมดอายุแล้ว? <Link to="/forgot-password">ขอลิงก์ใหม่</Link></p>
        </>
      )}
    </section>
  );
}

export function VerifyEmail() {
  const { user, set } = useSession();
  const started = useRef(false);
  const [state, setState] = useState<"busy" | "ok" | "fail">("busy");
  const [error, setError] = useState<ApiError | string | null>(null);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const token = takeToken();
    if (!token) { setState("fail"); setError("ลิงก์ไม่ครบ กรุณาเปิดจากปุ่มในอีเมลอีกครั้ง"); return; }
    api<{ user: { email_verified: boolean } | null }>("/api/v1/auth/verify", { body: { token } })
      .then((r) => {
        if (r.user && user) set({ user: { ...user, email_verified: true } });
        setState("ok");
      })
      .catch((e: ApiError) => { setError(e); setState("fail"); });
  });

  return (
    <section className="narrow">
      <h1>ยืนยันอีเมล</h1>
      {state === "busy" && <Loading label="กำลังยืนยัน" />}
      {state === "ok" && (
        <div className="panel ok" role="status">
          <p>ยืนยันอีเมลเรียบร้อยแล้ว ขอบคุณครับ</p>
          <Link to={user ? "/me" : "/login"} className="btn">{user ? "ไปที่บัญชีของฉัน" : "เข้าสู่ระบบ"}</Link>
        </div>
      )}
      {state === "fail" && (
        <>
          {error && <ErrorBox error={error} />}
          <p className="muted">เข้าสู่ระบบแล้วกด "ส่งลิงก์ยืนยันอีกครั้ง" ที่หน้าบัญชีของฉัน</p>
        </>
      )}
    </section>
  );
}

/** Shown on the account page until the address is confirmed. */
export function VerifyBanner() {
  const { user } = useSession();
  const [state, setState] = useState<"idle" | "busy" | "sent">("idle");
  const [error, setError] = useState<ApiError | null>(null);
  if (!user || user.email_verified) return null;

  async function resend() {
    setState("busy");
    setError(null);
    try {
      await api("/api/v1/auth/verify/send", { body: {} });
      setState("sent");
    } catch (e) {
      setError(e as ApiError);
      setState("idle");
    }
  }

  return (
    <div className="panel warn verify-banner" role="status">
      <p>ยังไม่ได้ยืนยันอีเมล <b>{user.email}</b> กดลิงก์ในอีเมลที่เราส่งไป เพื่อให้ได้รับแจ้งผลการสมัครแน่นอน</p>
      {state === "sent"
        ? <p className="ok-text">ส่งลิงก์ใหม่แล้ว ดูในกล่องจดหมาย (รวมถึงจดหมายขยะ)</p>
        : <button type="button" className="btn small ghost" disabled={state === "busy"} onClick={() => void resend()}>
            {state === "busy" ? "กำลังส่ง..." : "ส่งลิงก์ยืนยันอีกครั้ง"}</button>}
      {error && <ErrorBox error={error} />}
    </div>
  );
}
