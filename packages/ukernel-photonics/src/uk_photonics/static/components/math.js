/* Math rendering for Photonics Studio (public component of the `photonics` branch).
     import { loadMath, mathText } from '/modules/photonics/components/math.js'
   KaTeX 0.19 (MIT) is vendored under /modules/photonics/vendor/katex: no CDN, works offline under the default CSP. */
const BASE = '/modules/photonics/vendor/katex';
let ready;

export function loadMath() {
  ready ??= new Promise((resolve, reject) => {
    if (!document.querySelector('link[data-katex]')) {
      const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = `${BASE}/katex.min.css`; l.dataset.katex = ''; document.head.append(l);
    }
    if (window.katex) return resolve(window.katex);
    const s = document.createElement('script'); s.src = `${BASE}/katex.min.js`;
    s.onload = () => resolve(window.katex); s.onerror = () => reject(new Error('KaTeX failed to load')); document.head.append(s);
  });
  return ready;
}

/** Builds an element from text with $inline$ / $$display$$ math and **bold**. Text is never parsed as HTML. */
export function mathText(source, tag = 'p', cls = '') {
  const root = document.createElement(tag); if (cls) root.className = cls;
  const parts = source.split(/(\$\$[^$]+\$\$|\$[^$]+\$)/g);
  const pending = [];
  for (const part of parts) {
    if (!part) continue;
    if (part.startsWith('$')) {
      const display = part.startsWith('$$'), tex = part.slice(display ? 2 : 1, display ? -2 : -1);
      const el = document.createElement(display ? 'div' : 'span'); el.className = display ? 'math-display' : 'math-inline'; el.textContent = tex;
      pending.push([el, tex, display]); root.append(el);
    } else for (const seg of part.split(/(\*\*[^*]+\*\*)/g)) {
      if (!seg) continue;
      if (seg.startsWith('**')) { const b = document.createElement('strong'); b.textContent = seg.slice(2, -2); root.append(b); }
      else root.append(document.createTextNode(seg));
    }
  }
  loadMath().then(k => { for (const [el, tex, display] of pending) k.render(tex, el, { displayMode: display, throwOnError: false }); }).catch(() => {});
  return root;
}
