import { api, apiForm, type DocSlot } from "../api";

export const DOC_EDITABLE = ["draft", "submitted", "received"];
const kb = (n: number) => `${Math.max(1, Math.round(n / 1024))} KB`;

/** Proof documents 1-4 of one application: upload, download and remove while the application is still editable. */
export default function Documents({ appId, status, docs, onChange, run }: {
  appId: number; status: string; docs: DocSlot[];
  onChange: (docs: DocSlot[]) => void; run: (fn: () => Promise<void>) => Promise<void>;
}) {
  const editable = DOC_EDITABLE.includes(status);
  const base = `/api/v1/me/applications/${appId}/documents`;
  const upload = (kind: string, f: File | undefined) => f && run(async () => {
    const fd = new FormData();
    fd.append("kind", kind);
    fd.append("file", f);
    onChange((await apiForm<{ documents: DocSlot[] }>(base, fd)).documents);
  });
  const remove = (kind: string) => run(async () => {
    onChange((await api<{ documents: DocSlot[] }>(`${base}/${kind}/delete`, { body: {} })).documents);
  });
  return (
    <>
      <ol className="doc-list">
        {docs.map((d) => (
          <li key={d.kind} className={d.uploaded ? "has" : ""}>
            <span className="doc-name">{d.kind_th}</span>
            {d.uploaded && d.file ? (
              <span className="doc-file">
                <a href={`${base}/${d.kind}`} download>{d.file.filename}</a> <span className="muted small">({kb(d.file.size)})</span>
                {editable && <button type="button" className="btn link" onClick={() => void remove(d.kind)}>ลบ</button>}
              </span>
            ) : editable ? (
              <label className="btn ghost small">แนบไฟล์
                <input type="file" className="sr-only" accept="application/pdf,image/jpeg,image/png,.pdf,.jpg,.jpeg,.png"
                       onChange={(e) => { void upload(d.kind, e.target.files?.[0]); e.target.value = ""; }} />
              </label>
            ) : <span className="muted small">ไม่ได้แนบ</span>}
          </li>
        ))}
      </ol>
      {editable && <p className="small muted">PDF, JPG หรือ PNG ไม่เกิน 5 MB ต่อไฟล์ ถ่ายรูปจากมือถือได้ แก้ได้จนกว่าจะเริ่มพิจารณา</p>}
    </>
  );
}
