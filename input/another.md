I’m mapping the program structure first so I can explain the analysis flow from paper to implementation instead of dumping disconnected file summaries.

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program)

Read memory

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/README.md)

I’ve confirmed this is the original LDSC implementation and the README aligns it with three analysis modes: SNP heritability, genetic correlation, and partitioned heritability. Next I’m reading the main driver and the core regression modules to reconstruct the exact equations and where each is implemented.

Created 5 todos

I’m pulling the entrypoint and statistical core in parallel so I can tie command-line options to the math they trigger.

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/ldsc.py#1-1), lines 1 to 340

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/ldscore/regressions.py#1-1), lines 1 to 420

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/ldscore/sumstats.py#1-1), lines 1 to 420

I have the main workflow: input parsing happens in sumstats.py, while the actual estimators live in regressions.py. I’m reading the genetic covariance/correlation classes now, since that is where the paper’s cross-trait equations should appear in code form.

Searched for regex `class Gencov|class RG|def summary|def weights|cross-trait|genetic correlation` (`**/ldsc_program/ldscore/regressions.py`), 11 results

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/ldscore/regressions.py#421-421), lines 421 to 744

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/ldscore/sumstats.py#421-421), lines 421 to 582

I’ve got the regression layer: heritability is a weighted regression of chi-square on LD Score, and genetic correlation is built from separate heritability fits plus a cross-trait regression of z1*z2 on LD Score. I’m reading the LD-score computation and the summary-stat munging code next so I can explain the full analysis pipeline end to end.

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/ldscore/ldscore.py#1-1), lines 1 to 360

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/munge_sumstats.py#1-1), lines 1 to 360

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/ldscore/parse.py)

I have the estimator internals. I’m checking the CLI options and the weighting/jackknife implementation now so I can explain not just the formulas, but how the program operationalizes them in practice.

Searched for regex `--h2|--rg|--ref-ld|--w-ld|--intercept-h2|--intercept-gencov|--two-step|n-blocks` (`**/ldsc_program/ldsc.py`), 39 results

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/ldscore/irwls.py)

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/ldscore/jackknife.py#1-1), lines 1 to 260

I have enough of the estimation machinery. I’m pulling the command-line definitions for the three main analysis modes so I can translate the code into a usable conceptual workflow for you.

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/ldsc.py#470-470), lines 470 to 661

I’m filling in the preprocessing step now, because the regression math only makes sense once you know how LDSC constructs the cleaned Z, N, and allele-aligned SNP set that actually enters the model.

Searched for regex `def p_to_z|def parse_flag_cnames|def process_n|def allele_merge|def check_median|to_csv|sumstats.gz|signed-sumstats` (`**/ldsc_program/munge_sumstats.py`), 9 results

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/munge_sumstats.py#360-360), lines 360 to 746

Searched for regex `def nextSNPs|def __l2_unbiased__|ldScoreVarBlocks|r\^2|unbiased` (`**/ldsc_program/ldscore/ldscore.py`), 5 results

I’ve confirmed the summary-stat munging path: it standardizes columns, filters poor SNPs, converts P to Z, orients Z by effect allele, and optionally enforces allele matching across studies. I’m grabbing the genotype normalization step now so I can explain exactly what the LD Score itself is in this implementation.

Read [](file:///home/samman/Documents/Data_analysis_Reading/LDSC/ldsc_program/ldscore/ldscore.py#360-360), lines 360 to 416

I’ve finished the code reading that matters for the math. I’m collecting exact anchor points in the source so the explanation can point you straight to the functions that implement each equation.

Searched for regex `def estimate_h2|def estimate_rg|def cell_type_specific|def _read_ld_sumstats|def _rg` (`**/ldsc_program/ldscore/sumstats.py`), 5 results

Searched for regex `def munge_sumstats|def parse_dat|def process_n|def p_to_z|def allele_merge` (`**/ldsc_program/munge_sumstats.py`), 5 results

Searched for regex `def ldScoreVarBlocks|def __l2_unbiased__|def nextSNPs|def getBlockLefts` (`**/ldsc_program/ldscore/ldscore.py`), 4 results

I’m adding the estimator line anchors from the regression module, then I can give you a concise map from files to equations and interpretation.

Searched for regex `class Hsq|class Gencov|class RG|def weights|def summary` (`**/ldsc_program/ldscore/regressions.py`), 8 results

Completed: *Read core regression code* (2/5)

I read the core implementation files that actually define the LDSC analysis:

1. ldsc.py
2. munge_sumstats.py
3. sumstats.py
4. regressions.py
5. ldscore.py
6. parse.py
7. irwls.py
8. ldsc_program/ldscore/jackknife.py

The short version is:

This program is not testing SNP associations. It assumes you already have GWAS summary statistics, then uses LD information from a reference panel to infer:

1. SNP heritability
2. Genetic covariance and genetic correlation between traits
3. Partitioned heritability across annotations
4. Cell-type specific enrichment

**What The Program Does**
There are three main analysis branches in the code.

1. LD Score computation
Source: ldscore.py

This computes LD Scores from reference genotypes. These LD Scores become predictors in later regressions.

2. Heritability and partitioned heritability
Source: sumstats.py and regressions.py

This regresses GWAS chi-square statistics on LD Scores.

3. Genetic correlation
Source: sumstats.py, sumstats.py, regressions.py, regressions.py

This regresses the product of two studies’ z-scores on LD Scores, then rescales by the two heritability estimates to get genetic correlation.

**End-To-End Workflow**
The code’s analysis pipeline is:

1. Clean and standardize GWAS summary statistics
Source: munge_sumstats.py

It:
1. recognizes column names
2. filters bad SNPs
3. removes strand-ambiguous or invalid alleles
4. filters low INFO and low MAF
5. infers or checks sample size
6. converts p-values into unsigned z magnitude
7. restores sign using the signed effect column
8. writes a standardized .sumstats file with SNP, N, Z, A1, A2

Key functions:
1. munge_sumstats.py
2. munge_sumstats.py
3. munge_sumstats.py
4. munge_sumstats.py

2. Read LD Scores and merge with summary statistics
Source: sumstats.py

This is the staging layer. It loads:
1. reference LD Scores
2. regression-weight LD Scores
3. annotation counts M
4. summary stats

Then it merges everything by SNP.

3. Fit the regression model
Source: regressions.py

All analyses inherit from one regression framework:
1. weighted least squares
2. iterative reweighting
3. block jackknife for standard errors

4. Print interpretable results
The output includes:
1. total heritability or covariance
2. intercept
3. ratio statistic
4. per-category enrichment if partitioned
5. genetic correlation if two traits are analyzed

**Core Equations**
These are the main equations the code is implementing.

1. LD Score
For SNP $j$, the LD Score is the sum of LD with nearby SNPs:

$$
\ell_j = \sum_k r_{jk}^2
$$

For annotation-stratified LD Score regression, the annotation-specific LD Score is:

$$
\ell_{j,c} = \sum_k a_{kc} r_{jk}^2
$$

where $a_{kc}$ indicates whether SNP $k$ belongs to annotation $c$.

In this implementation, the LD score uses an unbiased estimate of $r^2$:
Source: ldscore.py

$$
\widehat{r^2}_{jk,\mathrm{unbiased}}
=
\widehat{r^2}_{jk}
-
\frac{1-\widehat{r^2}_{jk}}{N-2}
$$

and then sums that within the chosen LD window.

2. Single-trait LDSC for SNP heritability
Implemented in regressions.py

The main regression is:

$$
E[\chi_j^2]
\approx
\alpha
+
\frac{N_j}{M}
\sum_c \tau_c \ell_{j,c}
$$

In the simplest one-annotation case, this becomes:

$$
E[\chi_j^2]
\approx
\alpha
+
\frac{N_j h_g^2}{M}\ell_j
$$

Interpretation:
1. $\chi_j^2 = Z_j^2$
2. $\alpha$ is the intercept, ideally near 1
3. $h_g^2$ is SNP heritability
4. $\tau_c$ is the per-annotation contribution coefficient

In the code, the slope is converted into heritability by multiplying by annotation SNP counts:
Source: regressions.py

$$
h_c^2 = M_c \tau_c
$$

and total heritability is:

$$
h_g^2 = \sum_c h_c^2
$$

3. Partitioned heritability enrichment
Also in regressions.py

The code computes:

$$
\mathrm{Prop}_c = \frac{h_c^2}{h_g^2}
$$

and enrichment:

$$
\mathrm{Enrichment}_c
=
\frac{h_c^2 / M_c}{h_g^2 / M}
$$

So enrichment asks whether an annotation explains more heritability than expected from its SNP count.

4. Cross-trait LDSC for genetic covariance
Implemented in regressions.py

The response is not $\chi^2$, but the product of z-scores:

$$
y_j = z_{1j} z_{2j}
$$

The regression model is:

$$
E[z_{1j} z_{2j}]
\approx
\alpha_{12}
+
\frac{\sqrt{N_{1j}N_{2j}}}{M}
\sum_c \rho_c \ell_{j,c}
$$

In the single-annotation case:

$$
E[z_{1j} z_{2j}]
\approx
\alpha_{12}
+
\frac{\sqrt{N_{1j}N_{2j}} \rho_g}{M}\ell_j
$$

Interpretation:
1. $\rho_g$ is genetic covariance
2. $\alpha_{12}$ is the cross-trait intercept
3. the intercept absorbs sample overlap and correlated confounding

5. Genetic correlation
Implemented in regressions.py

After estimating $h_1^2$, $h_2^2$, and $\rho_g$, the code computes:

$$
r_g = \frac{\rho_g}{\sqrt{h_1^2 h_2^2}}
$$

That is the quantity reported as genetic correlation.

**The Weighting Equations**
The program does not use ordinary least squares. It uses iterative reweighted least squares.
Source: irwls.py

1. Heritability weights
Source: regressions.py

The code uses weights proportional to the inverse conditional variance:

$$
w_j
\propto
\frac{1}{w^{LD}_j \, 2\left(\alpha + \frac{N_j h_g^2}{M}\ell_j\right)^2}
$$

where $w^{LD}_j$ is the regression-weight LD Score.

The idea is:
1. SNPs with larger LD Scores have more overcounting
2. SNPs with larger expected test-statistic variance should get less weight

2. Cross-trait weights
Source: regressions.py

The code defines:

$$
a_j = \alpha_1 + \frac{N_{1j} h_1^2}{M}\ell_j
$$

$$
b_j = \alpha_2 + \frac{N_{2j} h_2^2}{M}\ell_j
$$

$$
c_j = \alpha_{12} + \frac{\sqrt{N_{1j}N_{2j}} \rho_g}{M}\ell_j
$$

and then uses:

$$
w_j \propto \frac{1}{w^{LD}_j (a_j b_j + c_j^2)}
$$

This is the practical implementation of the variance model for $z_{1j}z_{2j}$.

**How LD Scores Are Computed In This Code**
Source: ldscore.py and ldscore.py

The genotype matrix is:
1. read from PLINK bed files
2. mean-centered
3. standardized to variance 1
4. correlated within a local genomic window

Then the program sums unbiased $r^2$ values across SNPs in the window. If annotations are present, it sums annotation-weighted $r^2$.

So the analysis is fundamentally:

1. reference panel gives LD structure
2. GWAS summary stats give association strength
3. regression of association strength on LD estimates polygenic signal

**How Genetic Correlation Is Actually Built In The Code**
This is the most important conceptual point.

The RG class in regressions.py does not estimate genetic correlation directly in one step.

It does three fits:

1. Fit heritability for trait 1
2. Fit heritability for trait 2
3. Fit cross-trait genetic covariance

Then it combines them as:

$$
r_g = \frac{\rho_g}{\sqrt{h_1^2 h_2^2}}
$$

That is exactly how the paper’s concept is turned into code.

**What The Intercepts Mean**
This program pays a lot of attention to intercepts.

1. Single-trait intercept
Near 1 under the null. Larger than 1 suggests confounding, stratification, cryptic relatedness, or other inflation not explained by polygenicity.

2. Cross-trait intercept
Near 0 when there is no sample-overlap-induced covariance or correlated confounding. Nonzero values can reflect overlap between studies.

This is why LDSC became useful: it separates signal that scales with LD Score from inflation that does not.

**What Cell-Type Specific Analysis Is Doing**
Source: sumstats.py

This mode adds one cell-type-specific annotation at a time on top of a baseline annotation model, then tests whether that added annotation has a nonzero coefficient.

So it is not a separate method. It is a repeated partitioned heritability regression with an expanded design matrix.

**What To Focus On If You Want To Understand The Method Fast**
Read these in this order:

1. munge_sumstats.py
2. sumstats.py
3. regressions.py
4. regressions.py
5. regressions.py
6. ldscore.py

That gives you:
1. how inputs are cleaned
2. how the regression is assembled
3. how h2 is estimated
4. how cross-trait covariance is estimated
5. how rg is computed
6. how LD Scores are defined

**Bottom Line**
The mathematical idea of the program is:

1. SNPs in higher LD tag more causal variants
2. therefore they tend to have larger GWAS test statistics under polygenicity
3. the slope of test statistics versus LD Score estimates heritability
4. the slope of cross-trait z-score products versus LD Score estimates genetic covariance
5. standardizing covariance by the two heritabilities gives genetic correlation

So the core equations you should remember are:

$$
E[\chi_j^2] \approx \alpha + \frac{N_j}{M}\sum_c \tau_c \ell_{j,c}
$$

$$
E[z_{1j}z_{2j}] \approx \alpha_{12} + \frac{\sqrt{N_{1j}N_{2j}}}{M}\sum_c \rho_c \ell_{j,c}
$$

$$
r_g = \frac{\rho_g}{\sqrt{h_1^2 h_2^2}}
$$

If you want, the next useful step is one of these:

1. I can walk through one concrete LDSC command from this repo and explain every argument.
2. I can explain the paper and the code side by side, equation by equation.
3. I can trace a real example through the test files so you see input, regression, and output together.