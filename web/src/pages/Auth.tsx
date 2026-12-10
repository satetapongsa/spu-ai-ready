import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, ApiError, type User } from "../api";
import { ErrorBox } from "../components/Status";
import { useSession } from "../session";

function nextPath(raw: string | null): string {
  return raw && raw.startsWith("/") && !raw.startsWith("//") ? raw : "/me";
}

export function Login() {
  const { set } = useSession();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api<{ user: User; csrf: string }>("/api/v1/auth/login", { body: { email, password } });
      set({ user: r.user, csrf: r.csrf });
      navigate(nextPath(params.get("next")));
    } catch (err) {
      setError(err as ApiError);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="narrow">
      <h1>เข้าสู่ระบบ</h1>
      {error && <ErrorBox error={error} />}
      <form className="form" onSubmit={submit}>
        <label>อีเมล<input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
        <label>รหัสผ่าน<input type="password" autoComplete="current-password" value={password}
                              onChange={(e) => setPassword(e.target.value)} required /></label>
        <button className="btn" disabled={busy}>{busy ? "กำลังเข้าสู่ระบบ..." : "เข้าสู่ระบบ"}</button>
      </form>
      <p><Link to="/forgot-password">ลืมรหัสผ่าน?</Link></p>
      <p>ยังไม่มีบัญชี <Link to="/register">สร้างบัญชีผู้สมัคร</Link></p>
    </section>
  );
}

export function Register() {
  const { set } = useSession();
  const navigate = useNavigate();
  const [f, setF] = useState({ full_name: "", email: "", password: "" });
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api<{ user: User; csrf: string }>("/api/v1/auth/register", { body: f });
      set({ user: r.user, csrf: r.csrf, consent: false });
      navigate("/me");
    } catch (err) {
      setError(err as ApiError);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="narrow">
      <h1>สร้างบัญชีผู้สมัคร</h1>
      <p className="muted">ใช้ยื่นใบสมัคร ติดตามสถานะ และให้แอป AI ของคุณช่วยสมัครได้</p>
      {error && <ErrorBox error={error} />}
      <form className="form" onSubmit={submit}>
        <label>ชื่อ-นามสกุล<input autoComplete="name" value={f.full_name} maxLength={200}
                                 onChange={(e) => setF({ ...f, full_name: e.target.value })} required /></label>
        <label>อีเมล<input type="email" autoComplete="email" value={f.email} maxLength={254}
                           onChange={(e) => setF({ ...f, email: e.target.value })} required /></label>
        <label>รหัสผ่าน (อย่างน้อย 10 ตัวอักษร)<input type="password" autoComplete="new-password" minLength={10}
                           value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} required /></label>
        <button className="btn" disabled={busy}>{busy ? "กำลังสร้างบัญชี..." : "สร้างบัญชี"}</button>
      </form>
      <p>มีบัญชีแล้ว <Link to="/login">เข้าสู่ระบบ</Link></p>
    </section>
  );
}
