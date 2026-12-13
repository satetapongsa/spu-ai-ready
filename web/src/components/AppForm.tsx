import type { Faculty, FormField, FormSchema, FormValues, Round } from "../api";
import { thDate } from "../format";

/** Client-side check (the server checks again): required fields that are shown, and their formats. */
export function formProblems(schema: FormSchema, v: FormValues, pick: { program: string; round: string }): Record<string, string> {
  const out: Record<string, string> = {};
  if (!pick.program) out.program_id = "กรุณาเลือกสาขา";
  if (!pick.round) out.round_id = "กรุณาเลือกรอบ";
  for (const sec of schema.sections) {
    for (const f of sec.fields) {
      if (!isShown(f, v)) continue;
      const val = v[f.key];
      const empty = val === undefined || val === "" || val === false;
      if (f.req && empty) { out[f.key] = "กรุณากรอก"; continue; }
      if (empty) continue;
      const text = f.type === "tel" ? String(val).replace(/[\s-]/g, "") : String(val);
      if (f.pattern && !new RegExp(f.pattern).test(text)) out[f.key] = "รูปแบบไม่ถูกต้อง";
      if (f.type === "number" && !(Number(val) >= 0 && Number(val) <= 4)) out[f.key] = "0.00-4.00";
    }
  }
  return out;
}

export const isShown = (f: FormField, v: FormValues) =>
  !f.show_if || Object.entries(f.show_if).every(([k, want]) => v[k] === want);

/** Only the fields that are shown and filled. */
export function formPayload(schema: FormSchema, v: FormValues): FormValues {
  const out: FormValues = {};
  for (const sec of schema.sections) {
    for (const f of sec.fields) {
      const val = v[f.key];
      if (isShown(f, v) && val !== undefined && val !== "" && val !== false) out[f.key] = val;
    }
  }
  return out;
}

const AUTOCOMPLETE: Record<string, string> = {
  phone: "tel", first_name_en: "given-name", last_name_en: "family-name", birth_date: "bday",
  postal_code: "postal-code", house_no: "address-line1",
};

function Field({ f, value, error, onChange }: { f: FormField; value: FormValues[string]; error?: string;
                                                 onChange: (v: string | boolean) => void }) {
  const id = `f-${f.key}`;
  const cls = `af-field w${f.w ?? 1}${error ? " bad" : ""}`;
  const label = <>{f.label}{f.req && <b className="req" aria-hidden="true">*</b>}</>;
  const help = (
    <>
      {f.hint && <small className="hint" id={`${id}-h`}>{f.hint}</small>}
      {error && <small className="msg" role="alert">{error}</small>}
    </>
  );
  if (f.type === "radio") {
    return (
      <fieldset className={cls}>
        <legend>{label}</legend>
        <div className="af-pills">
          {f.opts!.map((o) => (
            <label key={o} className="af-pill">
              <input type="radio" name={f.key} value={o} checked={value === o} onChange={() => onChange(o)} />
              <span>{o}</span>
            </label>
          ))}
        </div>
        {help}
      </fieldset>
    );
  }
  if (f.type === "check") {
    return (
      <div className={cls}>
        <label className="check">
          <input id={id} type="checkbox" checked={value === true} onChange={(e) => onChange(e.target.checked)} />
          <span>{f.label}{f.req && <b className="req" aria-hidden="true">*</b>}</span>
        </label>
        {help}
      </div>
    );
  }
  return (
    <label className={cls} htmlFor={id}>
      <span className="af-label">{label}</span>
      {f.type === "select" ? (
        <select id={id} value={String(value ?? "")} required={f.req} aria-invalid={!!error}
                onChange={(e) => onChange(e.target.value)}>
          <option value="">เลือก{f.label}</option>
          {f.opts!.map((o) => <option key={o} value={o}>{o}</option>)}
        </select>
      ) : (
        <input id={id} value={String(value ?? "")} required={f.req} aria-invalid={!!error} maxLength={f.max}
               placeholder={f.ph} aria-describedby={f.hint ? `${id}-h` : undefined}
               type={f.type === "number" ? "text" : f.type} autoComplete={AUTOCOMPLETE[f.key]}
               inputMode={f.type === "number" ? "decimal" : f.type === "tel" ? "tel" : undefined}
               onChange={(e) => onChange(e.target.value)} />
      )}
      {help}
    </label>
  );
}

interface Props {
  schema: FormSchema; values: FormValues; onChange: (key: string, v: string | boolean) => void;
  errors: Record<string, string>; faculties: Faculty[]; rounds: Round[];
  pick: { program: string; round: string }; onPick: (p: { program: string; round: string }) => void;
  /** extra fields shown at the end of section 1 (email and password for a new account) */
  account?: React.ReactNode;
}

/** The application form in the university's layout: numbered sections on a 4-column grid. */
export default function AppForm({ schema, values, onChange, errors, faculties, rounds, pick, onPick, account }: Props) {
  return (
    <div className="af">
      {schema.sections.map((sec) => (
        <section key={sec.id} className="af-sec" aria-labelledby={`sec-${sec.id}`}>
          <h2 id={`sec-${sec.id}`}>{sec.title}</h2>
          <div className="af-grid">
            {sec.id === "program" ? (
              <>
                <label className={`af-field w4${errors.program_id ? " bad" : ""}`}>
                  <span className="af-label">คณะ / สาขา<b className="req" aria-hidden="true">*</b></span>
                  <select value={pick.program} required onChange={(e) => onPick({ ...pick, program: e.target.value })}>
                    <option value="">เลือกสาขา / หลักสูตร</option>
                    {faculties.map((fac) => (
                      <optgroup key={fac.slug} label={fac.name_th}>
                        {fac.programs.filter((p) => p.is_open).map((p) => <option key={p.id} value={p.id}>{p.name_th}</option>)}
                      </optgroup>
                    ))}
                  </select>
                  {errors.program_id && <small className="msg">{errors.program_id}</small>}
                </label>
                <label className={`af-field w4${errors.round_id ? " bad" : ""}`}>
                  <span className="af-label">รอบรับสมัคร<b className="req" aria-hidden="true">*</b></span>
                  <select value={pick.round} required onChange={(e) => onPick({ ...pick, round: e.target.value })}>
                    <option value="">เลือกรอบ</option>
                    {rounds.map((r) => <option key={r.id} value={r.id}>{r.name} (ถึง {thDate(r.close_at)})</option>)}
                  </select>
                  {errors.round_id && <small className="msg">{errors.round_id}</small>}
                </label>
              </>
            ) : sec.fields.filter((f) => isShown(f, values)).map((f) => (
              <Field key={f.key} f={f} value={values[f.key]} error={errors[f.key]} onChange={(v) => onChange(f.key, v)} />
            ))}
            {sec.id === "person" && account}
          </div>
        </section>
      ))}
    </div>
  );
}
