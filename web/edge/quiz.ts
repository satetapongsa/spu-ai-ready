/**
 * The find-my-faculty quiz scored at the edge, used only while the backend is down. Same rules as app/spu/match.py;
 * the data (weights, answer keys, program profiles) is generated from it by scripts/quiz-data.py. Stores nothing.
 */
import data from "./quiz-data.json";

type Weights = Record<string, number>;
type Picks = Record<string, string>;
interface Program {
  id: number; slug: string; name_th: string; faculty: string; is_open: boolean; profile: Weights; needs: Weights;
}

const LIKE_WEIGHT = 0.6;
const RIGHT = 85, WRONG = 35, SKIPPED = 50;
const LETTERS = "ABCDEF";
const MAX_CODE = 200;

const QUESTIONS = data.questions.questions;
const INTERESTS = data.interests as [string, string][];
const VIBE = data.vibe as Record<string, Record<string, Weights>>;
const KEYS = data.keys as unknown as Record<string, [string, string]>;
const SKILLS = data.skills as unknown as Record<string, [string, string]>;
const DOMAIN = data.interest_domain as unknown as Record<string, Weights>;
const TYPES = data.types as unknown as Record<string, [string, string]>;
const PROGRAMS = data.programs as unknown as Program[];

export class AnswerError extends Error {}

export const questions = () => data.questions;

/** Python's round(): halves go to the even neighbour. */
const round = (x: number) => {
  const r = Math.round(x);
  return r - x === 0.5 && r % 2 !== 0 ? r - 1 : r;
};

const has = (o: object, k: string) => Object.prototype.hasOwnProperty.call(o, k);
const isObject = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);

export function parseCode(code: string): Picks {
  const text = code.slice(0, MAX_CODE).toUpperCase().split("ข้อ").join(" ");
  const chosen = new Map<number, string>();
  for (const m of text.matchAll(/(\d{1,2})\s*[-.:)=]?\s*([A-Z?-])(?![A-Z])/g)) chosen.set(Number(m[1]), m[2]);
  if (!chosen.size) [...text.replace(/[^A-F?-]/g, "")].forEach((letter, i) => chosen.set(i + 1, letter));
  const picks: Picks = {};
  for (const [n, letter] of chosen) {
    if (n < 1 || n > QUESTIONS.length) throw new AnswerError(`ไม่มีข้อ ${n} (มี ${QUESTIONS.length} ข้อ)`);
    if (letter === "?" || letter === "-") continue;
    const option = QUESTIONS[n - 1].options[LETTERS.indexOf(letter)];
    if (!option) throw new AnswerError(`ข้อ ${n} ไม่มีตัวเลือก ${letter}`);
    picks[QUESTIONS[n - 1].id] = option.id;
  }
  return picks;
}

function validPicks(raw: Record<string, unknown>): Picks {
  const out: Picks = {};
  for (const [key, value] of Object.entries(raw)) {
    const qid = key.trim(), oid = String(value || "").trim();
    const question = QUESTIONS.find((q) => q.id === qid);
    if (!question) throw new AnswerError(`ไม่มีข้อ "${qid.slice(0, 20)}"`);
    if (!oid) continue;
    if (!question.options.some((o) => o.id === oid)) throw new AnswerError(`${qid}: ไม่มีตัวเลือก "${oid.slice(0, 20)}"`);
    out[qid] = oid;
  }
  return out;
}

export function answerCode(picks: Picks): string {
  return QUESTIONS.map((q, n) => {
    const i = q.options.findIndex((o) => o.id === picks[q.id]);
    return `${n + 1}${i < 0 ? "-" : LETTERS[i]}`;
  }).join(" ");
}

function cos(a: Weights, b: Weights): number {
  let dot = 0, na = 0, nb = 0;
  for (const [i] of INTERESTS) dot += a[i] * b[i];
  for (const x of Object.values(a)) na += x * x;
  for (const x of Object.values(b)) nb += x * x;
  return na && nb ? dot / (Math.sqrt(na) * Math.sqrt(nb)) : 0;
}

function readiness(scores: Weights, needs: Weights): number {
  let total = 0, covered = 0;
  for (const [k, n] of Object.entries(needs)) {
    total += n;
    if (n > 0) covered += n * Math.min(1, scores[k] / n);
  }
  return total ? round((100 * covered) / total) : 0;
}

const gaps = (scores: Weights, needs: Weights) => Object.entries(needs)
  .filter(([k, n]) => n - scores[k] > 10)
  .map(([k, n]) => ({ skill: k, label: SKILLS[k][0], score: scores[k], need: n, gap: n - scores[k], tip: SKILLS[k][1] }))
  .sort((a, b) => b.gap - a.gap);

/** raw = {picks: {question: option}} or {code: "1B 2A ..."}, as POST /api/v1/match receives it. */
export function evaluate(raw: unknown, target?: unknown, limit = 3) {
  if (!isObject(raw) || !(raw.picks == null || isObject(raw.picks))) throw new AnswerError("รูปแบบคำตอบไม่ถูกต้อง");
  let given = (raw.picks ?? {}) as Record<string, unknown>;
  if (raw.code != null) {
    if (typeof raw.code !== "string") throw new AnswerError("รูปแบบคำตอบไม่ถูกต้อง");
    given = { ...parseCode(raw.code), ...given };
  }
  const picks = validPicks(given);
  const vibe = Object.entries(picks).filter(([q]) => has(VIBE, q));
  if (vibe.length < 3) throw new AnswerError("ตอบส่วน \"ชอบแบบไหน\" อย่างน้อย 3 ข้อ เพื่อให้แนะนำได้");

  const vec: Weights = Object.fromEntries(INTERESTS.map(([i]) => [i, 0]));
  for (const [qid, oid] of vibe) for (const [i, w] of Object.entries(VIBE[qid][oid])) vec[i] += w;
  for (const i of Object.keys(vec)) vec[i] = Math.max(0, vec[i]);

  const sums: Weights = Object.fromEntries(data.domains.map((d) => [d, 0]));
  for (const [i, x] of Object.entries(vec)) for (const [d, w] of Object.entries(DOMAIN[i])) sums[d] += x * w;
  const best = Math.max(...Object.values(sums));
  const domains: Weights = Object.fromEntries(data.domains.map(
    (d) => [d, best <= 0 ? 50 : Math.max(10, round((100 * sums[d]) / best))]));

  const scores: Weights = {};
  for (const [qid, [skill, right]] of Object.entries(KEYS)) {
    scores[skill] = !has(picks, qid) ? SKIPPED : picks[qid] === right ? RIGHT : WRONG;
  }

  const fit = (p: Program) => {
    const like = round(100 * Math.min(1, Math.max(0, cos(vec, p.profile)) ** 0.6));
    const ready = readiness(scores, p.needs);
    const shared = INTERESTS.filter(([i]) => vec[i] > 0 && p.profile[i] > 0)
      .sort(([a], [b]) => vec[b] * p.profile[b] - vec[a] * p.profile[a]).slice(0, 2);
    return { program_id: p.id, slug: p.slug, name_th: p.name_th, faculty: p.faculty,
      match: round(LIKE_WEIGHT * like + (1 - LIKE_WEIGHT) * ready), like, ready,
      reasons: shared.map(([, label]) => label), gaps: gaps(scores, p.needs).slice(0, 2) };
  };

  const fits = PROGRAMS.filter((p) => p.is_open).map(fit).sort(
    (a, b) => b.match - a.match || b.like - a.like || (a.name_th < b.name_th ? -1 : a.name_th > b.name_th ? 1 : 0));
  const faculties = new Set<string>();
  const top = fits.filter((f) => !faculties.has(f.faculty) && !!faculties.add(f.faculty))
    .slice(0, Math.max(1, Math.min(limit, 6)));

  let wanted = null;
  if (target) {
    const program = PROGRAMS.find((p) => p.slug === target);
    if (!program) throw new AnswerError("ไม่พบหลักสูตรนี้");
    wanted = fit(program);
  }

  let kind = data.domains[0];
  for (const d of data.domains) if (domains[d] > domains[kind]) kind = d;
  const code = answerCode(picks);
  return {
    type: { id: kind, name: TYPES[kind][0], about: TYPES[kind][1] },
    likes: INTERESTS.filter(([i]) => vec[i] > 0).sort(([a], [b]) => vec[b] - vec[a]).slice(0, 3).map(([, l]) => l),
    skills: Object.entries(SKILLS).map(([id, [label, tip]]) => ({ id, label, score: scores[id], tip })),
    correct: Object.entries(KEYS).filter(([q, [, right]]) => picks[q] === right).length,
    total: Object.keys(KEYS).length,
    top, target: wanted,
    answer_code: code, result_path: "/quiz?code=" + code.split(" ").join(""),
    note: "เป็นแบบทดสอบเบื้องต้นไว้ดูแนวทาง ไม่ใช่ผลสอบคัดเลือก ระบบไม่เก็บคำตอบ",
  };
}
