/** Authored contour lines (a low-pressure system) for the brief masthead and empty states. */
function loop(cx: number, cy: number, r: number, k: number): string {
  const n = 28;
  const pts = Array.from({ length: n }, (_, i) => {
    const a = (i / n) * Math.PI * 2;
    const rr = r * (1 + 0.14 * Math.sin(3 * a + k) + 0.07 * Math.sin(5 * a - k * 1.7) + 0.04 * Math.sin(2 * a + 2));
    return [cx + rr * 1.55 * Math.cos(a), cy + rr * Math.sin(a)] as const;
  });
  const mid = (a: readonly number[], b: readonly number[]) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
  let d = `M${mid(pts[n - 1], pts[0]).map((v) => v.toFixed(1)).join(" ")}`;
  for (let i = 0; i < n; i++) {
    const m = mid(pts[i], pts[(i + 1) % n]);
    d += ` Q${pts[i][0].toFixed(1)} ${pts[i][1].toFixed(1)} ${m[0].toFixed(1)} ${m[1].toFixed(1)}`;
  }
  return d + "Z";
}

export function Isobars({ className = "iso", tone = "light" }: { className?: string; tone?: "light" | "ink" }) {
  const stroke = tone === "ink" ? "var(--iso)" : "#fff";
  return (
    <svg className={className} viewBox="0 0 560 340" fill="none" aria-hidden="true">
      {[28, 52, 80, 112, 148, 188, 232].map((r, i) => (
        <path key={r} d={loop(330, 170, r, 0.6 + i * 0.22)} style={{ stroke }} strokeWidth={i % 3 === 0 ? 1.4 : 0.9} opacity={tone === "ink" ? 0.1 + (i % 3 === 0 ? 0.08 : 0.03) : 0.07 + (i % 3 === 0 ? 0.1 : 0.04)} />
      ))}
      <circle cx="330" cy="170" r="3.5" style={{ fill: stroke }} opacity={tone === "ink" ? 0.35 : 0.8} />
    </svg>
  );
}
