export const LEVELS = [{ key: 'intuition', label: 'Intuition' }, { key: 'physics', label: 'Physics' }, { key: 'math', label: 'Mathematics' }];
export const CONTENT = {
  intuition: [
    ['h', 'Light in a 3D crystal'],
    ['p', 'A 3D photonic crystal repeats a pattern in all three directions, like atoms in a solid. Light can only travel with certain frequencies for each direction; the bands show which ones.'],
    ['p', 'A **gap** is a range of frequencies with no allowed light. In 3D it is much harder to get a gap in every direction than in 2D: it needs a high index contrast and the right geometry (the diamond structure is the classic one).'],
    ['h', 'What to try'],
    ['p', 'Load the diamond preset and read the gap between bands 2 and 3, then switch to simple cubic: no gap on the path. Move the radius and watch the gap close.']],
  physics: [
    ['h', 'Path gap versus complete gap'],
    ['p', 'The bands are computed along a path through high-symmetry points of the Brillouin zone. A gap on this path is a **path gap**; a **complete gap** requires it for every direction, which this view does not prove. Extremes of the bands usually lie on the path, but this is a check to run, not a certainty.'],
    ['h', 'Structures'],
    ['p', 'Spheres on simple cubic, fcc or bcc lattices; “diamond” places two spheres per fcc cell at $(0,0,0)$ and $(\\tfrac14,\\tfrac14,\\tfrac14)a$. Frequencies are in $a/\\lambda$, with $a$ the cubic lattice constant.'],
    ['h', 'Limits'],
    ['p', 'Convergence in plane waves is slow for sharp high-contrast spheres: raise the cut-off and watch the bands move (typically a few percent from the lowest settings). A photonic membrane, periodic only in plane, is not a 3D crystal and is handled by the RCWA tools.']],
  math: [
    ['h', 'Master equation'],
    ['p', '$$\\nabla\\times\\left(\\frac{1}{\\varepsilon(\\mathbf r)}\\nabla\\times\\mathbf H\\right)=\\left(\\frac{\\omega}{c}\\right)^2\\mathbf H,\\qquad \\nabla\\cdot\\mathbf H=0.$$'],
    ['p', 'The field is expanded on plane waves $e^{i(\\mathbf k+\\mathbf G)\\cdot\\mathbf r}$ with two polarisation vectors $\\mathbf e_{1,2}(\\mathbf G)\\perp\\mathbf k+\\mathbf G$, which makes $\\nabla\\cdot\\mathbf H=0$ exact. With $\\mathbf q_l=(\\mathbf k+\\mathbf G)\\times\\mathbf e_l$ the problem becomes the Hermitian matrix'],
    ['p', '$$M_{(\\mathbf G l),(\\mathbf G\' l\')}=\\eta_{\\mathbf G-\\mathbf G\'}\;\\mathbf q_l(\\mathbf G)\\cdot\\mathbf q_{l\'}(\\mathbf G\'),$$'],
    ['p', 'with $\\eta$ the Fourier coefficients of $1/\\varepsilon$, here by default the inverse of the Toeplitz matrix of $\\varepsilon$ (inverse rule). Sphere transforms are analytic: $3(\\sin x-x\\cos x)/x^3$ with $x=|\\mathbf G|R$.']],
};
