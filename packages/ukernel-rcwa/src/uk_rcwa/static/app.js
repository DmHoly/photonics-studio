import { mathText } from '/modules/photonics/components/math.js';
import { svg, label, css, niceScale, responsive, axes } from '/modules/photonics/components/plot.js';
import { LEVELS, CONTENT } from './content.js';

const CSS = `
.rc { display: grid; grid-template-columns: 300px minmax(0, 1fr) 330px; gap: var(--space-4); align-items: start; }
.rc > aside, .rc > section { display: grid; gap: var(--space-4); min-width: 0; }
.rc .card { padding: var(--space-4); }
.rc .card > h2 { font-size: 14px; margin-bottom: var(--space-3); }
.rc .controls { display: grid; gap: var(--space-3); min-width: 0; }
.rc .field { min-width: 0; }
.rc .field select, .rc .field input[type=number] { width: 100%; min-width: 0; box-sizing: border-box; }
.rc .pair { display: grid; grid-template-columns: minmax(0, 1fr) 76px; gap: var(--space-2); align-items: center; }
.rc .pair input[type=range] { width: 100%; accent-color: var(--primary); }
.rc .seg { display: inline-flex; padding: 3px; background: var(--surface-2); border-radius: calc(var(--radius) + 3px); gap: 2px; }
.rc .seg button { min-height: 28px; border: 0; background: transparent; color: var(--muted); font: 600 13px var(--font); padding: 0 12px; border-radius: var(--radius); cursor: pointer; }
.rc .seg button[aria-pressed=true] { background: var(--surface); color: var(--text); box-shadow: var(--shadow-1); }
.rc .layer { border: 1px solid var(--border); border-radius: var(--radius); padding: var(--space-3); display: grid; gap: var(--space-2); background: var(--surface-2); }
.rc .layer h3 { margin: 0; font-size: 12px; color: var(--muted); display: flex; gap: var(--space-2); align-items: center; }
.rc .layer h3 span.spacer { flex: 1; }
.rc .two { display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-2); }
.rc svg.chart { width: 100%; height: auto; display: block; font-family: var(--font); }
.rc canvas { width: 100%; height: auto; border: 1px solid var(--border); border-radius: var(--radius); }
.rc .headrow { display: flex; flex-wrap: wrap; gap: var(--space-3); align-items: center; }
.rc .headrow .badge:empty { display: none; }
.rc .headrow h2 { font-size: 14px; margin: 0; }
.rc .kv { display: grid; grid-template-columns: auto 1fr; gap: 4px var(--space-3); font-size: 13px; margin: 0; }
.rc .kv dt { color: var(--muted); } .rc .kv dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; }
.rc .hint { font-size: 12px; color: var(--muted); margin: 0; }
.rc .row-o { display: flex; justify-content: space-between; gap: var(--space-2); font-size: 13px; padding: 3px 0; border-top: 1px solid var(--border); font-variant-numeric: tabular-nums; }
.rc .row-o:first-of-type { border-top: 0; }
.rc .learn h4 { margin: var(--space-4) 0 var(--space-2); font-size: 14px; }
.rc .learn p { margin: 0 0 var(--space-3); font-size: 13px; line-height: 1.55; }
.rc .math-display { overflow-x: auto; }
.rc .busy { opacity: .55; transition: opacity .15s; }
@media (max-width: 1320px) { .rc { grid-template-columns: 290px minmax(0, 1fr); } .rc > .right { grid-column: 1 / -1; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); } }
@media (max-width: 800px) { .rc { grid-template-columns: minmax(0, 1fr); } }`;

const f3 = v => v.toFixed(3);
const ORDER_COLORS = ['var(--series-3)', 'var(--series-4)', 'var(--series-5)', 'var(--series-6)', 'var(--series-7)', 'var(--series-8)'];

export async function mount(root, ui) {
  const style = document.createElement('style'); style.textContent = CSS; document.head.append(style);
  const el = ui.element;
  const [presets, mats] = await Promise.all([ui.api('presets'), ui.api('materials')]);
  const matOpts = mats.map(m => [m.id, `${m.name} (n≈${m.n.toFixed(2)})`]);
  const S = {
    spec: structuredClone(presets[0].spec), sel: null, data: null, field: null, mode: 'abs', level: 'intuition', orders: false, token: 0,
  };

  /* ------------------------------------------------------------- controls */
  const controls = el('div', undefined, 'controls'), layersHost = el('div', undefined, 'controls');
  const pairs = {};
  const select = (labelText, obj, key, options, onChange) => {
    const s = document.createElement('select');
    for (const [v, t] of options) s.append(Object.assign(el('option', t), { value: v }));
    s.value = obj[key]; s.addEventListener('change', () => { obj[key] = s.value; (onChange ?? changed)(); }); return ui.field(labelText, s);
  };
  const number = (labelText, obj, key, min, max, step, slider = false, onChange) => {
    const n = document.createElement('input'); n.type = 'number'; n.min = min; n.max = max; n.step = step; n.value = obj[key];
    const set = v => { v = Math.min(max, Math.max(min, Number(v))); if (Number.isNaN(v)) return; obj[key] = v; (onChange ?? changed)(); };
    if (!slider) { n.addEventListener('input', () => { if (n.value !== '') set(n.value) }); return ui.field(labelText, n); }
    const r = document.createElement('input'); r.type = 'range'; r.min = min; r.max = max; r.step = step; r.value = obj[key];
    const box = el('div', undefined, 'pair'); box.append(r, n);
    r.addEventListener('input', () => { n.value = r.value; set(r.value) }); n.addEventListener('input', () => { if (n.value !== '') { r.value = n.value; set(n.value) } });
    return ui.field(labelText, box);
  };
  const seg = (obj, key, items, onChange) => {
    const g = el('div', undefined, 'seg');
    for (const [v, t] of items) {
      const b = el('button', t); b.type = 'button'; b.dataset.v = v; b.setAttribute('aria-pressed', String(obj[key] === v));
      b.addEventListener('click', () => { obj[key] = v; for (const x of g.children) x.setAttribute('aria-pressed', String(x.dataset.v === v)); onChange(v) }); g.append(b);
    }
    return g;
  };

  const presetSel = document.createElement('select');
  for (const p of presets) presetSel.append(Object.assign(el('option', p.title), { value: p.id }));
  presetSel.addEventListener('change', () => { S.spec = structuredClone(presets.find(p => p.id === presetSel.value).spec); S.sel = null; S.field = null; buildControls(); changed(); });

  function buildControls() {
    const sp = S.spec; sp.factorization ??= 'li'; sp.n_orders ??= 10;
    controls.replaceChildren(
      ui.field('Preset', presetSel),
      number('Period Λ (nm)', sp, 'period', 50, 5000, 5, true),
      select('Superstrate (incidence side)', sp, 'superstrate', matOpts),
      select('Substrate', sp, 'substrate', matOpts),
      ui.field('Polarisation', seg(sp, 'pol', [['TE', 'TE (E ∥ grooves)'], ['TM', 'TM (H ∥ grooves)']], changed)),
      number('Incidence angle θ (°)', sp, 'theta', 0, 85, 1, true),
      select('Sweep', sp.sweep, 'kind', [['wavelength', 'Wavelength (nm)'], ['angle', 'Angle (°)']], () => { if (sp.sweep.kind === 'angle') Object.assign(sp.sweep, { min: 0, max: 80, n: 140 }); else Object.assign(sp.sweep, { min: 350, max: 900, n: 150 }); buildControls(); changed(); }),
      Object.assign(el('div', undefined, 'two'), {}),
      number(sp.sweep.kind === 'wavelength' ? 'Fixed angle above; field λ (nm)' : 'Wavelength (nm)', sp, 'wavelength', 200, 3000, 5, true, () => { S.sel = { x: sp.wavelength }; changedField(); }));
    const two = controls.children[7]; two.append(number('From', sp.sweep, 'min', 0, 3000, 1), number('To', sp.sweep, 'max', 1, 3000, 1));
    const lc = ui.card('Layers (top → bottom)'); lc.style.padding = 'var(--space-4)';
    layersHost.replaceChildren();
    sp.layers.forEach((L, i) => layersHost.append(layerCard(L, i)));
    const add = ui.button('Add layer', { small: true, variant: 'ghost', onClick: () => { sp.layers.push({ kind: 'uniform', thickness: 100, material: 'sio2' }); buildControls(); changed() } });
    layersHost.append(add);
    const numerics = el('div', undefined, 'controls');
    numerics.append(number('Diffraction orders kept (±N)', sp, 'n_orders', 1, 30, 1, true), select('TM factorisation', sp, 'factorization', [['li', 'Li inverse rule'], ['naive', 'Naive (Laurent) — slow convergence']]));
    leftLayers.replaceChildren(el('h2', 'Layers (top → bottom)'), layersHost);
    leftNum.replaceChildren(el('h2', 'Numerics'), numerics);
  }
  function layerCard(L, i) {
    const c = el('div', undefined, 'layer'), h = el('h3'); h.append(document.createTextNode(`Layer ${i + 1}`), el('span', undefined, 'spacer'),
      ui.button('↑', { small: true, variant: 'ghost', aria: 'Move up', onClick: () => { if (i) { [S.spec.layers[i - 1], S.spec.layers[i]] = [S.spec.layers[i], S.spec.layers[i - 1]]; buildControls(); changed() } } }),
      ui.button('✕', { small: true, variant: 'ghost', aria: 'Remove layer', onClick: () => { S.spec.layers.splice(i, 1); buildControls(); changed() } }));
    const kind = select('Type', L, 'kind', [['uniform', 'Uniform'], ['grating', 'Lamellar grating']], () => { buildControls(); changed() });
    c.append(h, kind, number('Thickness (nm)', L, 'thickness', 1, 5000, 1),
      select(L.kind === 'grating' ? 'Groove (background) material' : 'Material', L, 'material', matOpts));
    if (L.kind === 'grating') c.append(select('Bar material', L, 'bar_material', matOpts), number('Fill (bar width / Λ)', L, 'fill', 0.05, 0.95, 0.01, true));
    return c;
  }
  const left = el('aside'), cc = ui.card('Structure'), leftLayers = ui.card(), leftNum = ui.card();
  cc.append(controls); left.append(cc, leftLayers, leftNum);

  /* ------------------------------------------------------------- centre */
  const status = ui.badge('', '');
  const head = el('div', undefined, 'headrow');
  const ordersToggle = el('div', undefined, 'seg');
  for (const [v, t] of [[false, 'R, T'], [true, 'Show T per order']]) {
    const b = el('button', t); b.type = 'button'; b.setAttribute('aria-pressed', String(S.orders === v));
    b.addEventListener('click', () => { S.orders = v; for (const x of ordersToggle.children) x.setAttribute('aria-pressed', String(x === b)); renderCenter() }); ordersToggle.append(b);
  }
  head.append(ordersToggle, el('span', undefined, 'spacer'), status);
  const centre = el('section'), centerBody = el('div', undefined, 'controls'); centre.append(head, centerBody);

  function spectrumChart(d) {
    return responsive(w => {
      const m = { l: 52, r: 14, t: 14, b: 40 }, h = 320;
      const x = niceScale(d.x[0], d.x.at(-1), 7), y = { lo: 0, hi: 1, ticks: [0, 0.25, 0.5, 0.75, 1] };
      const root = svg('svg', { viewBox: `0 0 ${w} ${h}`, class: 'chart', role: 'img', 'aria-label': 'Reflection and transmission spectrum' });
      const { X, Y } = axes(root, { w, h, m, x: { lo: d.x[0], hi: d.x.at(-1) }, y, xLabel: d.axis === 'wavelength' ? 'wavelength (nm)' : 'incidence angle (°)', yLabel: 'efficiency', xTicks: x.ticks.filter(t => t >= d.x[0] && t <= d.x.at(-1)) });
      const line = (vals, color, wd = 2, dash) => root.append(svg('path', { d: vals.map((v, i) => `${i ? 'L' : 'M'}${X(d.x[i]).toFixed(1)} ${Y(v).toFixed(1)}`).join(''), fill: 'none', stroke: color, 'stroke-width': wd, 'stroke-dasharray': dash ?? '' }));
      if (S.orders) d.orders.forEach((n, k) => { if (n !== 0) line(d.T_orders[n], ORDER_COLORS[k % 6], 1.4, '4 3') });
      line(d.R, 'var(--series-2)'); line(d.T, 'var(--series-1)');
      const sx = S.sel?.x;
      const marker = svg('line', { y1: m.t, y2: h - m.b, stroke: 'var(--text)', 'stroke-width': 1.5, 'stroke-dasharray': '4 3', display: sx == null || sx < d.x[0] || sx > d.x.at(-1) ? 'none' : '' });
      if (sx != null) { marker.setAttribute('x1', X(sx)); marker.setAttribute('x2', X(sx)) }
      root.append(marker);
      [['R', 'var(--series-2)'], ['T', 'var(--series-1)']].forEach(([t, c], i) => root.append(svg('line', { x1: w - m.r - 60, x2: w - m.r - 40, y1: m.t + 10 + i * 16, y2: m.t + 10 + i * 16, stroke: c, 'stroke-width': 3 }), label(t, { x: w - m.r - 34, y: m.t + 14 + i * 16, fill: 'var(--text)', 'font-size': 12 })));
      if (S.orders) d.orders.filter(n => n !== 0).forEach((n, k) => root.append(label(`T${n > 0 ? '+' : ''}${n}`, { x: m.l + 8 + k * 42, y: m.t + 12, fill: ORDER_COLORS[k % 6], 'font-size': 11 })));
      root.style.cursor = 'crosshair';
      root.addEventListener('click', ev => { const r = root.getBoundingClientRect(), px = (ev.clientX - r.left) * w / r.width; const v = d.x[0] + (px - m.l) / (w - m.l - m.r) * (d.x.at(-1) - d.x[0]); if (v >= d.x[0] && v <= d.x.at(-1)) pick(v) });
      return root;
    });
  }
  function pick(v) {
    const sp = S.spec; v = +v.toFixed(2); S.sel = { x: v };
    if (sp.sweep.kind === 'wavelength') sp.wavelength = v; else sp.theta = v;
    buildControls(); changedField();
  }

  function fieldCanvas(f) {
    const nx = f.x.length, nz = f.z.length, zmin = f.z[0], zmax = f.z_end, period = f.period, size = 2;     // two periods side by side
    const W = 720, H = Math.round(W * (zmax - zmin) / (size * period)); const cv = document.createElement('canvas'); cv.width = W; cv.height = Math.max(120, Math.min(H, 900));
    const ctx = cv.getContext('2d'), img = ctx.createImageData(cv.width, cv.height), data = S.mode === 'abs' ? f.abs : f.re;
    let mx = 0; for (const row of data) for (const v of row) mx = Math.max(mx, Math.abs(v)); mx = mx || 1;
    const surf = [246, 247, 249];
    for (let py = 0; py < cv.height; py++) {
      const z = zmin + (py / cv.height) * (zmax - zmin);
      let lo = 0; while (lo < nz - 2 && f.z[lo + 1] <= z) lo++;
      const t = Math.min(1, Math.max(0, (z - f.z[lo]) / ((f.z[lo + 1] - f.z[lo]) || 1)));
      for (let px = 0; px < cv.width; px++) {
        const xi = ((px / cv.width) * size % 1) * nx, i0 = Math.floor(xi) % nx, i1 = (i0 + 1) % nx, tx = xi - Math.floor(xi);
        const v = ((data[lo][i0] * (1 - tx) + data[lo][i1] * tx) * (1 - t) + (data[lo + 1][i0] * (1 - tx) + data[lo + 1][i1] * tx) * t) / mx;
        let rgb;
        if (S.mode === 'abs') { const a = Math.min(1, v); rgb = [Math.round(246 + (180 - 246) * a), Math.round(247 + (83 - 247) * a), Math.round(249 + (9 - 249) * a)]; }
        else { const a = Math.min(1, Math.abs(v)), e = v < 0 ? [37, 99, 235] : [220, 38, 38]; rgb = surf.map((s, k) => Math.round(s + (e[k] - s) * a)); }
        const o = (py * cv.width + px) * 4; img.data[o] = rgb[0]; img.data[o + 1] = rgb[1]; img.data[o + 2] = rgb[2]; img.data[o + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
    const Z = z => (z - zmin) / (zmax - zmin) * cv.height;
    ctx.strokeStyle = css('--text'); ctx.lineWidth = 1.2;
    let zt = 0;
    for (const L of f.layers) {
      ctx.setLineDash([]); ctx.beginPath(); ctx.moveTo(0, Z(zt)); ctx.lineTo(cv.width, Z(zt)); ctx.stroke();
      for (let rep = 0; rep < size; rep++) for (const [a, b] of L.bars) { ctx.strokeRect((rep + a) / size * cv.width, Z(zt), (b - a) / size * cv.width, Z(zt + L.thickness) - Z(zt)); }
      zt += L.thickness;
    }
    ctx.beginPath(); ctx.moveTo(0, Z(zt)); ctx.lineTo(cv.width, Z(zt)); ctx.stroke();
    return cv;
  }

  function renderCenter() {
    centerBody.replaceChildren();
    if (!S.data) { centerBody.append(ui.emptyState({ title: 'Computing…', text: 'First spectrum.' })); return; }
    const c1 = ui.card(); c1.append(el('h2', 'Reflection and transmission'), spectrumChart(S.data),
      el('p', 'Click the spectrum to compute the field inside the structure at that point. Lossless: R + T = 1.', 'hint'));
    centerBody.append(c1);
    const c2 = ui.card(); const bar = el('div', undefined, 'headrow'); bar.append(el('h2', S.field ? `${S.field.quantity} through the stack (two periods)` : 'Field'),
      el('span', undefined, 'spacer'), seg(S, 'mode', [['abs', '|ψ|'], ['re', 'Re ψ']], () => renderCenter()));
    c2.append(bar);
    c2.append(S.field ? fieldCanvas(S.field) : el('p', 'Computing field…', 'hint'));
    centerBody.append(c2);
  }

  /* ------------------------------------------------------------- right */
  const right = el('section', undefined, 'right');
  const interp = ui.card(), details = ui.card(), learn = ui.card(); learn.classList.add('learn'); right.append(interp, details, learn);
  function renderRight() {
    interp.replaceChildren(el('h2', 'At the selected point'));
    const d = S.data, f = S.field;
    if (f) {
      const dl = el('dl', undefined, 'kv');
      const where = S.spec.sweep.kind === 'wavelength' ? `λ = ${S.spec.wavelength} nm, θ = ${S.spec.theta}°` : `λ = ${S.spec.wavelength} nm, θ = ${S.spec.theta}°`;
      dl.append(el('dt', 'Point'), el('dd', where), el('dt', 'Reflected R'), el('dd', f3(f.R)), el('dt', 'Transmitted T'), el('dd', f3(f.T)), el('dt', 'R + T'), el('dd', (f.R + f.T).toFixed(6)));
      interp.append(dl);
    } else interp.append(el('p', 'Click the spectrum.', 'hint'));
    if (d) {
      interp.append(el('h2', 'Propagating orders over the sweep'));
      const prop = d.orders.map(n => ({ n, max: Math.max(...d.T_orders[n], ...d.R_orders[n]) }));
      for (const p of prop) { const r = el('div', undefined, 'row-o'); r.append(el('span', `order ${p.n > 0 ? '+' : ''}${p.n}`), el('span', `max efficiency ${f3(p.max)}`)); interp.append(r); }
      interp.append(el('p', 'Orders that never carry power over the sweep are omitted (evanescent or negligible).', 'hint'));
    }
    details.replaceChildren(el('h2', 'Solver details'));
    const dl = el('dl', undefined, 'kv');
    for (const [k, v] of [['Method', 'RCWA / FMM, 1D'], ['Harmonics', d ? String(d.n_harmonics) : '-'], ['Assembly', 'scattering matrices'], ['TM rule', S.spec.factorization], ['Superstrate ε', d ? d.eps.superstrate.toFixed(3) : '-'], ['Substrate ε', d ? d.eps.substrate.toFixed(3) : '-']]) dl.append(el('dt', k), el('dd', v));
    details.append(dl, ui.notice('Material data: indicative constant indices, not validated optical data.', { tone: 'warning' }),
      el('p', 'Plane-wave transmission is not a light-extraction efficiency.', 'hint'));
    renderLearn();
  }
  function renderLearn() {
    learn.replaceChildren();
    const t = ui.tabs(LEVELS, k => { S.level = k; renderLearn() }); for (const x of t.children) x.setAttribute('aria-selected', String(x.dataset.key === S.level));
    learn.append(t); for (const [kind, text] of CONTENT[S.level]) learn.append(kind === 'h' ? el('h4', text) : mathText(text));
  }

  /* ------------------------------------------------------------- data flow */
  let timer, ftimer;
  const body = () => JSON.stringify(S.spec);
  const post = path => ui.api(path, { method: 'POST', body: body(), headers: { 'Content-Type': 'application/json' } });
  function changed() { clearTimeout(timer); timer = setTimeout(refresh, 250) }
  function changedField() { clearTimeout(ftimer); ftimer = setTimeout(loadField, 150); renderCenter() }
  async function refresh() {
    const tok = ++S.token; status.textContent = 'computing…'; centerBody.classList.add('busy');
    try {
      const d = await post('spectrum'); if (tok !== S.token) return; S.data = d;
      if (!S.sel) S.sel = { x: S.spec.sweep.kind === 'wavelength' ? S.spec.wavelength : S.spec.theta };
      status.textContent = ''; centerBody.classList.remove('busy'); renderCenter(); renderRight(); loadField();
    } catch (e) { if (e.name === 'AbortError') return; status.textContent = ''; centerBody.classList.remove('busy'); ui.notify(e.message, 'danger') }
  }
  async function loadField() {
    const tok = S.token;
    try { const f = await post('field'); if (tok !== S.token) return; S.field = f; renderCenter(); renderRight() } catch (e) { if (e.name !== 'AbortError') ui.notify(e.message, 'danger') }
  }

  root.append(ui.pageHeader({ title: 'Grating and multilayer explorer', description: 'Rigorous coupled-wave analysis of 1D gratings and stacks: spectra, diffraction orders, internal fields.' }));
  const app = el('div', undefined, 'rc'); app.append(left, centre, right); root.append(app);
  buildControls(); renderCenter(); renderLearn();
  await refresh();
  return () => { clearTimeout(timer); clearTimeout(ftimer); S.token++; style.remove() };
}
