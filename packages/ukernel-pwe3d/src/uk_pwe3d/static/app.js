import { mathText } from '/modules/photonics/components/math.js';
import { svg, label, niceScale, responsive, axes } from '/modules/photonics/components/plot.js';
import { LEVELS, CONTENT } from './content.js';

const CSS = `
.p3 { display: grid; grid-template-columns: 290px minmax(0, 1fr) 330px; gap: var(--space-4); align-items: start; }
.p3 > aside, .p3 > section { display: grid; gap: var(--space-4); min-width: 0; }
.p3 .card { padding: var(--space-4); } .p3 .card > h2 { font-size: 14px; margin-bottom: var(--space-3); }
.p3 .controls { display: grid; gap: var(--space-3); min-width: 0; }
.p3 .field select, .p3 .field input[type=number] { width: 100%; min-width: 0; box-sizing: border-box; }
.p3 .pair { display: grid; grid-template-columns: minmax(0, 1fr) 76px; gap: var(--space-2); align-items: center; }
.p3 .pair input[type=range] { width: 100%; accent-color: var(--primary); }
.p3 svg.chart { width: 100%; height: auto; display: block; font-family: var(--font); }
.p3 canvas { width: 100%; max-width: 360px; height: auto; border: 1px solid var(--border); border-radius: var(--radius); }
.p3 .headrow { display: flex; flex-wrap: wrap; gap: var(--space-3); align-items: center; } .p3 .headrow h2 { font-size: 14px; margin: 0; }
.p3 .kv { display: grid; grid-template-columns: auto 1fr; gap: 4px var(--space-3); font-size: 13px; margin: 0; }
.p3 .kv dt { color: var(--muted); } .p3 .kv dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; }
.p3 .hint { font-size: 12px; color: var(--muted); margin: 0; }
.p3 .learn h4 { margin: var(--space-4) 0 var(--space-2); font-size: 14px; } .p3 .learn p { margin: 0 0 var(--space-3); font-size: 13px; line-height: 1.55; }
.p3 .math-display { overflow-x: auto; } .p3 .busy { opacity: .55; transition: opacity .15s; }
@media (max-width: 1320px) { .p3 { grid-template-columns: 280px minmax(0, 1fr); } .p3 > .right { grid-column: 1 / -1; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); } }
@media (max-width: 800px) { .p3 { grid-template-columns: minmax(0, 1fr); } }`;
const f4 = v => v.toFixed(4);

export async function mount(root, ui) {
  const style = document.createElement('style'); style.textContent = CSS; document.head.append(style);
  const el = ui.element;
  const presets = await ui.api('presets');
  const S = { spec: structuredClone(presets[0].spec), data: null, field: null, level: 'intuition', token: 0, ik: 4, band: 2, axis: 2, pos: 0 };
  const controls = el('div', undefined, 'controls');
  const select = (t, obj, key, opts, cb) => { const s = document.createElement('select'); for (const [v, x] of opts) s.append(Object.assign(el('option', x), { value: v })); s.value = obj[key]; s.addEventListener('change', () => { obj[key] = isNaN(opts[0][0]) ? s.value : Number(s.value); (cb ?? changed)() }); return ui.field(t, s) };
  const number = (t, obj, key, min, max, step, cb) => {
    const n = document.createElement('input'); n.type = 'number'; n.min = min; n.max = max; n.step = step; n.value = obj[key];
    const r = document.createElement('input'); r.type = 'range'; r.min = min; r.max = max; r.step = step; r.value = obj[key];
    const box = el('div', undefined, 'pair'); box.append(r, n);
    const set = v => { v = Math.min(max, Math.max(min, Number(v))); if (!Number.isNaN(v)) { obj[key] = v; (cb ?? changed)() } };
    r.addEventListener('input', () => { n.value = r.value; set(r.value) }); n.addEventListener('input', () => { if (n.value !== '') { r.value = n.value; set(n.value) } });
    return ui.field(t, box);
  };
  const presetSel = document.createElement('select');
  for (const p of presets) presetSel.append(Object.assign(el('option', p.title), { value: p.id }));
  presetSel.addEventListener('change', () => { S.spec = structuredClone(presets.find(p => p.id === presetSel.value).spec); S.ik = 4; buildControls(); changed() });
  function buildControls() {
    const sp = S.spec;
    controls.replaceChildren(ui.field('Preset', presetSel),
      select('Structure', sp, 'structure', [['diamond', 'Diamond (2 spheres / fcc cell)'], ['sc', 'Simple cubic'], ['fcc', 'Face-centred cubic'], ['bcc', 'Body-centred cubic']]),
      number('Sphere radius (a)', sp, 'radius', 0.05, 0.5, 0.005), number('ε spheres', sp, 'eps_sphere', 1, 30, 0.1), number('ε background', sp, 'eps_bg', 1, 30, 0.1),
      number('Plane-wave cut-off', sp, 'cutoff', 2, 4.5, 0.5), number('Bands', sp, 'n_bands', 4, 12, 1), number('k-points per segment', sp, 'n_per_segment', 3, 12, 1));
  }
  const left = el('aside'), c1 = ui.card('Structure'); c1.append(controls); left.append(c1);
  const status = ui.badge('', ''); const head = el('div', undefined, 'headrow'); head.append(el('span', undefined, 'spacer'), status);
  const centre = el('section'), body = el('div', undefined, 'controls'); centre.append(head, body);

  function bandChart(d) {
    return responsive(w => {
      const m = { l: 56, r: 14, t: 14, b: 36 }, h = 340, fmax = Math.max(...d.freq.flat()) * 1.03, ys = niceScale(0, fmax, 6), x0 = d.x[0], x1 = d.x.at(-1);
      const root = svg('svg', { viewBox: `0 0 ${w} ${h}`, class: 'chart', role: 'img', 'aria-label': '3D band structure' });
      const { X, Y } = axes(root, { w, h, m, x: { lo: x0, hi: x1 }, y: { lo: 0, hi: ys.ticks.at(-1), ticks: ys.ticks }, xLabel: '', yLabel: 'frequency ωa / 2πc', xTicks: [] });
      for (const g of d.gaps) root.append(svg('rect', { x: m.l, width: w - m.l - m.r, y: Y(g.hi), height: Y(g.lo) - Y(g.hi), fill: 'var(--primary)', opacity: .14 }));
      for (const t of d.ticks) { root.append(svg('line', { x1: X(t.x), x2: X(t.x), y1: m.t, y2: h - m.b, stroke: 'var(--border)' }), label(t.label, { x: X(t.x), y: h - m.b + 18, 'text-anchor': 'middle', fill: 'var(--text)', 'font-size': 12 })) }
      d.freq.forEach((f, b) => root.append(svg('path', { d: f.map((v, i) => `${i ? 'L' : 'M'}${X(d.x[i]).toFixed(1)} ${Y(v).toFixed(1)}`).join(''), fill: 'none', stroke: b === S.band ? 'var(--series-2)' : 'var(--series-1)', 'stroke-width': b === S.band ? 2.4 : 1.5 })));
      const xs = X(d.x[S.ik]); root.append(svg('line', { x1: xs, x2: xs, y1: m.t, y2: h - m.b, stroke: 'var(--text)', 'stroke-dasharray': '4 3' }));
      root.style.cursor = 'crosshair';
      root.addEventListener('click', ev => { const r = root.getBoundingClientRect(), px = (ev.clientX - r.left) * w / r.width, v = x0 + (px - m.l) / (w - m.l - m.r) * (x1 - x0); S.ik = d.x.reduce((bi, x, i) => Math.abs(x - v) < Math.abs(d.x[bi] - v) ? i : bi, 0); renderCenter(); loadField() });
      return root;
    });
  }
  function fieldCanvas(f) {
    const n = f.intensity.length, cv = document.createElement('canvas'); cv.width = cv.height = n * 6; const c = cv.getContext('2d');
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { const v = f.intensity[i][j]; c.fillStyle = `rgb(${Math.round(246 + (180 - 246) * v)},${Math.round(247 + (83 - 247) * v)},${Math.round(249 + (9 - 249) * v)})`; c.fillRect(i * 6, (n - 1 - j) * 6, 6, 6) }
    c.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue('--text').trim(); c.lineWidth = 1;
    const e = f.eps, hi = Math.max(...e.flat()), lo = Math.min(...e.flat());
    if (hi > lo) for (let i = 0; i < n - 1; i++) for (let j = 0; j < n - 1; j++) { if ((e[i][j] > lo) !== (e[i + 1][j] > lo)) { c.beginPath(); c.moveTo((i + 1) * 6, (n - 1 - j) * 6); c.lineTo((i + 1) * 6, (n - j) * 6); c.stroke() } if ((e[i][j] > lo) !== (e[i][j + 1] > lo)) { c.beginPath(); c.moveTo(i * 6, (n - 1 - j) * 6); c.lineTo((i + 1) * 6, (n - 1 - j) * 6); c.stroke() } }
    return cv;
  }
  function renderCenter() {
    body.replaceChildren();
    if (!S.data) { body.append(ui.emptyState({ title: 'Computing…', text: 'First band structure.' })); return }
    const a = ui.card(); a.append(el('h2', 'Band structure'), bandChart(S.data), el('p', 'Shaded: path gaps. Click the plot to choose a k-point; pick the highlighted band below.', 'hint')); body.append(a);
    const b = ui.card(), bar = el('div', undefined, 'headrow'); bar.append(el('h2', '|H|² on a plane through the cell'), el('span', undefined, 'spacer'));
    const mk = (t, key, opts) => { const s = document.createElement('select'); s.setAttribute('aria-label', t); for (const [v, x] of opts) s.append(Object.assign(el('option', x), { value: v })); s.value = S[key]; s.addEventListener('change', () => { S[key] = Number(s.value); renderCenter(); loadField() }); return s };
    bar.append(mk('Band', 'band', S.data.freq.map((_, i) => [i, `band ${i + 1}`])), mk('Plane', 'axis', [[2, 'z = 0'], [1, 'y = 0'], [0, 'x = 0']]));
    b.append(bar, S.field ? fieldCanvas(S.field) : el('p', 'Computing field…', 'hint'), el('p', `k-point ${S.ik + 1}/${S.data.x.length}${S.field ? `, a/λ = ${f4(S.field.freq)}` : ''}. Contours: material boundaries.`, 'hint')); body.append(b);
  }
  const right = el('section', undefined, 'right'), interp = ui.card(), details = ui.card(), learn = ui.card(); learn.classList.add('learn'); right.append(interp, details, learn);
  function renderRight() {
    const d = S.data; interp.replaceChildren(el('h2', 'Gaps along the path'));
    if (d) { if (!d.gaps.length) interp.append(el('p', 'No gap along this path.', 'hint')); const dl = el('dl', undefined, 'kv'); for (const g of d.gaps) dl.append(el('dt', `bands ${g.band}–${g.band + 1}`), el('dd', `${f4(g.lo)} → ${f4(g.hi)} (${(100 * g.relative).toFixed(1)} %)`)); interp.append(dl, el('p', 'Path gap only: a complete gap is not verified over the whole Brillouin zone.', 'hint')) }
    details.replaceChildren(el('h2', 'Solver details')); const dl = el('dl', undefined, 'kv');
    for (const [k, v] of [['Method', 'Vectorial 3D PWE'], ['Basis', 'Transverse (div H = 0 exact)'], ['Plane waves', d ? String(d.n_plane_waves) : '-'], ['Fill factor', d ? `${(100 * d.fill_factor).toFixed(1)} %` : '-'], ['Time', d ? `${d.seconds.toFixed(2)} s` : '-']]) dl.append(el('dt', k), el('dd', v));
    details.append(dl, ui.notice('Raise the cut-off and check that the bands stop moving: sharp high-contrast spheres converge slowly.', { tone: 'warning' }));
    renderLearn();
  }
  function renderLearn() { learn.replaceChildren(); const t = ui.tabs(LEVELS, k => { S.level = k; renderLearn() }); for (const x of t.children) x.setAttribute('aria-selected', String(x.dataset.key === S.level)); learn.append(t); for (const [k, tx] of CONTENT[S.level]) learn.append(k === 'h' ? el('h4', tx) : mathText(tx)) }

  let timer, ftimer;
  const post = (p, extra = {}) => ui.api(p, { method: 'POST', body: JSON.stringify({ ...S.spec, ...extra }), headers: { 'Content-Type': 'application/json' } });
  function changed() { clearTimeout(timer); timer = setTimeout(refresh, 400) }
  async function refresh() {
    const tok = ++S.token; status.textContent = 'computing…'; body.classList.add('busy');
    try { const d = await post('bands'); if (tok !== S.token) return; S.data = d; S.band = Math.min(S.band, d.freq.length - 1); S.ik = Math.min(S.ik, d.x.length - 1); status.textContent = ''; body.classList.remove('busy'); renderCenter(); renderRight(); loadField() }
    catch (e) { if (e.name === 'AbortError') return; status.textContent = ''; body.classList.remove('busy'); ui.notify(e.message, 'danger') }
  }
  function loadField() { clearTimeout(ftimer); ftimer = setTimeout(async () => { const tok = S.token; try { const f = await post('field', { k_index: S.ik, band: S.band, axis: S.axis, position: S.pos }); if (tok !== S.token) return; S.field = f; renderCenter() } catch (e) { if (e.name !== 'AbortError') ui.notify(e.message, 'danger') } }, 200) }

  root.append(ui.pageHeader({ title: '3D photonic crystal explorer', description: 'Vectorial plane-wave expansion for fully 3D-periodic crystals: spheres on sc, fcc, bcc and diamond lattices.' }));
  const app = el('div', undefined, 'p3'); app.append(left, centre, right); root.append(app);
  buildControls(); renderCenter(); renderLearn(); await refresh();
  return () => { clearTimeout(timer); clearTimeout(ftimer); S.token++; style.remove() };
}
