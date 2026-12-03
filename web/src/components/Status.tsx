import type { ApiError } from "../api";

export function Loading({ label = "กำลังโหลด" }: { label?: string }) {
  return <p className="loading" role="status"><span className="spinner" aria-hidden="true" />{label}...</p>;
}

export function ErrorBox({ error, onRetry }: { error: ApiError | string; onRetry?: () => void }) {
  const msg = typeof error === "string" ? error : error.message;
  return (
    <div className="panel bad" role="alert">
      <p>{msg}</p>
      {onRetry && <button type="button" className="btn ghost small" onClick={onRetry}>ลองใหม่</button>}
    </div>
  );
}
