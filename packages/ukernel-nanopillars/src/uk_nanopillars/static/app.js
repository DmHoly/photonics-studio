import { mathText } from '/modules/photonics/components/math.js';
import { svg, label, niceScale, responsive, axes } from '/modules/photonics/components/plot.js';
import { LEVELS, CONTENT } from './content.js';

const CSS = `
.np { display: grid; grid-template-columns: 290px minmax(0, 1fr) 330px; gap: var(--space-4); align-items: start; }
.np > aside, .np > section { display: grid; gap: var(--space-4); min-width: 0; }
.np .card { padding: var(--space-4); } .np .card > h2 { font-size: 14px; margin-bottom: var(--space-3); }
.np .controls { display: grid; gap: var(--space-3); min-width: 0; } .np .field { min-width: 0; }
.np .field select, .np .field input[type=number] { width: 100%; min-width: 0; box-sizing: border-box; }
.np .pair { display: grid; grid-template-columns: minmax(0, 1fr) 76px; gap: var(--space-2); align-items: center; }
.np .pair input[type=range] { width: 100%; accent-color: var(--primary); }
.np .two { display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-2); }
.np .seg { display: inline-flex; padding: 3px; background: var(--surface-2); border-radius: calc(var(--radius) + 3px); gap: 2px; }
.np .seg button { min-height: 28px; border: 0; background: transparent; color: var(--muted); font: 600 13px var(--font); padding: 0 12px; border-radius: var(--radius); cursor: pointer; }
.np .seg button[aria-pressed=true] { background: var(--surface); color: var(--text); box-shadow: var(--shadow-1); }
.np svg.chart { width: 100%; height: auto; display: block; font-family: var(--font); }
.np canvas { width: 100%; max-width: 420px; height: auto; border: 1px solid var(--border); border-radius: var(--radius); }
.np .headrow { display: flex; flex-wrap: wrap; gap: var(--space-3); align-items: center; } .np .headrow h2 { font-size: 14px; margin: 0; }
.np .headrow .badge:empty { display: none; }
.np .kv { display: grid; grid-template-columns: auto 1fr; gap: 4px var(--space-3); font-size: 13px; margin: 0; }
.np .kv dt { color: var(--muted); } .np .kv dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; }
.np .hint { font-size: 12px; color: var(--muted); margin: 0; }
.np .row-o { display: flex; justify-content: space-between; gap: var(--space-2); font-size: 13px; padding: 3px 0; border-top: 1px solid var(--border); font-variant-numeric: tabular-nums; }
.np .learn h4 { margin: var(--space-4) 0 var(--space-2); font-size: 14px; } .np .learn p { margin: 0 0 var(--space-3); font-size: 13px; line-height: 1.55; }
.np .math-display { overflow-x: auto; } .np .busy { opacity: .55; transition: opacity .15s; }
@media (max-width: 1320px) { .np { grid-template-columns: 280px minmax(0, 1fr); } .np > .right { grid-column: 1 / -1; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); } }
@media (max-width: 800px) { .np { grid-template-columns: minmax(0, 1fr); } }`;
const f3 = v => v.toFixed(3);
const OC = ['var(--series-3)', 'var(--series-4)', 'var(--series-5)', 'var(--series-6)', 'var(--series-7)', 'var(--series-8)'];

export async function mount(root, ui) {
  const style = document.createElement('style'); style.textContent = CSS; document.head.append(style);
  const el = ui.element;
  const [presets, mats] = await Promise.all([ui.api('presets'), ui.api('materials')]);
  const matOpts = mats.map(m => [m.id, `${m.name} (n≈${m.n.toFixed(2)})`]);
  const S = { spec: structuredClone(presets[0].spec), data: null, field: null, orders: false, level: 'intuition', token: 0, depth: 0.5 };

  const controls = el('div', undefined, 'controls');
  const select = (t, obj, key, opts, cb) => { const s = document.createElement('select'); for (const [v, x] of opts) s.append(Object.assign(el('option', x), { value: v })); s.value = obj[key]; s.addEventListener('change', () => { obj[key] = s.value; (cb ?? changed)() }); return ui.field(t, s) };
  const number = (t, obj, key, min, max, step, slider = false, cb) => {
    const n = document.createElement('input'); n.type = 'number'; n.min = min; n.max = max; n.step = step; n.value = obj[key];
    const set = v => { v = Math.min(max, Math.max(min, Number(v))); if (!Number.isNaN(v)) { obj[key] = v; (cb ?? changed)() } };
    if (!slider) { n.addEventListener('input', () => { if (n.value !== '') set(n.value) }); return ui.field(t, n) }
    const r = document.createElement('input'); r.type = 'range'; r.min = min; r.max = max; r.step = step; r.value = obj[key];
    const box = el('div', undefined, 'pair'); box.append(r, n);
    r.addEventListener('input', () => { n.value = r.value; set(r.value) }); n.addEventListener('input', () => { if (n.value !== '') { r.value = n.value; set(n.value) } });
    return ui.field(t, box);
  };
  const seg = (obj, key, items, cb) => { const g = el('div', undefined, 'seg'); for (const [v, t] of items) { const b = el('button', t); b.type = 'button'; b.dataset.v = v; b.setAttribute('aria-pressed', String(obj[key] === v)); b.addEventListener('click', () => { obj[key] = v; for (const x of g.children) x.setAttribute('aria-pressed', String(x.dataset.v === v)); cb(v) }); g.append(b) } return g };

  const presetSel = document.createElement('select');
  for (const p of presets) presetSel.append(Object.assign(el('option', p.title), { value: p.id }));
  presetSel.addEventListener('change', () => { S.spec = structuredClone(presets.find(p => p.id === presetSel.value).spec); buildControls(); changed() });
  function buildControls() {
    const sp = S.spec, two = el('div', undefined, 'two');
    two.append(number('From (nm)', sp.sweep, 'min', 100, 5000, 5), number('To (nm)', sp.sweep, 'max', 100, 5000, 5));
    controls.replaceChildren(ui.field('Preset', presetSel),
      select('Lattice', sp, 'lattice', [['square', 'Square'], ['triangular', 'Triangular']]),
      select('Motif', sp, 'motif', [['pillars', 'Pillars on a substrate'], ['holes', 'Holes through a layer (membrane)']]),
      number('Period (nm)', sp, 'period', 100, 2000, 5, true), number('Pillar / hole radius (nm)', sp, 'radius', 10, 900, 1, true), number('Height / thickness (nm)', sp, 'height', 20, 3000, 5, true),
      select('Material (pillars or matrix)', sp, 'pillar_material', matOpts), select('Surrounding medium (air in holes)', sp, 'medium', matOpts), select('Substrate', sp, 'substrate', matOpts),
      ui.field('Polarisation', seg(sp, 'pol', [['unpolarized', 'Unpol.'], ['s', 's'], ['p', 'p']], changed)),
      number('Incidence θ (°)', sp, 'theta', 0, 80, 1, true), number('Azimuth φ (°)', sp, 'phi', 0, 180, 1, true), two,
      number('Field map wavelength (nm)', sp, 'wavelength', 200, 3000, 5, true, () => { changedField() }));
    nums.replaceChildren(number('Harmonics cut-off (N ≈ π·cutoff²)', sp, 'cutoff', 2, 7, 0.5, true), el('p', 'Higher cut-off: slower, more converged. Check that results stop moving.', 'hint'));
  }
  const left = el('aside'), c1 = ui.card('Structure'), c2 = ui.card('Numerics'), nums = el('div', undefined, 'controls'); c1.append(controls); c2.append(nums); left.append(c1, c2);

  const status = ui.badge('', '');
  const ordersToggle = el('div', undefined, 'seg');
  for (const [v, t] of [[false, 'R, T'], [true, 'T per order']]) { const b = el('button', t); b.type = 'button'; b.setAttribute('aria-pressed', String(S.orders === v)); b.addEventListener('click', () => { S.orders = v; for (const x of ordersToggle.children) x.setAttribute('aria-pressed', String(x === b)); renderCenter() }); ordersToggle.append(b) }
  const head = el('div', undefined, 'headrow'); head.append(ordersToggle, el('span', undefined, 'spacer'), status);
  const centre = el('section'), body = el('div', undefined, 'controls'); centre.append(head, body);

  function spectrum(d) {
    return responsive(w => {
      const m = { l: 52, r: 14, t: 14, b: 40 }, h = 300, y = { lo: 0, hi: 1, ticks: [0, .25, .5, .75, 1] }, x0 = d.x[0], x1 = d.x.at(-1), xs = niceScale(x0, x1, 7);
      const root = svg('svg', { viewBox: `0 0 ${w} ${h}`, class: 'chart', role: 'img', 'aria-label': 'Reflection and transmission spectrum' });
      const { X, Y } = axes(root, { w, h, m, x: { lo: x0, hi: x1 }, y, xLabel: 'wavelength (nm)', yLabel: 'efficiency', xTicks: xs.ticks.filter(t => t >= x0 && t <= x1) });
      const line = (v, c, wd = 2, dash) => root.append(svg('path', { d: v.map((a, i) => `${i ? 'L' : 'M'}${X(d.x[i]).toFixed(1)} ${Y(a).toFixed(1)}`).join(''), fill: 'none', stroke: c, 'stroke-width': wd, 'stroke-dasharray': dash ?? '' }));
      if (S.orders) d.orders.forEach((o, k) => { if (o.m[0] || o.m[1]) line(o.T, OC[k % 6], 1.4, '4 3') });
      line(d.R, 'var(--series-2)'); line(d.T, 'var(--series-1)');
      const sx = S.spec.wavelength; if (sx >= x0 && sx <= x1) root.append(svg('line', { x1: X(sx), x2: X(sx), y1: m.t, y2: h - m.b, stroke: 'var(--text)', 'stroke-dasharray': '4 3', 'stroke-width': 1.5 }));
      [['R', 'var(--series-2)'], ['T', 'var(--series-1)']].forEach(([t, c], i) => root.append(svg('line', { x1: w - m.r - 60, x2: w - m.r - 40, y1: m.t + 10 + i * 16, y2: m.t + 10 + i * 16, stroke: c, 'stroke-width': 3 }), label(t, { x: w - m.r - 34, y: m.t + 14 + i * 16, fill: 'var(--text)', 'font-size': 12 })));
      if (S.orders) d.orders.filter(o => o.m[0] || o.m[1]).forEach((o, k) => root.append(label(`(${o.m})`, { x: m.l + 8 + k * 52, y: m.t + 12, fill: OC[k % 6], 'font-size': 11 })));
      root.style.cursor = 'crosshair';
      root.addEventListener('click', ev => { const r = root.getBoundingClientRect(), px = (ev.clientX - r.left) * w / r.width, v = x0 + (px - m.l) / (w - m.l - m.r) * (x1 - x0); if (v >= x0 && v <= x1) { S.spec.wavelength = Math.round(v); buildControls(); changedField() } });
      return root;
    });
  }
  function fieldCanvas(f) {
    const n = f.intensity.length, A = f.A, det = A[0][0] * A[1][1] - A[0][1] * A[1][0], size = 420, cv = document.createElement('canvas'); cv.width = cv.height = size;
    const ctx = cv.getContext('2d'), img = ctx.createImageData(size, size);
    const corners = [[0, 0], [2, 0], [0, 2], [2, 2]].map(([i, j]) => [i * A[0][0] + j * A[1][0] - (A[0][0] + A[1][0]), i * A[0][1] + j * A[1][1] - (A[0][1] + A[1][1])]);
    const xs = corners.map(c => c[0]), ys = corners.map(c => c[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), span = Math.max(x1 - x0, y1 - y0), cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    for (let py = 0; py < size; py++) for (let px = 0; px < size; px++) {
      const x = cx + (px / size - 0.5) * span, y = cy - (py / size - 0.5) * span;
      let f1 = (x * A[1][1] - y * A[1][0]) / det, f2 = (-x * A[0][1] + y * A[0][0]) / det; f1 -= Math.floor(f1); f2 -= Math.floor(f2);
      const gi = f1 * n, gj = f2 * n, i0 = Math.floor(gi) % n, j0 = Math.floor(gj) % n, i1 = (i0 + 1) % n, j1 = (j0 + 1) % n, ti = gi - Math.floor(gi), tj = gj - Math.floor(gj);
      const v = Math.min(1, ((f.intensity[i0][j0] * (1 - ti) + f.intensity[i1][j0] * ti) * (1 - tj) + (f.intensity[i0][j1] * (1 - ti) + f.intensity[i1][j1] * ti) * tj));
      const o = (py * size + px) * 4; img.data[o] = Math.round(246 + (180 - 246) * v); img.data[o + 1] = Math.round(247 + (83 - 247) * v); img.data[o + 2] = Math.round(249 + (9 - 249) * v); img.data[o + 3] = 255;
    }
    ctx.putImageData(img, 0, 0); ctx.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue('--text').trim(); ctx.lineWidth = 1.5;
    for (let i = -2; i <= 2; i++) for (let j = -2; j <= 2; j++) { const px = (i * A[0][0] + j * A[1][0] - cx) / span * size + size / 2, py = size / 2 - (i * A[0][1] + j * A[1][1] - cy) / span * size; ctx.beginPath(); ctx.arc(px, py, f.radius / span * size, 0, 2 * Math.PI); ctx.stroke() }
    return cv;
  }
  function renderCenter() {
    body.replaceChildren();
    if (!S.data) { body.append(ui.emptyState({ title: 'Computing…', text: 'First spectrum.' })); return }
    const a = ui.card(); a.append(el('h2', 'Reflection and transmission'), spectrum(S.data), el('p', 'Click the spectrum to set the field-map wavelength (dashed line).', 'hint')); body.append(a);
    const b = ui.card(), bar = el('div', undefined, 'headrow'); bar.append(el('h2', S.field ? `|E|² in a horizontal cut of the layer (${S.field.pol_shown}-polarised), two periods` : '|E|² map'), el('span', undefined, 'spacer'));
    const depth = document.createElement('input'); depth.type = 'range'; depth.min = 0; depth.max = 1; depth.step = 0.05; depth.value = S.depth; depth.setAttribute('aria-label', 'Depth inside the pillar'); depth.style.accentColor = 'var(--primary)';
    depth.addEventListener('input', () => { S.depth = Number(depth.value); changedField(false) });
    bar.append(el('span', 'depth (top → base)', 'hint'), depth); b.append(bar, S.field ? fieldCanvas(S.field) : el('p', 'Computing field…', 'hint')); body.append(b);
  }
  const right = el('section', undefined, 'right'), interp = ui.card(), details = ui.card(), learn = ui.card(); learn.classList.add('learn'); right.append(interp, details, learn);
  function renderRight() {
    const d = S.data, f = S.field; interp.replaceChildren(el('h2', 'Result'));
    if (f) { const dl = el('dl', undefined, 'kv'); dl.append(el('dt', 'At λ'), el('dd', `${S.spec.wavelength} nm`), el('dt', 'R'), el('dd', f3(f.R)), el('dt', 'T'), el('dd', f3(f.T)), el('dt', 'R + T'), el('dd', (f.R + f.T).toFixed(6))); interp.append(dl) }
    if (d) {
      interp.append(el('h2', 'Orders (mean T over the sweep)'));
      for (const o of d.orders) { const r = el('div', undefined, 'row-o'); r.append(el('span', `(${o.m[0]}, ${o.m[1]})`), el('span', f3(o.mean))); interp.append(r) }
      interp.append(el('p', 'Only orders that carry power over the sweep are listed; symmetry-equivalent orders have equal values.', 'hint'));
    }
    details.replaceChildren(el('h2', 'Solver details')); const dl = el('dl', undefined, 'kv');
    for (const [k, v] of [['Method', 'Vectorial RCWA, 2D'], ['Harmonics', d ? String(d.n_harmonics) : '-'], ['Fourier rule', 'Laurent + inverse for E_z'], ['Fill factor', d ? `${(100 * d.fill_factor).toFixed(1)} %` : '-'], ['ε material', d ? d.eps.pillar.toFixed(2) : '-'], ['ε substrate', d ? d.eps.substrate.toFixed(2) : '-']]) dl.append(el('dt', k), el('dd', v));
    details.append(dl, ui.notice('Indicative constant indices, not validated optical data. Plane-wave transmission is not a light-extraction efficiency.', { tone: 'warning' }), el('p', 'Convergence in harmonics is slow for circular pillars: see the validation report.', 'hint'));
    renderLearn();
  }
  function renderLearn() { learn.replaceChildren(); const t = ui.tabs(LEVELS, k => { S.level = k; renderLearn() }); for (const x of t.children) x.setAttribute('aria-selected', String(x.dataset.key === S.level)); learn.append(t); for (const [k, tx] of CONTENT[S.level]) learn.append(k === 'h' ? el('h4', tx) : mathText(tx)) }

  let timer, ftimer;
  const post = (p, extra = {}) => ui.api(p, { method: 'POST', body: JSON.stringify({ ...S.spec, ...extra }), headers: { 'Content-Type': 'application/json' } });
  function changed() { clearTimeout(timer); timer = setTimeout(refresh, 300) }
  function changedField(render = true) { clearTimeout(ftimer); ftimer = setTimeout(loadField, 150); if (render) renderCenter() }
  async function refresh() {
    const tok = ++S.token; status.textContent = 'computing…'; body.classList.add('busy');
    try { const d = await post('spectrum'); if (tok !== S.token) return; S.data = d; status.textContent = ''; body.classList.remove('busy'); renderCenter(); renderRight(); loadField() }
    catch (e) { if (e.name === 'AbortError') return; status.textContent = ''; body.classList.remove('busy'); ui.notify(e.message, 'danger') }
  }
  async function loadField() { const tok = S.token; try { const f = await post('field', { depth_fraction: S.depth, grid: 64 }); if (tok !== S.token) return; S.field = f; renderCenter(); renderRight() } catch (e) { if (e.name !== 'AbortError') ui.notify(e.message, 'danger') } }

  root.append(ui.pageHeader({ title: 'Pillar and hole array explorer', description: 'Nanopillars on a substrate or perforated membranes of finite thickness: vectorial RCWA with oblique and conical incidence.' }));
  const app = el('div', undefined, 'np'); app.append(left, centre, right); root.append(app);
  buildControls(); renderCenter(); renderLearn(); await refresh();
  return () => { clearTimeout(timer); clearTimeout(ftimer); S.token++; style.remove() };
}
