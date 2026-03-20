# LDSC Mathematical Notes for Population Genetics

This document explains how LDSC uses linear algebra, regression, and statistical genetics to estimate:

- SNP-heritability (`h2`)
- Stratified/partitioned heritability
- Genetic covariance (`rho_g`)
- Genetic correlation (`r_g`)

It is written to match the implementation in this repository (mainly `ldscore/ldscore.py`, `ldscore/regressions.py`, and `ldscore/sumstats.py`).

## 1) Objects and Shapes

Let:

- `n` = number of individuals in a reference panel
- `m` = number of SNPs used for LD-score estimation
- `X in R^(n x m)` = standardized genotype matrix
- `R = (1/n) X^T X in R^(m x m)` = sample SNP-SNP correlation matrix
- `r_jk` = entry `(j,k)` of `R`

Standardization at SNP `j` (implemented in genotype handling code) is conceptually:

$$
X_{ij} = \frac{G_{ij} - 2p_j}{\sqrt{2p_j(1-p_j)}}
$$

where `G_ij in {0,1,2}` is allele count and `p_j` is allele frequency.

## 2) LD Score as a Quadratic Quantity

For each SNP `j`, LD score is the local sum of squared correlations:

$$
l_j = \sum_{k \in window(j)} r_{jk}^2
$$

In this codebase, LD scores are computed in chunks/windows for memory efficiency (`ldscore/ldscore.py`).

With annotation matrix `A in R^(m x C)` (`C` categories), category-specific LD score is:

$$
l_{j,c} = \sum_k A_{k,c} r_{jk}^2
$$

This is a matrix-weighted quadratic accumulation and appears in code paths that multiply transformed correlation blocks against annotation blocks.

## 3) Why Linear Algebra Appears Everywhere

LDSC repeatedly uses these matrix operations:

- Correlations from block genotypes: `R_block = (1/n) A^T B`
- Elementwise square: `R_block^2`
- Annotation projection: `R_block^2 * A_block`
- Weighted least squares solves for coefficients and intercept
- Jackknife pseudo-values and covariance assembly

So, mathematically, the pipeline alternates between:

1. Building summary covariates from correlation structure (`l_j` or `l_jc`)
2. Regressing GWAS-derived responses onto those covariates
3. Converting slope estimates into population-genetic parameters

## 4) Heritability Regression (Single Trait)

### 4.1 Response and design

For SNP `j`:

- Response: `y_j = chi_j^2 = z_j^2`
- Predictor (unpartitioned): `x_j = (N_j / M) l_j`

Expected relationship:

$$
E[\chi_j^2] \approx a + \frac{N_j}{M} h_g^2 l_j
$$

- `h_g^2` is SNP-heritability
- `a` is intercept (captures inflation from confounding/structure/sample overlap effects depending on model)

In code (`ldscore/regressions.py`, class `Hsq`), intercept can be free or constrained.

### 4.2 Partitioned model

With `C` annotation categories and LD-score columns `l_{j,c}`:

$$
E[\chi_j^2] \approx a + N_j \sum_{c=1}^{C} \tau_c l_{j,c}
$$

Interpretation:

- `tau_c` = per-SNP contribution parameter for category `c`
- Category heritability is computed using counts/overlap summaries (`M_c`-based transforms in regression outputs)

### 4.3 Weighted regression objective

LDSC uses iterative reweighted least squares (IRWLS):

$$
\hat{\beta} = \arg\min_\beta (y - X\beta)^T W (y - X\beta)
$$

The code constructs weights as inverse-variance approximations using:

- heteroskedastic term from expected chi-square variance
- LD-based overcounting correction (`1 / w_ld`)

From implementation (`Hsq.weights`):

$$
w_j \propto \frac{1}{2(a + c l_j)^2} \cdot \frac{1}{w\_ld,j}, \quad c = \frac{N_j h_g^2}{M}
$$

(with clipping/guards to keep terms numerically stable).

## 5) Genetic Covariance and Correlation (Two Traits)

For two studies with z-scores `z_1j, z_2j`:

- Response: `y_j = z_{1j} z_{2j}`
- Predictor: `x_j = (sqrt(N_1j N_2j)/M) l_j`

Model:

$$
E[z_{1j} z_{2j}] \approx a_{12} + \frac{\sqrt{N_{1j}N_{2j}}}{M} \rho_g l_j
$$

where:

- `rho_g` is genetic covariance
- `a_12` is covariance intercept

Implemented by `Gencov` in `ldscore/regressions.py`.

Then genetic correlation is:

$$
r_g = \frac{\rho_g}{\sqrt{h_1^2 h_2^2}}
$$

implemented by `RG` with jackknife-based SE.

## 6) Block Jackknife for Uncertainty

LDSC does not rely on naive OLS SE due to LD dependence and heteroskedasticity.
It uses block jackknife:

1. Partition SNPs into blocks
2. Refit leaving one block out each time
3. Build pseudo-values
4. Estimate variance/covariance from delete-one estimates

This is implemented in `ldscore/jackknife.py` and used through `IRWLS` wrappers.

## 7) Population-Genetics Interpretation

How this maps to population genetics:

- LD structure (`r_jk`) summarizes historical recombination and drift patterns in the reference population.
- Polygenicity implies SNPs tagging more neighbors (higher `l_j`) capture more trait signal on average.
- The slope in LD-score regression translates that tagging pattern into heritability/covariance estimates.
- Intercepts absorb residual inflation not explained by polygenic signal tagged by LD.
- Annotation-stratified models ask whether specific genomic categories carry disproportionate per-SNP contribution.

In short, LDSC turns population LD geometry into estimable trait architecture parameters via weighted linear models.

## 8) Practical Mapping to This Repository

- LD-score computation and chunked matrix products: `ldscore/ldscore.py`
- Heritability / covariance / rg estimators and weights: `ldscore/regressions.py`
- Input parsing, merging, and analysis orchestration: `ldscore/sumstats.py`
- CLI entry points and argument wiring: `ldsc.py`, `munge_sumstats.py`

## 9) Common Mathematical Pitfalls

- Ill-conditioned LD-score design matrix in partitioned models can destabilize inversion.
- Very small SNP count after merges/filters inflates uncertainty and can bias interpretation.
- Out-of-bounds `r_g` often indicates weak/near-zero `h2` signal or intercept constraints mismatch.
- Liability conversion requires sensible prevalence values (`0 < P,K < 1`).

## 10) Minimal Equation Summary

Single trait:

$$
\chi_j^2 = a + \frac{N_j}{M} h_g^2 l_j + \epsilon_j
$$

Partitioned:

$$
\chi_j^2 = a + N_j \sum_c \tau_c l_{j,c} + \epsilon_j
$$

Cross-trait:

$$
z_{1j} z_{2j} = a_{12} + \frac{\sqrt{N_{1j}N_{2j}}}{M} \rho_g l_j + \epsilon_j
$$

Correlation:

$$
r_g = \frac{\rho_g}{\sqrt{h_1^2 h_2^2}}
$$

These are the core mathematical models implemented by LDSC in this codebase.
