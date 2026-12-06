export const LEVELS = [{ key: 'intuition', label: 'Intuition' }, { key: 'physics', label: 'Physics' }, { key: 'math', label: 'Mathematics' }];
export const CONTENT = {
  intuition: [
    ['h', 'A forest of tiny pillars'],
    ['p', 'A nanopillar array is a surface covered by pillars a fraction of a wavelength wide; a perforated membrane is the opposite pattern, a thin layer drilled with holes. Light does not see individual pillars: it sees a layer whose optical properties are in between air and the pillar material, with extra effects when the period is close to the wavelength.'],
    ['p', 'The spectrum shows how much light is reflected and transmitted. Colours of dips and peaks change with radius, height and period. The map shows where the light concentrates: inside the pillars (modes trapped in the pillars) or between them.'],
    ['h', 'What to try'],
    ['p', 'Increase the radius: the array becomes denser and reflects more. Change the pillar height: you see oscillations (Fabry-Perot-like) whose spacing depends on the height. Compare square and triangular lattices.']],
  physics: [
    ['h', 'Diffraction by a 2D lattice'],
    ['p', 'For wave vector component $\\mathbf k_\\parallel$ along the surface, order $(m_1,m_2)$ has $\\mathbf k_\\parallel+\\mathbf G_{m_1m_2}$. It propagates in a medium of index $n$ only if $|\\mathbf k_\\parallel+\\mathbf G|<nk_0$. Below the first cut-off wavelength only order $(0,0)$ exists and the array acts as an effective layer.'],
    ['h', 'Vector fields and polarisation'],
    ['p', 'Because the pillars break the rotation symmetry, the field is vectorial: an s-polarised wave generally couples to p-polarised orders. At normal incidence on a square or triangular lattice the response is the same for any polarisation. “Unpolarised” is the mean of s and p.'],
    ['h', 'Limits'],
    ['p', 'Plane-wave illumination from outside is **not** a light-extraction efficiency: extraction of internal emission needs distributed dipole sources or a reciprocity formulation. Constant material indices are indicative, not measured data. Convergence in the number of harmonics is slow for high-contrast circular pillars: raise the cut-off and watch the result.']],
  math: [
    ['h', 'Tangential-field formulation'],
    ['p', 'With $\\mathbf u=(E_x,E_y)$ and $\\mathbf h=(\\eta_0H_x,\\eta_0H_y)$ expanded over the harmonics, eliminating $E_z$ and $H_z$ gives in each layer'],
    ['p', '$$\\mathbf u\'=i\\,A\\,\\mathbf h,\\qquad \\mathbf h\'=i\\,B\\,\\mathbf u,$$'],
    ['p', 'with $A$, $B$ built from $K_x$, $K_y$, the Toeplitz matrix $[\\varepsilon]$ of the permittivity and its matrix inverse (used for $E_z=D_z/\\varepsilon$). The modes are the eigenvectors of $AB$ with eigenvalues $q^2$; the layer solution is $\\mathbf u=W(f\\,e^{iqz\'}+b\\,e^{-iq(z\'-d\')})$.'],
    ['h', 'Assembly and power'],
    ['p', 'Interface scattering matrices are chained with the Redheffer star product (stable). The power of an order is $\\mathrm{Re}(E_xh_y^*-E_yh_x^*)$, normalised by the incident flux; for lossless structures $\\sum(R+T)=1$.']],
};
