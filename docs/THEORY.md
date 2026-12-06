# Theory, conventions and numerical choices

## Units and conventions

- Lengths in units of the lattice constant `a = 1`; `c = 1`. Frequencies are reported as `a/λ = ωa/2πc`.
- Direct vectors `a1, a2`; reciprocal vectors with `b_i · a_j = 2π δ_ij`. `r = f1 a1 + f2 a2`, `G = m1 b1 + m2 b2`.
- Fourier series `f(r) = Σ_G f_G e^{iG·r}`; Bloch mode `ψ = e^{ik·r} Σ_G c_G e^{iG·r}`.
- k-paths: square Γ→X→M→Γ, triangular Γ→M→K→Γ, rectangular Γ→X→S→Y→Γ (fractional coordinates in `Lattice.high_symmetry`).

## Polarisations (propagation in the plane, k_z = 0)

| | field | equation | eigenproblem |
|---|---|---|---|
| **TM** | `E = E_z(x,y) ẑ` | `−∇²E_z = (ω/c)² ε E_z` | generalised Hermitian, `A c = λ B c`, `A = diag|k+G|²`, `B = [ε_{G−G'}]` |
| **TE** | `H = H_z(x,y) ẑ` | `−∇·(ε⁻¹∇H_z) = (ω/c)² H_z` | standard Hermitian, `Σ (k+G)·(k+G') η_{G−G'} h_{G'} = λ h_G` |

`λ = (ω/c)²` and `a/λ_wave = √λ / 2π`. (Same TE/TM naming as MPB: TM has `E_z`, TE has `H_z`.)

## Basis

All `G` with `|G| ≤ N_h · min|b_i|` (circular cutoff, isotropic in k-space; `harmonics = N_h` in the API). `N_h = 6` gives 113 plane waves on the square lattice and 127 on the triangular one.

## Fourier coefficients

- **Analytic** for piecewise-constant profiles: disc `f·2J₁(|G|r)/(|G|r)`, axis-aligned rectangle `f·sinc(G_x w/2)·sinc(G_y h/2)`, times `e^{−iG·c}` for an offset. `f` is the filling fraction. The same expressions with `1/ε` give `η`.
- **FFT** for arbitrary maps: the permittivity is sampled with anti-aliasing on an `n×n` fractional grid (pixel *i* centred on `i/n`), then `fft2/N`. The pixel box filter attenuates harmonic `m` by `sinc(m/n)`; the default oversampling (4×) makes this negligible.

## The TE factorisation rule

In TE the product `ε⁻¹ ∇H_z` multiplies two functions that are discontinuous at an interface (`1/ε` and the normal component of `∇H_z`). Truncated Fourier multiplication of such a pair converges slowly with the Laurent rule. Two options are implemented:

- `inverse` (default): `η = [ε_{G−G'}]⁻¹`, the inverse of the permittivity Toeplitz matrix (Ho, Chan, Soukoulis 1990; Li 1996 inverse rule).
- `laurent`: `η_{G−G'}` = Fourier coefficients of `1/ε`.

`validation/REPORT.md` section 2 measures both against an exact multilayer: the inverse rule reaches 5e-5 at cutoff 16, the Laurent rule stays at 1.6e-2. For curved interfaces the inverse rule converges slowly (about N^-1/2 towards MPB, see the MPB section of the report), so TE agrees to about 1 % at default cutoffs. A sub-pixel-smoothed inverse-permittivity tensor built from the interface normal was implemented and measured: it converged more slowly, so it was removed.

## Gaps

- **Path gap**: `max_k ω_n < min_k ω_{n+1}` over the sampled high-symmetry path. A *candidate*.
- **Zone gap**: same over the irreducible Brillouin zone (grid plus the path). Finite sampling can only overestimate a gap.
- **Common (TE ∩ TM) gap**: intersection of the zone gaps of both polarisations; an in-plane (k_z = 0) complete gap of the 2D crystal. It says nothing about k_z ≠ 0, nor about finite-height devices.

Relative width: `Δω/ω_mid = (ω_hi − ω_lo) / ((ω_hi + ω_lo)/2)`.

## Fields

`PWE.field` evaluates `u(r) = Σ c_G e^{iG·r}` with an inverse FFT, multiplies by `e^{ik·r}`, and chooses the global phase `φ = ½ arg Σ ψ²` that maximises the real part. Degenerate modes are arbitrary orthonormal combinations. Shown: `Re ψ` and `|ψ|²`, each normalised to its maximum.

## Materials

`phot_materials` holds constant-index entries flagged `approximate` (indicative values, not validated optical data), with hooks for dispersive laws and diagonal permittivity tensors. The 2D PWE solver is lossless and isotropic, so it uses the real part of ε only.

## RCWA 1D (photonics-rcwa)

Conventions: period `Λ` along x, layers stacked along z (z increases from superstrate to substrate), grooves along y, `exp(−iωt)`, incidence in the xz plane, `k0 = 2π/λ`, `z' = k0 z`, Floquet orders `kx_n/k0 = n1 sinθ − nλ/Λ`.

| | unknowns | layer eigenproblem | `V` |
|---|---|---|---|
| TE | `U = E_y`, `V = dU/dz'` | `([ε] − Kx²) W = W q²` | `V1 = i W q` |
| TM (Li) | `U = H_y`, `V = E_x` | `[1/ε]⁻¹ (I − Kx [ε]⁻¹ Kx) W = W q²` | `V1 = [1/ε] W q` |

Derivation of TM: `dU/dz' = i D V`, `dV/dz' = i (I − Kx G Kx) U` with `D = [1/ε]⁻¹`, `G = [ε]⁻¹` (Li's inverse rule: `D_x = ε E_x` and `E_z = D_z/ε` are products of two functions discontinuous across the vertical walls whose product is continuous). `factorization="naive"` uses `D = [ε]`, `G = [1/ε]` and `"grcwa"` uses `D = [ε]`, `G = [ε]⁻¹` (what grcwa implements).

Assembly: each layer's modes are `U = W(f e^{iqz'} + b e^{−iq(z'−d')})`; matching `U` and `V` gives an interface scattering matrix; layers add `diag(e^{iqd'})` with `Im q ≥ 0`; matrices are chained with the Redheffer star product. A Wood anomaly (`q = 0`) is regularised with `|q| ≥ 10⁻⁹`. Internal fields solve all amplitudes together (forward amplitude at each layer top, backward at each bottom); the incident and substrate boundary data are set exactly to avoid amplifying round-off in evanescent orders.

Efficiencies: TE `|t_n|² Re(q_n)/Re(q_0)`; TM `Re(q_n/ε)` in place of `Re(q_n)`.

## Vectorial 3D PWE (phot_pwe3d)

Magnetic-field formulation on a transverse basis: `H = Σ h_{G,l} e_l(G) exp(i(k+G)·r)`, `e_l ⊥ k+G` real orthonormal, so `∇·H = 0` holds exactly. With `q_l(G) = (k+G) × e_l(G)` the problem is the Hermitian matrix `M = η_{G−G'} q_l(G)·q_l'(G')` with `η` the Toeplitz matrix of `1/ε` (inverse of the `ε` Toeplitz matrix by default). Sphere form factor `3(sin x − x cos x)/x³`, `x = |G|R`; the cutoff is spherical in `|G|`. Frequencies are `a/λ` with `a` the cubic lattice constant. Convergence for sharp spheres is slow; see `validation/REPORT_PWE3D.md`.

## Vectorial 2D RCWA (phot_rcwa.rcwa2d)

Same conventions; the lattice is any 2D lattice, `G = m1 b1 + m2 b2`, harmonics `|G| ≤ cutoff · 2π/√area`. With `u = (E_x, E_y)`, `h = η0 (H_x, H_y)`, `K_x, K_y = diag(k_t/k0)` and Laurent matrix `E = [ε]`, eliminating `E_z`, `H_z` (with `E_z = [ε]⁻¹ (K_y h_x − K_x h_y)`, the inverse rule for the normal component):

`u' = i A h`,  `h' = i B u`,  `A = [[K_x E⁻¹ K_y, I − K_x E⁻¹ K_x], [−(I − K_y E⁻¹ K_y), −K_y E⁻¹ K_x]]`,  `B = [[−K_x K_y, −(E − K_x²)], [E − K_y², K_y K_x]]`.

Modes: eigenvectors `W` of `A B` (eigenvalues `q²`), `V = A⁻¹ W q`. Interfaces and layers are assembled with the same scattering matrices as in 1D. Homogeneous layers use plane-wave modes directly (`W = I`) so that polarisation is not mixed by degenerate eigenvectors. Incident wave: `E_t = s ŝ + p cosθ (cosφ, sinφ)` with `ŝ = (−sinφ, cosφ)`. Per-order efficiency: `Re(E_x h_y* − E_y h_x*)` over the incident flux. The Fourier factorisation is Laurent for the tangential products (as grcwa); the normal-vector rules of Schuster and of Popov–Nevière, which accelerate convergence for curved interfaces, are not implemented.

## References

- Joannopoulos, Johnson, Winn, Meade, *Photonic Crystals: Molding the Flow of Light*, 2nd ed., Princeton (2008).
- K. M. Ho, C. T. Chan, C. M. Soukoulis, *Existence of a photonic gap in periodic dielectric structures*, Phys. Rev. Lett. 65, 3152 (1990).
- L. Li, *Use of Fourier series in the analysis of discontinuous periodic structures*, J. Opt. Soc. Am. A 13, 1870 (1996).
- S. G. Johnson, J. D. Joannopoulos, *Block-iterative frequency-domain methods for Maxwell's equations in a planewave basis*, Opt. Express 8, 173 (2001) (MPB).
- L. Li, *Formulation and comparison of two recursive matrix algorithms for modeling layered diffraction gratings*, J. Opt. Soc. Am. A 13, 1024 (1996).
- M. G. Moharam, E. B. Grann, D. A. Pommet, T. K. Gaylord, *Formulation for stable and efficient implementation of the rigorous coupled-wave analysis*, J. Opt. Soc. Am. A 12, 1068 (1995).
- R. C. Rumpf, *Improved formulation of scattering matrices for semi-analytical methods that is consistent with convention*, PIER B 35, 241 (2011).
