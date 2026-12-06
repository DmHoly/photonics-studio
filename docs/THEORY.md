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

## References

- Joannopoulos, Johnson, Winn, Meade, *Photonic Crystals: Molding the Flow of Light*, 2nd ed., Princeton (2008).
- K. M. Ho, C. T. Chan, C. M. Soukoulis, *Existence of a photonic gap in periodic dielectric structures*, Phys. Rev. Lett. 65, 3152 (1990).
- L. Li, *Use of Fourier series in the analysis of discontinuous periodic structures*, J. Opt. Soc. Am. A 13, 1870 (1996).
- S. G. Johnson, J. D. Joannopoulos, *Block-iterative frequency-domain methods for Maxwell's equations in a planewave basis*, Opt. Express 8, 173 (2001) (MPB).
