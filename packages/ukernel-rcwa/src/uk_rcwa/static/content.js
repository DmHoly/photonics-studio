/* Educational text, three levels. $...$ inline math, $$...$$ display (KaTeX). */
export const LEVELS = [{ key: 'intuition', label: 'Intuition' }, { key: 'physics', label: 'Physics' }, { key: 'math', label: 'Mathematics' }];
export const CONTENT = {
  intuition: [
    ['h', 'A grating splits light into beams'],
    ['p', 'When light hits a surface patterned at a scale comparable to its wavelength, it leaves in several directions: the **diffraction orders**. Order 0 is the ordinary reflection or transmission; the others exist only when the period is long enough compared with the wavelength.'],
    ['p', 'The spectrum shows how much light is reflected ($R$) and transmitted ($T$) at each wavelength. Sharp features are **resonances**: light gets trapped for a moment in the structure (guided modes in a slab, modes between bars) before leaving.'],
    ['h', 'What to try'],
    ['p', 'Open the GaN grating on a slab: narrow dips and peaks appear where the grating couples incident light into the slab. Click on the spectrum to see the field inside the structure at that wavelength.']],
  physics: [
    ['h', 'Orders and the grating equation'],
    ['p', 'With period $\\Lambda$, incidence angle $\\theta$ in a medium of index $n_1$, order $m$ leaves a medium of index $n_2$ at angle $\\theta_m$ given by $n_2\\sin\\theta_m=n_1\\sin\\theta-m\\lambda/\\Lambda$. If the right-hand side exceeds $n_2$ in magnitude, the order is evanescent and carries no power.'],
    ['h', 'Two polarisations'],
    ['p', '**TE**: the electric field is along the grooves ($E_y$). **TM**: the magnetic field is along the grooves ($H_y$). TM sees the permittivity discontinuity across the bar edges very differently, and is much harder numerically.'],
    ['h', 'Limits'],
    ['p', 'Plane-wave illumination (not a source inside the material), lossless, constant indices that are indicative values only, grooves infinite along $y$, incidence in the $xz$ plane. A transmission calculation is **not** a light-extraction efficiency: extraction needs internal sources (dipoles) or a reciprocity formulation.']],
  math: [
    ['h', 'Fourier modal method'],
    ['p', 'In each layer, expand the fields in the Floquet harmonics $e^{i k_{x,n}x}$, $k_{x,n}=k_0(n_1\\sin\\theta-n\\lambda/\\Lambda)$. For TE, $U=E_y$ and with $z\'=k_0z$:'],
    ['p', '$$\\frac{d^2U}{dz\'^2}=-(\\,[\\varepsilon]-K_x^2)\\,U,$$'],
    ['p', 'so the modes are the eigenvectors $W$ of $[\\varepsilon]-K_x^2$ with eigenvalues $q^2$, and $U=W(c^+e^{iqz\'}+c^-e^{-iq(z\'-d\')})$. $[\\varepsilon]$ is the Toeplitz matrix of the Fourier coefficients of $\\varepsilon$.'],
    ['h', 'TM and the factorisation rules'],
    ['p', 'For TM, with $U=H_y$ and $V=E_x$: $dU/dz\'=i\\,D\\,V$ and $dV/dz\'=i\\,(I-K_xGK_x)\\,U$. Li\'s rules give $D=[\\varepsilon^{-1}]^{-1}$ and $G=[\\varepsilon]^{-1}$ (inverse rule where a continuous quantity is the product of two discontinuous ones). The naive choice $D=[\\varepsilon]$, $G=[\\varepsilon^{-1}]$ converges far more slowly.'],
    ['h', 'Scattering-matrix assembly'],
    ['p', 'Matching $U$ and $V$ at each interface gives an interface scattering matrix $S$; propagation through a layer is $\\mathrm{diag}(e^{iqd\'})$ with $\\mathrm{Im}\\,q\\ge0$. Matrices are chained with the Redheffer star product $S_A\\star S_B$. Only decaying exponentials appear: thick layers and evanescent orders cannot overflow, unlike a transfer-matrix product.'],
    ['h', 'Efficiencies'],
    ['p', 'For propagating order $n$ (TE): $\\eta_n=|t_n|^2\\,\\mathrm{Re}(q_n)/\\mathrm{Re}(q_0)$; for TM, $\\mathrm{Re}(q_n/\\varepsilon)$ replaces $\\mathrm{Re}(q_n)$. Lossless: $\\sum\\eta=1$ (checked to 1e-13).']]
};
