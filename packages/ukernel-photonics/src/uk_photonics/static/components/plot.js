/* Plot primitives shared by the photonics solvers (public component of the `photonics` branch).
     import { svg, label, css, niceScale, responsive, axes } from '/modules/photonics/components/plot.js' */
const NS = 'http://www.w3.org/2000/svg';
export const svg = (tag, attrs = {}, ...kids) => {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  e.append(...kids); return e;
};
export const label = (t, attrs) => { const e = svg('text', attrs); e.textContent = t; return e };
export const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

export function niceScale(min, max, count = 6) {
  if (!(max > min)) max = min + 1;
  const raw = (max - min) / count, mag = 10 ** Math.floor(Math.log10(raw)), f = raw / mag;
  const step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * mag;
  const lo = Math.floor(min / step + 1e-9) * step, hi = Math.ceil(max / step - 1e-9) * step, ticks = [];
  for (let v = lo; v <= hi + step / 2; v += step) ticks.push(+v.toFixed(10));
  return { lo, hi, ticks };
}

/** Rebuilds `build(width)` whenever the container width changes. */
export function responsive(build, minWidth = 260) {
  const host = document.createElement('div'); host.className = 'pwe-resp'; let last = 0;
  new ResizeObserver(([entry]) => {
    const w = Math.round(entry.contentRect.width);
    if (w > 0 && Math.abs(w - last) > 1) { last = w; host.replaceChildren(build(Math.max(w, minWidth))) }
  }).observe(host);
  return host;
}

export function axes(root, { w, h, m, x, y, xLabel, yLabel, xTicks, yTicks, xFmt = v => v, yFmt = v => +v.toFixed(3), grid = true }) {
  const X = v => m.l + (v - x.lo) / (x.hi - x.lo) * (w - m.l - m.r);
  const Y = v => h - m.b - (v - y.lo) / (y.hi - y.lo) * (h - m.t - m.b);
  for (const t of yTicks ?? y.ticks) {
    if (grid) root.append(svg('line', { x1: m.l, x2: w - m.r, y1: Y(t), y2: Y(t), stroke: 'var(--grid)' }));
    root.append(label(yFmt(t), { x: m.l - 8, y: Y(t) + 4, 'text-anchor': 'end', fill: 'var(--muted)', 'font-size': 11 }));
  }
  for (const t of xTicks ?? x.ticks ?? []) root.append(label(xFmt(t), { x: X(t), y: h - m.b + 16, 'text-anchor': 'middle', fill: 'var(--muted)', 'font-size': 11 }));
  root.append(svg('line', { x1: m.l, x2: w - m.r, y1: h - m.b, y2: h - m.b, stroke: 'var(--axis)' }),
    svg('line', { x1: m.l, x2: m.l, y1: m.t, y2: h - m.b, stroke: 'var(--axis)' }));
  if (xLabel) root.append(label(xLabel, { x: (m.l + w - m.r) / 2, y: h - 6, 'text-anchor': 'middle', fill: 'var(--muted)', 'font-size': 12 }));
  if (yLabel) root.append(label(yLabel, { transform: `translate(14 ${(m.t + h - m.b) / 2}) rotate(-90)`, 'text-anchor': 'middle', fill: 'var(--muted)', 'font-size': 12 }));
  return { X, Y };
}

