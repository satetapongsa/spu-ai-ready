import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, setCsrf, type Session } from "./api";

interface Ctx extends Session { ready: boolean; refresh: () => Promise<void>; set: (s: Partial<Session>) => void }

const SessionContext = createContext<Ctx | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<Session>({ user: null, csrf: "", consent: false, console_url: null });
  const [ready, setReady] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const s = await api<Session>("/api/v1/session");
      setCsrf(s.csrf);
      setState(s);
    } finally {
      setReady(true);
    }
  }, []);

  const set = useCallback((s: Partial<Session>) => {
    if (s.csrf) setCsrf(s.csrf);
    setState((old) => ({ ...old, ...s }));
  }, []);

  useEffect(() => { refresh().catch(() => undefined); }, [refresh]);

  return <SessionContext.Provider value={{ ...state, ready, refresh, set }}>{children}</SessionContext.Provider>;
}

export function useSession(): Ctx {
  const c = useContext(SessionContext);
  if (!c) throw new Error("useSession outside SessionProvider");
  return c;
}
