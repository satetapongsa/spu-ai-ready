const TH_MONTHS = ["มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
                   "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"];

/* A date as three drop-downs: day / Thai month / Buddhist-era year. The value stays YYYY-MM-DD. */
function dateSelects(f, value, onChange) {
  const [y0, m0, d0] = /^\d{4}-\d{2}-\d{2}$/.test(value || "") ? value.split("-").map(Number) : [0, 0, 0];
  const day = el("select", { name: `${f.key}_d`, "aria-label": "วัน" }, el("option", { value: "", text: "วัน" }));
  const mon = el("select", { name: `${f.key}_m`, "aria-label": "เดือน" }, el("option", { value: "", text: "เดือน" }));
  const yr = el("select", { name: `${f.key}_y`, "aria-label": "ปี พ.ศ." }, el("option", { value: "", text: "ปี พ.ศ." }));
  TH_MONTHS.forEach((name, i) => mon.append(el("option", { value: i + 1, text: name, selected: i + 1 === m0 })));
  const now = new Date().getFullYear();
  for (let y = now - 12; y >= now - 80; y--) yr.append(el("option", { value: y, text: y + 543, selected: y === y0 }));
  function fillDays() {
    const keep = Number(day.value) || d0;
    const last = new Date(Number(yr.value) || 2000, Number(mon.value) || 1, 0).getDate();
    day.replaceChildren(el("option", { value: "", text: "วัน" }));
    for (let d = 1; d <= last; d++) day.append(el("option", { value: d, text: d, selected: d === keep }));
  }
  function update() {
    const [d, m, y] = [day.value, mon.value, yr.value].map(Number);
    onChange(d && m && y ? `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}` : "");
  }
  fillDays();
  mon.addEventListener("change", () => { fillDays(); update(); });
  yr.addEventListener("change", () => { fillDays(); update(); });
  day.addEventListener("change", update);
  return el("div", { class: "date3" }, day, mon, yr);
}

/* ---- the application form inside a chat: the same sections and checks as the website's form ----
   data: { sections, defaults, faculties, rounds, prefill, selected_program_id, applicant, consent, manage_url }
   Sending needs the person's own click on the last button; that tool is hidden from the AI model. */
function mountApplyForm(root, data, opts = {}) {
  const values = Object.assign({}, data.defaults || {}, data.prefill || {});
  const state = { program: data.selected_program_id || "", round: (data.rounds || []).length === 1 ? data.rounds[0].id : "" };
  const fields = [];
  root.replaceChildren();

  const head = el("div", { class: "bar-top" },
    el("div", { class: "bar-row" },
      el("div", {}, el("h1", { text: "ใบสมัครเรียน ปริญญาตรี" }),
        el("p", { class: "muted", text: "กรอกให้ครบแล้วกดยืนยันส่งท้ายฟอร์ม ข้อมูลเข้าระบบรับสมัครทันที เหมือนสมัครบนเว็บ" })),
      el("button", { type: "button", class: "ghost small", text: "ขยายเต็มจอ", onclick: null })),
    el("div", { class: "steps", "aria-hidden": "true" },
      el("span", { class: "now", text: "1. กรอกประวัติ" }), el("span", { text: "2. แนบเอกสาร" }), el("span", { text: "3. ติดตามสถานะ" })));
  head.querySelector("button").addEventListener("click", fullscreen);
  root.append(head);
  if (opts.onBack) {
    const back = el("button", { type: "button", class: "ghost small", text: "กลับไปดูผลแบบทดสอบ" });
    back.addEventListener("click", opts.onBack);
    root.append(el("div", { class: "actions" }, back));
  }
  if (data.applicant) {
    root.append(el("p", { class: "who" }, "สมัครในชื่อบัญชี ", el("b", { text: data.applicant.full_name }),
                   ` (${data.applicant.email})`));
  }
  if (!(data.rounds || []).length) {
    root.append(el("p", { class: "bad-box", text: "ตอนนี้ยังไม่มีรอบที่เปิดรับสมัคร" }));
    return;
  }

  function shown(f) {
    const c = f.show_if;
    return !c || Object.entries(c).every(([k, v]) => values[k] === v);
  }
  function fieldBox(f, control) {
    const box = el("label", { class: `f${f.w === 2 ? " w2" : f.w === 4 ? " w4" : ""}` },
      el("span", {}, f.label, f.req ? el("b", { class: "req", text: "*" }) : null), control,
      f.hint ? el("small", { class: "hint", text: f.hint }) : null, el("small", { class: "msg" }));
    fields.push({ f, box });
    return box;
  }
  function control(f) {
    const v = values[f.key];
    if (f.type === "note") return el("p", { class: "note", text: f.text });
    if (f.type === "select") {
      const s = el("select", { name: f.key }, el("option", { value: "", text: `เลือก${f.label}` }));
      f.opts.forEach((o) => s.append(el("option", { value: o, text: o, selected: o === v })));
      s.addEventListener("change", () => { values[f.key] = s.value; sync(); });
      return s;
    }
    if (f.type === "radio") {
      const wrap = el("div", { class: "pills", role: "radiogroup", "aria-label": f.label });
      f.opts.forEach((o) => {
        const input = el("input", { type: "radio", name: f.key, value: o, checked: o === v });
        input.addEventListener("change", () => { values[f.key] = o; sync(); });
        wrap.append(el("label", { class: "choice" }, input, el("span", { class: "dot" }), el("span", { text: o })));
      });
      return wrap;
    }
    if (f.type === "check") {
      const input = el("input", { type: "checkbox", name: f.key, checked: !!v });
      input.addEventListener("change", () => { values[f.key] = input.checked; });
      return el("span", { class: "tick" }, input, el("span", { text: "รับทราบ" }));
    }
    if (f.type === "date") return dateSelects(f, v, (iso) => { values[f.key] = iso; });
    const attrs = { name: f.key, value: v || "", placeholder: f.ph || "", maxlength: f.max || 120,
                    type: f.type === "number" ? "text" : f.type, inputmode: f.type === "number" ? "decimal" : f.type === "tel" ? "tel" : null,
                    autocomplete: { phone: "tel", first_name_en: "given-name", last_name_en: "family-name" }[f.key] || null };
    const input = el("input", attrs);
    input.addEventListener("input", () => { values[f.key] = input.value; });
    return input;
  }

  const form = el("div", { class: "apply" });
  (data.sections || []).forEach((sec) => {
    const grid = el("div", { class: "grid" });
    if (sec.id === "program") {
      const prog = el("select", { name: "program_id" }, el("option", { value: "", text: "เลือกสาขา / หลักสูตร" }));
      (data.faculties || []).forEach((fac) => {
        const g = el("optgroup", { label: fac.name_th });
        fac.programs.forEach((p) => g.append(el("option", { value: p.id, text: p.name_th, selected: p.id === state.program })));
        prog.append(g);
      });
      prog.addEventListener("change", () => { state.program = Number(prog.value) || ""; });
      const rnd = el("select", { name: "round_id" }, el("option", { value: "", text: "เลือกรอบรับสมัคร" }));
      data.rounds.forEach((r) => rnd.append(el("option", { value: r.id, text: r.name, selected: r.id === state.round })));
      rnd.addEventListener("change", () => { state.round = Number(rnd.value) || ""; });
      grid.append(fieldBox({ key: "program_id", label: "คณะ / สาขา", req: true, w: 4, type: "x" }, prog),
                  fieldBox({ key: "round_id", label: "รอบรับสมัคร", req: true, w: 4, type: "x" }, rnd));
    } else {
      sec.fields.forEach((f) => grid.append(f.type === "note"
        ? el("div", { class: `f${f.w === 2 ? " w2" : ""}` }, el("span", { text: f.label }), control(f))
        : fieldBox(f, control(f))));
    }
    form.append(el("section", { class: "sec" }, el("h3", { text: sec.title }), grid));
  });
  root.append(form);

  function sync() {
    fields.forEach(({ f, box }) => { box.hidden = f.show_if ? !shown(f) : false; });
  }
  sync();

  // last step: consent (first time only), a confirmation tick, then the send button
  const consent = el("input", { type: "checkbox" });
  const agree = el("input", { type: "checkbox" });
  const send = el("button", { type: "button", text: "ยืนยันส่งใบสมัคร" });
  const save = el("button", { type: "button", class: "ghost", text: "บันทึกไว้ก่อน" });
  const errBox = el("div", { role: "alert" });
  root.append(el("div", { class: "final" },
    data.consent ? null : el("label", { class: "tick" }, consent,
      el("span", { text: "ยินยอมให้มหาวิทยาลัยใช้ข้อมูลในใบสมัครเพื่อพิจารณารับเข้าศึกษาเท่านั้น (PDPA ถอนได้ทุกเมื่อ)" })),
    el("label", { class: "tick" }, agree, el("span", { text: "ข้อมูลถูกต้องและเป็นความจริง ยืนยันส่งใบสมัครเข้าระบบรับสมัคร" })),
    el("div", { class: "actions" }, send, save), errBox));

  function check() {
    let first = null;
    fields.forEach(({ f, box }) => {
      const msg = box.querySelector(".msg");
      let problem = "";
      if (!box.hidden) {
        const v = f.key === "program_id" ? state.program : f.key === "round_id" ? state.round : values[f.key];
        const empty = v == null || v === "" || v === false;
        if (f.req && empty) problem = "กรุณากรอก";
        else if (!empty && f.pattern && !new RegExp(f.pattern).test(String(v).replace(f.type === "tel" ? /[\s-]/g : /$^/, ""))) problem = "รูปแบบไม่ถูกต้อง";
        else if (!empty && f.type === "number" && !(Number(v) >= 0 && Number(v) <= 4)) problem = "0.00-4.00";
      }
      msg.textContent = problem;
      box.classList.toggle("bad", !!problem);
      if (problem && !first) first = box;
    });
    if (first) first.scrollIntoView({ behavior: "smooth", block: "center" });
    return !first;
  }
  function payload() {
    const out = {};
    fields.forEach(({ f, box }) => {
      if (f.key === "program_id" || f.key === "round_id" || box.hidden) return;
      const v = values[f.key];
      if (v !== undefined && v !== "" && v !== false) out[f.key] = v;
    });
    return out;
  }
  function fail(e) {
    errBox.replaceChildren(el("p", { class: "bad-box", text: `ยังส่งไม่ได้: ${e.message}` }));
  }
  function done(r, sent) {
    if (sent && r.status === "draft") sent = false; // the required files are not attached yet: kept as a draft
    const need = (r.missing_documents || []).join(", ");
    const box = el("div", { class: "done", role: "status" },
      el("b", { text: sent ? "ส่งใบสมัครเข้าระบบแล้ว" : "บันทึกฉบับร่างแล้ว ยังไม่ได้ส่ง" }),
      el("p", { text: `${r.program} · ${r.round} · สถานะ: ${r.status_th}` }),
      el("p", { class: "muted", text: sent ? "ติดตามสถานะได้ที่หน้าใบสมัครของฉัน สถานะอัปเดตทันทีเมื่อเจ้าหน้าที่ตอบรับ"
                                      : need ? `ขั้นต่อไป แนบ ${need} เป็นไฟล์ PDF แล้วกดส่งใบสมัครที่หน้าใบสมัครของฉัน`
                                             : "กลับมากดยืนยันส่งในฟอร์มนี้ หรือที่หน้าใบสมัครของฉันบนเว็บ" }));
    const go = el("button", { type: "button", text: sent ? "ติดตามสถานะ" : need ? "แนบเอกสาร (PDF)" : "เปิดหน้าใบสมัครของฉัน" });
    go.addEventListener("click", () => openLink(r.upload_url || data.manage_url));
    box.append(el("div", { class: "actions" }, go));
    root.replaceChildren(box);
    // tell the chat, so the assistant offers the next step (other scholarships, a new quiz); no personal data here
    if (typeof sendToChat === "function") {
      sendToChat(`${sent ? "ส่งใบสมัคร" : "บันทึกใบสมัครฉบับร่าง"}สาขา${r.program} (${r.round}) แล้ว ขั้นต่อไปทำอะไรดี`).catch(() => {});
    }
    window.scrollTo(0, 0);
  }
  send.addEventListener("click", async () => {
    errBox.replaceChildren();
    if (!check()) return fail(new Error("กรอกช่องที่มีเครื่องหมาย * ให้ครบและถูกต้อง"));
    if (!data.consent && !consent.checked) return fail(new Error("กรุณาติ๊กยินยอม PDPA"));
    if (!agree.checked) return fail(new Error("กรุณาติ๊กยืนยันว่าข้อมูลถูกต้อง"));
    send.disabled = save.disabled = true; send.textContent = "กำลังส่ง...";
    try {
      const r = await callTool("submit_application_form", { program_id: state.program, round_id: state.round,
                                                            form: payload(), consent: data.consent || consent.checked, confirm: true });
      if (!r || r.error) throw new Error((r && r.error) || "ไม่มีผลตอบกลับ");
      done(r, true);
    } catch (e) { fail(e); } finally { send.disabled = save.disabled = false; send.textContent = "ยืนยันส่งใบสมัคร"; }
  });
  save.addEventListener("click", async () => {
    errBox.replaceChildren();
    if (!state.program || !state.round) return fail(new Error("เลือกสาขาและรอบรับสมัครก่อน"));
    save.disabled = true;
    try {
      const r = await callTool("start_application", { program_id: state.program, round_id: state.round, form: payload() });
      if (!r || r.error) throw new Error((r && r.error) || "ไม่มีผลตอบกลับ");
      done(r, false);
    } catch (e) { fail(e); } finally { save.disabled = false; }
  });
}
