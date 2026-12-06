import { mathText } from '/modules/photonics/components/math.js';
import { bandChart, brillouinChart, cellCanvas, convergenceChart, gapMapChart, zoneChart, polColor } from './charts.js';
import { LEVELS, CONTENT } from './content.js';

const CSS = `
.pwe { display: grid; grid-template-columns: 280px minmax(0, 1fr) 330px; gap: var(--space-4); align-items: start; }
.pwe > aside, .pwe > section { display: grid; gap: var(--space-4); min-width: 0; }
.pwe .card { padding: var(--space-4); }
.pwe .card > h2 { font-size: 14px; margin-bottom: var(--space-3); }
.pwe .controls { display: grid; gap: var(--space-3); min-width: 0; }
.pwe .field { min-width: 0; }
.pwe .field select, .pwe .pair input[type=number] { width: 100%; min-width: 0; box-sizing: border-box; }
.pwe .figs svg.chart { width: 100%; max-width: 240px; }
.pwe figcaption { max-width: 260px; }
.pwe .headrow { display: flex; flex-wrap: wrap; gap: var(--space-3); align-items: center; }
.pwe .headrow .badge:empty { display: none; }
.pwe .pair { display: grid; grid-template-columns: minmax(0, 1fr) 76px; gap: var(--space-2); align-items: center; }
.pwe .pair input[type=range] { width: 100%; accent-color: var(--primary); }
.pwe .seg { display: inline-flex; padding: 3px; background: var(--surface-2); border-radius: calc(var(--radius) + 3px); gap: 2px; }
.pwe .seg button { min-height: 28px; border: 0; background: transparent; color: var(--muted); font: 600 13px var(--font); padding: 0 12px; border-radius: var(--radius); cursor: pointer; }
.pwe .seg button[aria-pressed=true] { background: var(--surface); color: var(--text); box-shadow: var(--shadow-1); }
.pwe .figs { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: var(--space-4); align-items: start; }
.pwe .figs figure { margin: 0; display: grid; gap: var(--space-2); justify-items: center; }
.pwe figcaption { font-size: 12px; color: var(--muted); text-align: center; }
.pwe canvas.pwe-canvas { border: 1px solid var(--border); border-radius: var(--radius); max-width: 100%; height: auto; }
.pwe svg.chart { width: 100%; height: auto; display: block; font-family: var(--font); }
.pwe .kv { display: grid; grid-template-columns: auto 1fr; gap: 4px var(--space-3); font-size: 13px; margin: 0; }
.pwe .kv dt { color: var(--muted); } .pwe .kv dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; }
.pwe .gap { padding: var(--space-2) 0; border-top: 1px solid var(--border); font-size: 13px; }
.pwe .gap:first-child { border-top: 0; }
.pwe .gap b { font-variant-numeric: tabular-nums; }
.pwe .dot { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; }
.pwe .learn h4 { margin: var(--space-4) 0 var(--space-2); font-size: 14px; }
.pwe .learn p { margin: 0 0 var(--space-3); font-size: 13px; line-height: 1.55; }
.pwe .math-display { overflow-x: auto; padding: 2px 0; }
.pwe .hint { font-size: 12px; color: var(--muted); margin: 0; }
.pwe .busy { opacity: .55; transition: opacity .15s; }
@media (max-width: 1320px) { .pwe { grid-template-columns: 290px minmax(0, 1fr); } .pwe > .right { grid-column: 1 / -1; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); } }
@media (max-width: 800px) { .pwe { grid-template-columns: minmax(0, 1fr); } .pwe .figs { grid-template-columns: minmax(0, 1fr); } }`;

const f3 = v => v.toFixed(4);
const pct = v => `${(100 * v).toFixed(1)} %`;

export async function mount(root, ui) {
  const style = document.createElement('style'); style.textContent = CSS; document.head.append(style);
  const el = ui.element;
  const [presets, mats] = await Promise.all([ui.api('presets'), ui.api('materials')]);

  const S = {
    cell: { lattice: 'square', ratio: 1.5, motif: 'pillars', shape: 'circle', radius: 0.2, material: 'gan', medium: 'air', eps_material: null, eps_medium: null },
    num: { harmonics: 6, n_bands: 8, n_k: 16, fourier: 'analytic', te_rule: 'inverse' },
    pols: 'both', tab: 'bands', level: 'intuition', mode: 're',
    sel: null, bands: null, field: null, extra: {}, token: 0, dirty: {},
  };
  const pols = () => S.pols === 'both' ? ['TE', 'TM'] : [S.pols];

  /* ------------------------------------------------------------- controls */
  const controls = el('div', undefined, 'controls'), inputs = {};
  const select = (label, obj, key, options, help) => {
    const s = document.createElement('select');
    for (const [v, t] of options) { const o = el('option', t); o.value = v; s.append(o); }
    s.value = obj[key] ?? ''; s.addEventListener('change', () => { obj[key] = s.value; changed(key); });
    inputs[key] = s; return ui.field(label, s, help);
  };
  const slider = (label, obj, key, min, max, step, fmt = v => v, onChange) => {
    const r = document.createElement('input'), n = document.createElement('input'), box = el('div', undefined, 'pair');
    r.type = 'range'; n.type = 'number'; for (const i of [r, n]) { i.min = min; i.max = max; i.step = step; i.value = obj[key]; }
    const set = (v, fromUser = true) => { v = Math.min(max, Math.max(min, Number(v))); if (Number.isNaN(v)) return; obj[key] = v; r.value = v; if (document.activeElement !== n) n.value = v; if (fromUser) (onChange ?? (() => changed(key)))(); };
    r.addEventListener('input', () => set(r.value)); n.addEventListener('input', () => { if (n.value !== '') set(n.value) }); n.addEventListener('blur', () => { n.value = obj[key] });
    box.append(r, n); inputs[key] = { r, n, set }; return ui.field(label, box);
  };
  const segmented = (obj, key, items, onChange) => {
    const g = el('div', undefined, 'seg'); g.setAttribute('role', 'group');
    for (const [v, t] of items) {
      const b = el('button', t); b.type = 'button'; b.dataset.v = v; b.setAttribute('aria-pressed', String(obj[key] === v));
      b.addEventListener('click', () => { obj[key] = v; for (const x of g.children) x.setAttribute('aria-pressed', String(x.dataset.v === v)); onChange(v); }); g.append(b);
    }
    return g;
  };

  const presetSel = document.createElement('select'); presetSel.append(Object.assign(el('option', 'Custom'), { value: '' }));
  for (const p of presets) presetSel.append(Object.assign(el('option', p.title), { value: p.id }));
  presetSel.addEventListener('change', () => {
    const p = presets.find(x => x.id === presetSel.value); if (!p) return;
    Object.assign(S.cell, { ratio: 1.5, shape: 'circle', eps_material: null, eps_medium: null }, p.cell); syncControls(); changed('preset');
  });
  const motifSeg = segmented(S.cell, 'motif', [['pillars', 'Pillars'], ['holes', 'Holes']], () => changed('motif'));
  const matOptions = mats.map(m => [m.id, `${m.name}${m.epsilon ? ` (ε≈${m.epsilon.toFixed(2)})` : ''}`]);
  const fillOut = el('p', undefined, 'hint');
  controls.append(
    ui.field('Preset', presetSel),
    select('Lattice', S.cell, 'lattice', [['square', 'Square'], ['triangular', 'Triangular'], ['rectangular', 'Rectangular']]),
    slider('Rectangular ratio b/a', S.cell, 'ratio', 1, 3, 0.05),
    ui.field('Motif', motifSeg),
    select('Shape', S.cell, 'shape', [['circle', 'Circle'], ['rectangle', 'Square rod (2r side)']]),
    slider('Radius r / a', S.cell, 'radius', 0.05, 0.5, 0.005),
    fillOut,
    select('Dielectric material', S.cell, 'material', matOptions, 'Constant indices: approximate, not validated data.'),
    select('Other medium', S.cell, 'medium', matOptions));
  const epsBox = el('div', undefined, 'controls');
  const epsOver = { v: 5.76 }; const epsSlider = slider('ε override of the dielectric', epsOver, 'v', 1.5, 20, 0.05, v => v, () => { S.cell.eps_material = epsOver.v; changed('eps'); });
  const epsClear = ui.button('Use registry value', { small: true, variant: 'ghost', onClick: () => { S.cell.eps_material = null; epsBox.hidden = true; epsToggle.hidden = false; changed('eps'); } });
  const epsToggle = ui.button('Override ε…', { small: true, variant: 'ghost', onClick: () => { const m = mats.find(x => x.id === S.cell.material); epsSlider.querySelector('input[type=number]').value = epsOver.v = S.cell.eps_material = m?.epsilon ?? 5.76; epsSlider.querySelector('input[type=range]').value = epsOver.v; epsBox.hidden = false; epsToggle.hidden = true; changed('eps'); } });
  epsBox.hidden = true; epsBox.append(epsSlider, epsClear);
  controls.append(epsToggle, epsBox);

  const numerics = el('div', undefined, 'controls');
  numerics.append(
    slider('Plane-wave cutoff (harmonics)', S.num, 'harmonics', 1, 14, 1),
    slider('Bands', S.num, 'n_bands', 2, 16, 1),
    slider('k-points per segment', S.num, 'n_k', 4, 40, 1),
    select('Fourier coefficients', S.num, 'fourier', [['analytic', 'Analytic (exact shapes)'], ['fft', 'FFT of a sampled map']]),
    select('TE factorisation', S.num, 'te_rule', [['inverse', 'Inverse rule (Ho-Chan-Soukoulis)'], ['laurent', 'Laurent rule (FT of 1/ε)']]));
  const left = el('aside');
  const c1 = ui.card('Structure'), c2 = ui.card('Numerics'); c1.append(controls); c2.append(numerics); left.append(c1, c2);

  function syncControls() {
    for (const [k, v] of Object.entries(S.cell)) { const i = inputs[k]; if (!i) continue; if (i instanceof HTMLElement) i.value = v ?? ''; else i.set(v, false); }
    for (const b of motifSeg.children) b.setAttribute('aria-pressed', String(b.dataset.v === S.cell.motif));
    if (S.cell.eps_material !== null) { epsBox.hidden = false; epsToggle.hidden = true; epsOver.v = S.cell.eps_material; epsSlider.querySelector('input[type=number]').value = epsOver.v; epsSlider.querySelector('input[type=range]').value = epsOver.v; }
    else { epsBox.hidden = true; epsToggle.hidden = false; }
    inputs.ratio.r.closest('label').hidden = S.cell.lattice !== 'rectangular';
  }

  /* ------------------------------------------------------------- centre */
  const status = ui.badge('', '');
  const tabs = ui.tabs([{ key: 'bands', label: 'Bands' }, { key: 'convergence', label: 'Convergence' }, { key: 'gapmap', label: 'Gap vs radius' }, { key: 'zone', label: 'Brillouin gaps' }], k => { S.tab = k; renderCenter(); if (needsRun(k)) runExtra(k); });
  const polSeg = segmented(S, 'pols', [['both', 'TE + TM'], ['TE', 'TE'], ['TM', 'TM']], () => { selectDefaultIfInvalid(); renderCenter(); loadField(); renderRight(); });
  const head = el('div', undefined, 'headrow'); head.append(tabs, polSeg, el('span', undefined, 'spacer'), status);
  const centerBody = el('div'), centre = el('section'); centre.append(head, centerBody);

  const needsRun = k => k !== 'bands' && !S.extra[k];
  async function runExtra(k) {
    const tok = S.token; centerBody.classList.add('busy'); status.textContent = 'computing…';
    try {
      const body = { cell: S.cell };
      if (k === 'convergence') Object.assign(body, { pol: S.pols === 'TE' ? 'TE' : 'TM', point: S.cell.lattice === 'triangular' ? 'K' : 'X', harmonics: [2, 3, 4, 5, 6, 8, 10, 12], n_bands: 6, fourier: S.num.fourier, te_rule: S.num.te_rule });
      if (k === 'gapmap') Object.assign(body, { num: { ...S.num, harmonics: Math.min(S.num.harmonics, 6), n_k: Math.min(S.num.n_k, 8), n_bands: Math.min(S.num.n_bands, 8) }, r_min: 0.05, r_max: 0.49, steps: 19 });
      if (k === 'zone') Object.assign(body, { num: { ...S.num, harmonics: Math.min(S.num.harmonics, 8), n_bands: Math.min(S.num.n_bands, 10) }, n_sub: 8 });
      const path = { convergence: 'convergence', gapmap: 'sweep', zone: 'brillouin-gaps' }[k];
      const r = await ui.api(path, { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } });
      if (tok !== S.token) return; S.extra[k] = r;
    } catch (e) { if (e.name !== 'AbortError') ui.notify(e.message, 'danger'); }
    status.textContent = ''; centerBody.classList.remove('busy'); renderCenter();
  }

  function renderCenter() {
    centerBody.replaceChildren();
    if (!S.bands) { centerBody.append(ui.emptyState({ title: 'Computing…', text: 'First band structure.' })); return; }
    if (S.tab === 'bands') {
      const card = ui.card(); card.style.padding = 'var(--space-3)';
      const figs = el('div', undefined, 'figs');
      const kc = S.sel ? S.bands.lattice.k_cart[S.sel.ik] : null;
      const cellFig = el('figure'); cellFig.append(S.field ? cellCanvas({ lattice: S.bands.lattice, shape: S.bands.shape, eps: S.field.eps, field: S.field, mode: S.mode }) : cellCanvas({ lattice: S.bands.lattice, shape: S.bands.shape, eps: S.cachedEps ?? [[1]], }),
        el('figcaption', S.field ? `${S.field.quantity} · ${S.sel.pol} band ${S.sel.band + 1} · a/λ = ${f3(S.field.freq)}` : 'Real-space structure'));
      const bz = el('figure'); bz.append(brillouinChart({ lattice: S.bands.lattice, selectedK: kc }), el('figcaption', 'First Brillouin zone, reciprocal vectors, path Γ → …'));
      figs.append(cellFig, bz); card.append(figs);
      const modeSeg = segmented(S, 'mode', [['re', 'Re ψ'], ['intensity', '|ψ|²']], () => renderCenter());
      const bar = el('div', undefined, 'row'); bar.append(modeSeg, el('span', 'Click a point on a band to show its eigenmode.', 'hint'));
      const bandsCard = ui.card();
      bandsCard.append(bandChart({ path: S.bands.path, bands: Object.fromEntries(pols().map(p => [p, S.bands.pol[p].freq])), gaps: Object.fromEntries(pols().map(p => [p, S.bands.pol[p].gaps])), pols: pols(), selected: S.sel, onSelect: sel => { S.sel = sel; renderCenter(); loadField(); renderRight(); } }));
      centerBody.append(el('div', undefined, 'controls'));
      centerBody.firstChild.append(card, bar, bandsCard, el('p', 'Shaded bands: frequency ranges that no mode of that polarisation crosses along the displayed path. They are candidates for a gap, not proof of one: see the Brillouin gaps tab.', 'hint'));
    } else if (S.tab === 'convergence') {
      const d = S.extra.convergence, card = ui.card('Convergence with the plane-wave cutoff');
      if (!d) card.append(el('p', 'Computing…', 'hint'));
      else {
        card.append(el('p', `${d.pol} polarisation at ${d.point}; error relative to the largest cutoff (${d.rows.at(-1).n_plane_waves} plane waves). Slow decay means the truncation, not the physics, limits the result.`, 'hint'), convergenceChart({ rows: d.rows }),
          ui.table([{ label: 'cutoff' , key: 'harmonics', numeric: true }, { label: 'N', key: 'n_plane_waves', numeric: true }, { label: 'a/λ (band 1…3)', render: r => r.freq.slice(0, 3).map(f3).join('  ') }, { label: 'time', numeric: true, render: r => `${(1000 * r.seconds).toFixed(0)} ms` }], d.rows));
      }
      centerBody.append(card);
    } else if (S.tab === 'gapmap') {
      const d = S.extra.gapmap, card = ui.card('Gap edges versus radius');
      if (!d) card.append(el('p', 'Computing…', 'hint'));
      else card.append(el('p', 'Frequency ranges free of modes along the high-symmetry path, as the radius grows (reduced cutoff for speed). Path-limited: not a complete-gap map.', 'hint'), gapMapChart({ rows: d.rows, pols: pols() }));
      centerBody.append(card);
    } else {
      const d = S.extra.zone, card = ui.card('Gaps over the irreducible Brillouin zone');
      if (!d) card.append(el('p', 'Computing…', 'hint'));
      else {
        card.append(el('p', `${d.n_k_zone} k-points sampled in the irreducible zone (finite sampling can only overestimate a gap). Bars: range spanned by each band. Green outline: frequency range inside a gap of both TE and TM (in-plane complete gap, k_z = 0).`, 'hint'), zoneChart({ data: d }));
        const rows = [];
        for (const p of ['TE', 'TM']) for (const g of d.pol[p].zone_gaps) rows.push({ pol: p, scope: 'zone', ...g });
        for (const g of d.common_gaps) rows.push({ pol: 'TE∩TM', scope: 'common', ...g });
        card.append(rows.length ? ui.table([{ label: 'pol', key: 'pol' }, { label: 'bands', render: r => r.scope === 'common' ? '-' : `${r.band}-${r.band + 1}` }, { label: 'from', numeric: true, render: r => f3(r.lo) }, { label: 'to', numeric: true, render: r => f3(r.hi) }, { label: 'rel. width', numeric: true, render: r => pct(r.relative) }], rows) : ui.notice('No gap survives over the sampled zone for these parameters.', { tone: '' }));
        const pathOnly = ['TE', 'TM'].flatMap(p => d.pol[p].path_gaps.filter(g => !d.pol[p].zone_gaps.some(z => z.band === g.band)).map(g => `${p} ${g.band}-${g.band + 1}`));
        if (pathOnly.length) card.append(ui.notice(`Gaps seen on the path but closed elsewhere in the zone: ${pathOnly.join(', ')}.`, { tone: 'warning' }));
      }
      centerBody.append(card);
    }
  }

  /* ------------------------------------------------------------- right panel */
  const right = el('section', undefined, 'right');
  const interp = ui.card('Interpretation'), details = ui.card('Solver details'), learn = ui.card(); learn.classList.add('learn');
  right.append(interp, details, learn);
  function renderRight() {
    interp.replaceChildren(el('h2', 'Interpretation'));
    const b = S.bands;
    if (!b) return;
    const sel = S.sel;
    if (sel) {
      const kname = b.path.ticks.find(t => Math.abs(t.x - b.path.x[sel.ik]) < 1e-9)?.label;
      const box = el('div', undefined, 'gap');
      box.append(el('span', undefined, 'dot')); box.firstChild.style.background = polColor(sel.pol);
      box.append(document.createTextNode(`Selected: ${sel.pol} band ${sel.band + 1}, k = (${b.path.frac[sel.ik].map(v => v.toFixed(3)).join(', ')}) b${kname ? ` (${kname})` : ''}, `), Object.assign(el('b', `a/λ = ${f3(b.pol[sel.pol].freq[sel.ik][sel.band])}`)));
      interp.append(box);
    }
    for (const p of pols()) {
      const gaps = b.pol[p].gaps;
      if (!gaps.length) { const g = el('div', undefined, 'gap'); g.append(el('span', undefined, 'dot'), document.createTextNode(`${p}: no gap along the displayed path.`)); g.firstChild.style.background = polColor(p); interp.append(g); continue; }
      for (const g of gaps) {
        const d = el('div', undefined, 'gap'); d.append(el('span', undefined, 'dot')); d.firstChild.style.background = polColor(p);
        d.append(document.createTextNode(`${p} bands ${g.band}-${g.band + 1}: `), el('b', `${f3(g.lo)} → ${f3(g.hi)}`), document.createTextNode(`  (Δω/ω = ${pct(g.relative)}, path only)`));
        interp.append(d);
      }
    }
    const tip = S.cell.motif === 'pillars' ? 'Isolated high-index rods favour TM gaps.' : 'A connected high-index network (holes) favours TE gaps.';
    interp.append(el('p', `${tip} A gap along the path is a candidate; the “Brillouin gaps” tab tests it over the zone.`, 'hint'));
    details.replaceChildren(el('h2', 'Solver details'));
    const dl = el('dl', undefined, 'kv');
    const rows = [['Method', 'Plane-wave expansion, 2D'], ['Plane waves N', String(b.n_plane_waves)], ['Fourier', S.num.fourier === 'analytic' ? 'analytic' : 'FFT'], ['TE rule', S.num.te_rule],
      ['ε inclusion', b.cell.eps_inclusion.toFixed(3)], ['ε background', b.cell.eps_background.toFixed(3)], ['Fill factor', pct(b.cell.fill_factor)],
      ['Time TE / TM', `${(1000 * b.pol.TE.seconds).toFixed(0)} / ${(1000 * b.pol.TM.seconds).toFixed(0)} ms`], ['Units', 'a = 1, a/λ = ωa/2πc']];
    for (const [k, v] of rows) dl.append(el('dt', k), el('dd', v));
    details.append(dl);
    if (b.cell.status !== 'exact') details.append(ui.notice(`Material data: ${b.cell.status}.`, { tone: 'warning' }));
    renderLearn();
  }
  function renderLearn() {
    learn.replaceChildren();
    const t = ui.tabs(LEVELS, k => { S.level = k; renderLearn(); }); for (const x of t.children) x.setAttribute('aria-selected', String(x.dataset.key === S.level));
    learn.append(t);
    for (const [kind, text] of CONTENT[S.level]) learn.append(kind === 'h' ? el('h4', text) : mathText(text));
  }

  /* ------------------------------------------------------------- data flow */
  let timer, ftimer;
  function changed(key) {
    if (key !== 'preset') presetSel.value = '';
    syncVisibility(); clearTimeout(timer); timer = setTimeout(refresh, 250);
  }
  function syncVisibility() {
    inputs.ratio.r.closest('label').hidden = S.cell.lattice !== 'rectangular';
    const r = S.cell.radius, A = S.cell.lattice === 'triangular' ? Math.sqrt(3) / 2 : S.cell.lattice === 'rectangular' ? S.cell.ratio : 1;
    const area = S.cell.shape === 'circle' ? Math.PI * r * r : (2 * r) ** 2;
    fillOut.textContent = `Filling factor ${pct(area / A)}`;
  }
  function selectDefaultIfInvalid() {
    const b = S.bands; if (!b) return;
    if (!S.sel || !pols().includes(S.sel.pol) || S.sel.band >= S.num.n_bands || S.sel.ik >= b.path.x.length) {
      const ik = b.path.x.findIndex((x, i) => i > 0 && b.path.ticks.some(t => Math.abs(t.x - x) < 1e-9));
      S.sel = { pol: pols()[pols().length - 1], ik: Math.max(ik, 0), band: 0 };
    }
  }
  async function refresh() {
    const tok = ++S.token; S.extra = {}; status.textContent = 'computing…'; centerBody.classList.add('busy');
    try {
      const r = await ui.api('bands', { method: 'POST', body: JSON.stringify({ cell: S.cell, num: S.num }), headers: { 'Content-Type': 'application/json' } });
      if (tok !== S.token) return; S.bands = r; selectDefaultIfInvalid();
      status.textContent = ''; centerBody.classList.remove('busy');
      renderCenter(); renderRight(); await loadField(); if (needsRun(S.tab)) runExtra(S.tab);
    } catch (e) {
      if (e.name === 'AbortError') return;
      status.textContent = ''; centerBody.classList.remove('busy'); ui.notify(e.message, 'danger');
    }
  }
  async function loadField() {
    if (!S.sel || !S.bands) return; const tok = S.token, sel = { ...S.sel };
    clearTimeout(ftimer);
    ftimer = setTimeout(async () => {
      try {
        const r = await ui.api('field', { method: 'POST', body: JSON.stringify({ cell: S.cell, num: S.num, pol: sel.pol, k_frac: S.bands.path.frac[sel.ik], band: sel.band, grid: 96 }), headers: { 'Content-Type': 'application/json' } });
        if (tok !== S.token || !S.sel || S.sel.ik !== sel.ik || S.sel.band !== sel.band || S.sel.pol !== sel.pol) return;
        S.field = r; S.cachedEps = r.eps; if (S.tab === 'bands') renderCenter();
      } catch (e) { if (e.name !== 'AbortError') ui.notify(e.message, 'danger'); }
    }, 60);
  }

  root.append(ui.pageHeader({ title: 'Photonic crystal band structure explorer', description: 'Plane-wave expansion of Maxwell\'s equations for 2D periodic structures.' }));
  const app = el('div', undefined, 'pwe'); app.append(left, centre, right); root.append(app);
  syncControls(); syncVisibility(); renderCenter(); renderLearn();
  await refresh();
  return () => { clearTimeout(timer); clearTimeout(ftimer); S.token++; style.remove(); };
}
