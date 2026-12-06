/* Educational text, three reading levels. $...$ is inline math, $$...$$ display math (KaTeX). */
export const LEVELS = [
  { key: 'intuition', label: 'Intuition' },
  { key: 'physics', label: 'Physics' },
  { key: 'math', label: 'Mathematics' }];

export const CONTENT = {
  intuition: [
    ['h', 'Light in a periodic material'],
    ['p', 'An electron moving through a crystal can only have certain energies: the periodic atoms open forbidden energy ranges. Light does the same in a material whose refractive index repeats on the scale of the wavelength. A forbidden range of frequencies is a **photonic band gap**: light of that colour cannot travel in the crystal.'],
    ['p', 'On the band diagram, the horizontal axis is the direction and the length of the wave vector $k$ along the edge of the smallest repeating region of $k$-space; the vertical axis is the frequency. Each curve is a family of allowed waves. Where no curve passes, there is a gap.'],
    ['p', 'Click any point of a curve: the map on the left shows how that wave arranges its electric (TM) or magnetic (TE) field between the rods or holes. Modes of the lower band sit mostly in the high-index material, modes of the upper band avoid it.'],
    ['h', 'What to try'],
    ['p', 'Switch between **pillars** and **holes**, then sweep the radius in the *Gap vs radius* tab: rods like to open TM gaps, connected networks of high index (holes) like to open TE gaps.']],
  physics: [
    ['h', 'Bloch waves and polarisations'],
    ['p', 'Because $\\varepsilon(\\mathbf r)$ is periodic, every mode is a Bloch wave $\\mathbf E_{\\mathbf k}(\\mathbf r)=e^{i\\mathbf k\\cdot\\mathbf r}\\mathbf u_{\\mathbf k}(\\mathbf r)$ with $\\mathbf u_{\\mathbf k}$ periodic. Only $\\mathbf k$ inside the first Brillouin zone is needed; bands $\\omega_n(\\mathbf k)$ are continuous in $\\mathbf k$.'],
    ['p', 'For propagation in the plane of periodicity ($k_z=0$), Maxwell\'s equations split into two scalar problems: **TM** (the only electric component is $E_z$) and **TE** (the only magnetic component is $H_z$). The two polarisations see the structure differently and have different gaps.'],
    ['h', 'Gaps: path versus complete'],
    ['p', 'The band diagram samples only the high-symmetry path $\\Gamma\\to X\\to M\\to\\Gamma$ (square) or $\\Gamma\\to M\\to K\\to\\Gamma$ (triangular). Band extrema usually, but not always, lie on this path. A gap seen on the path is therefore a **candidate**: a gap of the whole structure requires $\\max_k\\omega_n<\\min_k\\omega_{n+1}$ over the whole zone. The *Brillouin gaps* tab samples the irreducible zone, and reports the overlap of TE and TM (the in-plane complete gap).'],
    ['p', 'Even then, a 2D computation describes a structure infinitely long along $z$ and light with $k_z=0$. A real finite-height device (a nanowire, a membrane) couples to modes with $k_z\\neq0$ and to radiation.'],
    ['h', 'Limits of the model'],
    ['p', 'Lossless, non-dispersive, isotropic materials; constant indices are indicative; no finite height; no light line. Treat the results as design guidance, then validate with RCWA or FDTD.']],
  math: [
    ['h', 'Master equations'],
    ['p', 'With $c=1$ and $\\omega$ in units of $2\\pi/a$ after scaling, the harmonic Maxwell equations for non-magnetic, lossless media give'],
    ['p', '$$\\nabla\\times\\left(\\frac{1}{\\varepsilon(\\mathbf r)}\\nabla\\times\\mathbf H\\right)=\\left(\\frac{\\omega}{c}\\right)^2\\mathbf H,\\qquad \\nabla\\times\\nabla\\times\\mathbf E=\\left(\\frac{\\omega}{c}\\right)^2\\varepsilon(\\mathbf r)\\,\\mathbf E.$$'],
    ['p', 'For fields uniform along $z$ with $\\mathbf k=(k_x,k_y,0)$ these reduce to'],
    ['p', '$$\\text{TM: }\\ -\\nabla^2E_z=\\left(\\tfrac{\\omega}{c}\\right)^2\\varepsilon\\,E_z,\\qquad \\text{TE: }\\ -\\nabla\\cdot\\left(\\tfrac{1}{\\varepsilon}\\nabla H_z\\right)=\\left(\\tfrac{\\omega}{c}\\right)^2H_z.$$'],
    ['h', 'Plane-wave expansion'],
    ['p', 'Expand $\\varepsilon(\\mathbf r)=\\sum_{\\mathbf G}\\varepsilon_{\\mathbf G}e^{i\\mathbf G\\cdot\\mathbf r}$ and $E_z=\\sum_{\\mathbf G}c_{\\mathbf G}e^{i(\\mathbf k+\\mathbf G)\\cdot\\mathbf r}$. Projecting on each plane wave:'],
    ['p', '$$\\text{TM: }\\ |\\mathbf k+\\mathbf G|^2c_{\\mathbf G}=\\left(\\tfrac{\\omega}{c}\\right)^2\\sum_{\\mathbf G\'}\\varepsilon_{\\mathbf G-\\mathbf G\'}\\,c_{\\mathbf G\'}$$'],
    ['p', '$$\\text{TE: }\\ \\sum_{\\mathbf G\'}(\\mathbf k+\\mathbf G)\\cdot(\\mathbf k+\\mathbf G\')\\,\\eta_{\\mathbf G-\\mathbf G\'}\\,h_{\\mathbf G\'}=\\left(\\tfrac{\\omega}{c}\\right)^2h_{\\mathbf G}$$'],
    ['p', 'TM is a generalised Hermitian eigenproblem $A\\mathbf c=\\lambda B\\mathbf c$ with $A=\\mathrm{diag}|\\mathbf k+\\mathbf G|^2$ and $B_{\\mathbf G\\mathbf G\'}=\\varepsilon_{\\mathbf G-\\mathbf G\'}$ (positive definite), TE a standard one. The normalised frequency is $a/\\lambda=\\sqrt{\\lambda}/2\\pi$.'],
    ['h', 'Fourier coefficients'],
    ['p', 'For a disc of radius $r$ in a cell of area $A_c$ with filling $f=\\pi r^2/A_c$, the coefficient of the indicator is'],
    ['p', '$$\\chi_{\\mathbf G}=f\\,\\frac{2J_1(|\\mathbf G|r)}{|\\mathbf G|r},\\qquad \\chi_0=f,$$'],
    ['p', 'and for a rectangle $w\\times h$: $f\\,\\mathrm{sinc}(G_xw/2)\\,\\mathrm{sinc}(G_yh/2)$. Arbitrary profiles use the FFT of a sampled map.'],
    ['h', 'The TE factorisation rule'],
    ['p', 'In TE the operator contains the product of the discontinuous $1/\\varepsilon$ and the gradient of $H_z$, whose normal component is discontinuous at an interface. Truncating the product naively (Laurent rule, $\\eta_{\\mathbf G}$ = Fourier coefficients of $1/\\varepsilon$) converges slowly; the **inverse rule** uses $\\eta=[\\varepsilon_{\\mathbf G-\\mathbf G\'}]^{-1}$ (Ho, Chan, Soukoulis 1990; Li 1996). Both are available; the *Convergence* tab shows the difference.'],
    ['h', 'Field reconstruction'],
    ['p', 'The selected eigenvector gives $u(\\mathbf r)=\\sum_{\\mathbf G}c_{\\mathbf G}e^{i\\mathbf G\\cdot\\mathbf r}$, evaluated with an inverse FFT; the map shows $\\mathrm{Re}[e^{i\\mathbf k\\cdot\\mathbf r}u]$ with the global phase fixed to maximise the real part, or $|\\psi|^2$. Degenerate modes are arbitrary orthonormal mixtures.']],
};
