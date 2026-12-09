/** Radar chart of the six study domains (0-100). Plain SVG; the numbers are also listed for screen readers. */
interface Props { scores: { label: string; short?: string; score: number }[]; size?: number; target?: number[]; title?: string }

export default function Radar({ scores, size = 340, target, title = "คะแนนความถนัด 6 ด้าน" }: Props) {
  const n = scores.length;
  const c = size / 2;
  const r = c - 64;
  const pt = (i: number, v: number) => {
    const a = (Math.PI * 2 * i) / n - Math.PI / 2;
    return [c + Math.cos(a) * r * v, c + Math.sin(a) * r * v];
  };
  const ring = (v: number) => scores.map((_, i) => pt(i, v).join(",")).join(" ");
  const shape = scores.map((s, i) => pt(i, s.score / 100).join(",")).join(" ");
  return (
    <figure className="radar">
      <svg viewBox={`-30 0 ${size + 60} ${size}`} role="img" aria-labelledby="radar-t">
        <title id="radar-t">{title}</title>
        {[0.25, 0.5, 0.75, 1].map((v) => <polygon key={v} points={ring(v)} className="radar-ring" />)}
        {scores.map((_, i) => { const [x, y] = pt(i, 1); return <line key={i} x1={c} y1={c} x2={x} y2={y} className="radar-axis" />; })}
        {target && <polygon points={target.map((v, i) => pt(i, v / 100).join(",")).join(" ")} className="radar-target" />}
        <polygon points={shape} className="radar-shape" />
        {scores.map((s, i) => { const [x, y] = pt(i, s.score / 100); return <circle key={i} cx={x} cy={y} r={4} className="radar-dot" />; })}
        {scores.map((s, i) => {
          const [x, y] = pt(i, 1.2);
          const anchor = Math.abs(x - c) < 8 ? "middle" : x > c ? "start" : "end";
          const words = [s.short ?? s.label];
          return (
            <text key={s.label} x={x} y={y} textAnchor={anchor} className="radar-label">
              {words.map((w, j) => <tspan key={j} x={x} dy={j === 0 ? `${-(words.length - 1) * 0.55}em` : "1.1em"}>{w}</tspan>)}
              <tspan x={x} dy="1.15em" className="radar-num">{s.score}</tspan>
            </text>
          );
        })}
      </svg>
      <figcaption className="sr-only">{scores.map((s, i) => `${s.label} ${s.score}${target ? ` (ต้องการ ${target[i]})` : ""}`).join(", ")}</figcaption>
    </figure>
  );
}
