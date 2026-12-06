/* Scientific charts of the PWE explorer: plain SVG and canvas, coloured only with Core tokens. */
const NS = 'http://www.w3.org/2000/svg';
export const svg = (tag, attrs = {}, ...kids) => {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  e.append(...kids); return e;
};
const label = (t, attrs) => { const e = svg('text', attrs); e.textContent = t; return e };
const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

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

function axes(root, { w, h, m, x, y, xLabel, yLabel, xTicks, yTicks, xFmt = v => v, yFmt = v => +v.toFixed(3), grid = true }) {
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

const POLCOL = { TE: 'var(--series-2)', TM: 'var(--series-1)' };
export const polColor = p => POLCOL[p];

/* ------------------------------------------------------------------ band diagram */
export function bandChart({ path, bands, gaps, pols, selected, onSelect, height = 380 }) {
  return responsive(w => {
    const m = { l: 56, r: 14, t: 14, b: 40 }, h = height;
    let ymax = 0; for (const p of pols) for (const row of bands[p]) for (const v of row) ymax = Math.max(ymax, v);
    const y = niceScale(0, ymax * 1.02, 6), xmax = path.x[path.x.length - 1], x = { lo: 0, hi: xmax };
    const root = svg('svg', { viewBox: `0 0 ${w} ${h}`, class: 'chart pwe-band', role: 'img', 'aria-label': 'Photonic band diagram' });
    const { X, Y } = axes(root, { w, h, m, x, y, xTicks: [], yLabel: 'a/λ = ωa / 2πc' });
    for (const t of path.ticks) {
      root.append(svg('line', { x1: X(t.x), x2: X(t.x), y1: m.t, y2: h - m.b, stroke: 'var(--axis)', 'stroke-dasharray': '3 3' }),
        label(t.label, { x: X(t.x), y: h - m.b + 18, 'text-anchor': 'middle', fill: 'var(--text)', 'font-size': 13, 'font-weight': 600 }));
    }
    for (const p of pols) for (const g of gaps[p]) {   // gaps seen along the path: shaded, not a "complete gap" claim
      root.append(svg('rect', { x: m.l, width: w - m.l - m.r, y: Y(g.hi), height: Math.max(1, Y(g.lo) - Y(g.hi)), fill: polColor(p), opacity: 0.12 }));
    }
    const nb = bands[pols[0]][0].length;
    for (const p of pols) for (let b = 0; b < nb; b++) {
      const d = bands[p].map((row, i) => `${i ? 'L' : 'M'}${X(path.x[i]).toFixed(1)} ${Y(row[b]).toFixed(1)}`).join('');
      root.append(svg('path', { d, fill: 'none', stroke: polColor(p), 'stroke-width': 1.8, 'stroke-linejoin': 'round' }));
    }
    const mark = svg('circle', { r: 6, fill: 'var(--surface)', stroke: 'var(--text)', 'stroke-width': 2, 'pointer-events': 'none', display: 'none' });
    const hover = svg('circle', { r: 4, fill: 'var(--text)', opacity: 0.55, 'pointer-events': 'none', display: 'none' });
    root.append(hover, mark);
    const place = (el, p, ik, b) => { el.setAttribute('cx', X(path.x[ik])); el.setAttribute('cy', Y(bands[p][ik][b])); el.removeAttribute('display'); };
    if (selected) place(mark, selected.pol, selected.ik, selected.band);
    const nearest = ev => {
      const r = root.getBoundingClientRect(), sx = w / r.width, px = (ev.clientX - r.left) * sx, py = (ev.clientY - r.top) * (h / r.height);
      let best = null;
      for (const p of pols) bands[p].forEach((row, i) => row.forEach((f, b) => {
        const d = (X(path.x[i]) - px) ** 2 + (Y(f) - py) ** 2;
        if (!best || d < best.d) best = { d, pol: p, ik: i, band: b };
      }));
      return best && best.d < 30 ** 2 ? best : null;
    };
    root.addEventListener('pointermove', ev => { const n = nearest(ev); if (n) place(hover, n.pol, n.ik, n.band); else hover.setAttribute('display', 'none'); root.style.cursor = n ? 'pointer' : 'default'; });
    root.addEventListener('pointerleave', () => hover.setAttribute('display', 'none'));
    root.addEventListener('click', ev => { const n = nearest(ev); if (n) onSelect(n); });
    // legend
    pols.forEach((p, i) => root.append(svg('line', { x1: w - m.r - 70, x2: w - m.r - 50, y1: m.t + 10 + i * 16, y2: m.t + 10 + i * 16, stroke: polColor(p), 'stroke-width': 3 }),
      label(p, { x: w - m.r - 44, y: m.t + 14 + i * 16, fill: 'var(--text)', 'font-size': 12 })));
    return root;
  });
}

/* ------------------------------------------------------------------ Brillouin zone */
export function brillouinChart({ lattice, selectedK, size = 240 }) {
  const root = svg('svg', { viewBox: `0 0 ${size} ${size}`, class: 'chart', role: 'img', 'aria-label': 'First Brillouin zone and k path' });
  const poly = lattice.bz, R = Math.max(...poly.map(p => Math.hypot(...p))), s = (size / 2 - 26) / R, c = size / 2;
  const P = ([kx, ky]) => [c + kx * s, c - ky * s];
  root.append(svg('polygon', { points: poly.map(p => P(p).join(',')).join(' '), fill: 'var(--primary-soft)', stroke: 'var(--primary)', 'stroke-width': 1.5 }));
  lattice.B.forEach((b, i) => {
    const [x, y] = P(b);
    root.append(svg('line', { x1: c, y1: c, x2: x, y2: y, stroke: 'var(--muted)', 'stroke-width': 1.2, 'marker-end': 'url(#pwe-arrow)' }),
      label(`b${i + 1}`, { x: x + (x > c ? 4 : -4), y: y - 4, 'text-anchor': x > c ? 'start' : 'end', fill: 'var(--muted)', 'font-size': 11 }));
  });
  const defs = svg('defs'); defs.innerHTML = '<marker id="pwe-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L8 4L0 8z" fill="currentColor" style="color:var(--muted)"/></marker>'; root.prepend(defs);
  const pts = lattice.path.map(l => P(lattice.points[l]));
  root.append(svg('polyline', { points: pts.map(p => p.join(',')).join(' '), fill: 'none', stroke: 'var(--series-2)', 'stroke-width': 2.5, 'stroke-linejoin': 'round' }));
  for (const [name, k] of Object.entries(lattice.points)) {
    const [x, y] = P(k);
    root.append(svg('circle', { cx: x, cy: y, r: 3.5, fill: 'var(--text)' }),
      label(name, { x: x + (x >= c ? 7 : -7), y: y + (y > c ? 14 : -7), 'text-anchor': x >= c ? 'start' : 'end', fill: 'var(--text)', 'font-size': 13, 'font-weight': 600 }));
  }
  if (selectedK) { const [x, y] = P(selectedK); root.append(svg('circle', { cx: x, cy: y, r: 6, fill: 'none', stroke: 'var(--text)', 'stroke-width': 2 })); }
  return root;
}

/* ------------------------------------------------------------------ unit cell + field */
function diverging(t, mid) {          // t in [-1, 1]: blue - surface - red
  const a = Math.min(1, Math.abs(t)), end = t < 0 ? [37, 99, 235] : [220, 38, 38];
  return mid.map((m0, i) => Math.round(m0 + (end[i] - m0) * a));
}
function sequential(t, mid) {         // t in [0, 1]
  const end = [180, 83, 9];
  return mid.map((m0, i) => Math.round(m0 + (end[i] - m0) * Math.min(1, t)));
}
function parseRgb(c) {
  const m = c.match(/\d+/g); if (m && m.length >= 3) return m.slice(0, 3).map(Number);
  const hex = c.replace('#', ''); const n = parseInt(hex.length === 3 ? [...hex].map(x => x + x).join('') : hex, 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

/** Draws 2x2 cells of the structure; shows the selected eigenmode (Re part or |ψ|²) when given. */
export function cellCanvas({ lattice, shape, eps, field, mode = 're', size = 270 }) {
  const wrap = document.createElement('div'); wrap.className = 'pwe-cellwrap';
  const cv = document.createElement('canvas'), dpr = Math.min(window.devicePixelRatio || 1, 2);
  cv.width = cv.height = size * dpr; cv.style.width = cv.style.height = `${size}px`; cv.className = 'pwe-canvas';
  cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', field ? 'Eigenmode field over 2x2 unit cells' : 'Structure over 2x2 unit cells');
  const ctx = cv.getContext('2d'), A = lattice.A, S = size * dpr;
  const [a1, a2] = A, det = a1[0] * a2[1] - a1[1] * a2[0];
  const surface = parseRgb(css('--surface-2') || '#eef1f5');
  // view box: the 2x2 block of cells, centred on the origin cell
  const corners = [[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([i, j]) => [i * a1[0] + j * a2[0], i * a1[1] + j * a2[1]]);
  const xs = corners.map(c => c[0]), ys = corners.map(c => c[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), span = Math.max(x1 - x0, y1 - y0);
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  const toPix = ([x, y]) => [S / 2 + (x - cx) / span * S, S / 2 - (y - cy) / span * S];
  const img = ctx.createImageData(S, S), grid = (field ?? { re: eps }), n = grid.re.length;
  const data = field ? (mode === 're' ? field.re : field.intensity) : eps;
  let emin = Infinity, emax = -Infinity; for (const row of eps) for (const v of row) { emin = Math.min(emin, v); emax = Math.max(emax, v) }
  for (let py = 0; py < S; py++) for (let px = 0; px < S; px++) {
    const x = cx + (px / S - 0.5) * span, y = cy - (py / S - 0.5) * span;
    let f1 = (x * a2[1] - y * a2[0]) / det, f2 = (-x * a1[1] + y * a1[0]) / det;
    f1 -= Math.floor(f1); f2 -= Math.floor(f2);
    const gi = f1 * n, gj = f2 * n, i0 = Math.floor(gi) % n, j0 = Math.floor(gj) % n, i1 = (i0 + 1) % n, j1 = (j0 + 1) % n, ti = gi - Math.floor(gi), tj = gj - Math.floor(gj);
    const v = (data[i0][j0] * (1 - ti) + data[i1][j0] * ti) * (1 - tj) + (data[i0][j1] * (1 - ti) + data[i1][j1] * ti) * tj;
    const rgb = field ? (mode === 're' ? diverging(v, surface) : sequential(v, surface))
      : sequential(emax > emin ? (v - emin) / (emax - emin) : 0, surface).map((c, k) => Math.round(surface[k] + (c - surface[k]) * 0.6));
    const o = (py * S + px) * 4; img.data[o] = rgb[0]; img.data[o + 1] = rgb[1]; img.data[o + 2] = rgb[2]; img.data[o + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  const text = css('--text'), muted = css('--muted');
  ctx.lineWidth = 1.5 * dpr;
  // inclusion outlines at every lattice site
  ctx.strokeStyle = text; ctx.globalAlpha = 0.85;
  for (let i = -2; i <= 2; i++) for (let j = -2; j <= 2; j++) {
    const o = [i * a1[0] + j * a2[0], i * a1[1] + j * a2[1]], [px, py] = toPix(o);
    ctx.beginPath();
    if (shape.type === 'circle') ctx.arc(px, py, shape.radius / span * S, 0, 2 * Math.PI);
    else ctx.rect(px - shape.width / span * S / 2, py - shape.height / span * S / 2, shape.width / span * S, shape.height / span * S);
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
  // central unit cell (parallelogram centred on the origin) and lattice vectors
  ctx.strokeStyle = muted; ctx.setLineDash([5 * dpr, 4 * dpr]);
  const o0 = [-(a1[0] + a2[0]) / 2, -(a1[1] + a2[1]) / 2], q = [[0, 0], [1, 0], [1, 1], [0, 1]].map(([u, v]) => toPix([o0[0] + u * a1[0] + v * a2[0], o0[1] + u * a1[1] + v * a2[1]]));
  ctx.beginPath(); q.forEach(([x, y], i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)); ctx.closePath(); ctx.stroke(); ctx.setLineDash([]);
  ctx.fillStyle = text; ctx.font = `${600} ${13 * dpr}px system-ui, sans-serif`; ctx.strokeStyle = text; ctx.lineWidth = 2 * dpr;
  const orig = toPix([0, 0]);
  [[a1, 'a₁'], [a2, 'a₂']].forEach(([a, name]) => {
    const [ex, ey] = toPix(a); ctx.beginPath(); ctx.moveTo(orig[0], orig[1]); ctx.lineTo(ex, ey); ctx.stroke(); ctx.fillText(name, ex + 4 * dpr, ey - 4 * dpr);
  });
  wrap.append(cv); return wrap;
}

/* ------------------------------------------------------------------ convergence */
export function convergenceChart({ rows, height = 300 }) {
  return responsive(w => {
    const m = { l: 62, r: 14, t: 14, b: 40 }, h = height, nb = rows[0].freq.length;
    const xs = rows.map(r => r.n_plane_waves), x = { lo: Math.log10(Math.min(...xs)) - 0.05, hi: Math.log10(Math.max(...xs)) + 0.05 };
    const vals = rows.slice(0, -1).flatMap(r => r.rel_error).filter(v => v > 0);
    const floor = -9, top = vals.length ? Math.ceil(Math.log10(Math.max(...vals))) : 0, lo = Math.max(floor, Math.floor(Math.log10(Math.min(...vals, 1))) - 1);
    const y = { lo, hi: Math.max(top, lo + 1) }; y.ticks = []; for (let e = y.lo; e <= y.hi; e++) y.ticks.push(e);
    const root = svg('svg', { viewBox: `0 0 ${w} ${h}`, class: 'chart', role: 'img', 'aria-label': 'Convergence of the eigenfrequencies' });
    const xt = [...new Set(rows.map(r => r.n_plane_waves))];
    const { X, Y } = axes(root, { w, h, m, x, y, xLabel: 'plane waves N (log scale)', yLabel: 'relative error vs largest N', xTicks: [], yFmt: e => `1e${e}` });
    for (const n of xt) root.append(label(n, { x: X(Math.log10(n)), y: h - m.b + 16, 'text-anchor': 'middle', fill: 'var(--muted)', 'font-size': 10 }));
    for (let b = 0; b < nb; b++) {
      const pts = rows.slice(0, -1).map(r => [X(Math.log10(r.n_plane_waves)), Y(Math.log10(Math.max(r.rel_error[b], 1e-12)))]);
      const col = `var(--series-${(b % 8) + 1})`;
      root.append(svg('polyline', { points: pts.map(p => p.join(',')).join(' '), fill: 'none', stroke: col, 'stroke-width': 1.8 }));
      pts.forEach(p => root.append(svg('circle', { cx: p[0], cy: p[1], r: 2.5, fill: col })));
      root.append(label(`band ${b + 1}`, { x: w - m.r - 4, y: m.t + 12 + b * 13, 'text-anchor': 'end', fill: col, 'font-size': 11 }));
    }
    return root;
  });
}

/* ------------------------------------------------------------------ gap map versus radius */
export function gapMapChart({ rows, pols, height = 340 }) {
  return responsive(w => {
    const m = { l: 56, r: 14, t: 14, b: 40 }, h = height;
    const rs = rows.map(r => r.radius), x = niceScale(Math.min(...rs), Math.max(...rs), 6);
    let ymax = 0; for (const r of rows) for (const p of pols) for (const g of r[p]) ymax = Math.max(ymax, g.hi);
    const y = niceScale(0, Math.max(ymax * 1.08, 0.2), 6);
    const root = svg('svg', { viewBox: `0 0 ${w} ${h}`, class: 'chart', role: 'img', 'aria-label': 'Gap map versus radius' });
    const { X, Y } = axes(root, { w, h, m, x, y, xLabel: 'radius r / a', yLabel: 'a/λ', xTicks: x.ticks });
    for (const p of pols) for (let i = 0; i < rows.length - 1; i++) for (const g of rows[i][p]) {
      const g2 = rows[i + 1][p].find(q => q.band === g.band); if (!g2) continue;
      root.append(svg('polygon', { points: `${X(rows[i].radius)},${Y(g.hi)} ${X(rows[i + 1].radius)},${Y(g2.hi)} ${X(rows[i + 1].radius)},${Y(g2.lo)} ${X(rows[i].radius)},${Y(g.lo)}`, fill: polColor(p), opacity: 0.55, stroke: polColor(p), 'stroke-width': 0.5 }));
    }
    pols.forEach((p, i) => root.append(svg('rect', { x: w - m.r - 62, y: m.t + 4 + i * 16, width: 14, height: 10, fill: polColor(p), opacity: 0.6 }), label(p, { x: w - m.r - 42, y: m.t + 13 + i * 16, fill: 'var(--text)', 'font-size': 12 })));
    return root;
  });
}

/* ------------------------------------------------------------------ band extents over the Brillouin zone */
export function zoneChart({ data, height = 320 }) {
  return responsive(w => {
    const m = { l: 56, r: 14, t: 14, b: 40 }, h = height, nb = data.pol.TM.band_min.length;
    let ymax = 0; for (const p of ['TE', 'TM']) ymax = Math.max(ymax, ...data.pol[p].band_max);
    const y = niceScale(0, ymax * 1.04, 6), x = { lo: 0, hi: nb };
    const root = svg('svg', { viewBox: `0 0 ${w} ${h}`, class: 'chart', role: 'img', 'aria-label': 'Frequency range of each band over the Brillouin zone' });
    const { X, Y } = axes(root, { w, h, m, x, y, xTicks: [], yLabel: 'a/λ' });
    for (let b = 0; b < nb; b++) root.append(label(`band ${b + 1}`, { x: X(b + 0.5), y: h - m.b + 18, 'text-anchor': 'middle', fill: 'var(--muted)', 'font-size': 11 }));
    ['TE', 'TM'].forEach((p, j) => {
      for (let b = 0; b < nb; b++) {
        const bw = (X(1) - X(0)) * 0.36, x0 = X(b + 0.5) + (j ? 2 : -2 - bw);
        root.append(svg('rect', { x: x0, width: bw, y: Y(data.pol[p].band_max[b]), height: Math.max(2, Y(data.pol[p].band_min[b]) - Y(data.pol[p].band_max[b])), fill: polColor(p), opacity: 0.75, rx: 2 }));
      }
      for (const g of data.pol[p].zone_gaps) root.append(svg('rect', { x: m.l, width: w - m.l - m.r, y: Y(g.hi), height: Math.max(1, Y(g.lo) - Y(g.hi)), fill: polColor(p), opacity: 0.1 }));
    });
    for (const g of data.common_gaps) root.append(svg('rect', { x: m.l, width: w - m.l - m.r, y: Y(g.hi), height: Math.max(2, Y(g.lo) - Y(g.hi)), fill: 'none', stroke: 'var(--success)', 'stroke-width': 2 }));
    ['TE', 'TM'].forEach((p, i) => root.append(svg('rect', { x: w - m.r - 62, y: m.t + 4 + i * 16, width: 14, height: 10, fill: polColor(p), opacity: 0.8 }), label(p, { x: w - m.r - 42, y: m.t + 13 + i * 16, fill: 'var(--text)', 'font-size': 12 })));
    return root;
  });
}
