# LDSC Program Walkthrough

This README explains how the LDSC program works without using flowcharts.

The goal is to help you understand:

1. what goes into the program
2. what each stage computes
3. which formulas define the key variables
4. how those variables are used to estimate heritability and genetic correlation
5. how the math is represented computationally in the code

This explanation is written for someone with a small background in statistics and mathematics.

## What LDSC Is Trying To Do

LDSC stands for LD Score Regression.

It uses GWAS summary statistics and linkage disequilibrium information from a reference panel to estimate:

1. SNP heritability
2. partitioned heritability across annotations
3. genetic covariance between two traits
4. genetic correlation between two traits

The key idea is simple:

1. a SNP in a high-LD region tags many nearby variants
2. if a trait is polygenic, such SNPs tend to show larger test statistics on average
3. therefore, the expected GWAS signal grows with LD Score
4. the slope of that relationship contains heritability information

For two traits, the same logic is applied to the product of their z-scores, which gives shared genetic signal.

## The Inputs

LDSC uses three kinds of input.

### 1. GWAS Summary Statistics

These are the association results from a GWAS.

Important fields are:

1. SNP identifier
2. p-value or z-score
3. sample size N
4. effect allele and other allele
5. sometimes INFO and allele frequency

After cleaning, LDSC mainly works with:

1. `SNP`
2. `Z`
3. `N`
4. `A1`
5. `A2`

### 2. Reference Genotypes

These are used to estimate LD, not to estimate SNP effects.

You can imagine the genotype data as a matrix:

$$
X =
\begin{bmatrix}
x_{11} & x_{12} & \cdots & x_{1M} \\
x_{21} & x_{22} & \cdots & x_{2M} \\
\vdots & \vdots & \ddots & \vdots \\
x_{n1} & x_{n2} & \cdots & x_{nM}
\end{bmatrix}
$$

Rows are individuals and columns are SNPs.

The code standardizes each SNP column to mean 0 and variance 1 before computing correlations.

### 3. Optional Annotation Matrix

For partitioned heritability, the program uses annotations that mark which SNPs belong to which category.

This can be written as:

$$
A =
\begin{bmatrix}
a_{11} & a_{12} & \cdots & a_{1C} \\
a_{21} & a_{22} & \cdots & a_{2C} \\
\vdots & \vdots & \ddots & \vdots \\
a_{M1} & a_{M2} & \cdots & a_{MC}
\end{bmatrix}
$$

where $a_{kc}$ describes whether SNP $k$ belongs to annotation $c$.

## Stage 1: Clean the Summary Statistics

This is handled by `munge_sumstats.py`.

The purpose of this stage is to create a standardized, reliable summary-statistics file.

It does the following:

1. reads the raw GWAS table
2. detects which columns represent SNP, p-value, effect, N, alleles, INFO, and FRQ
3. removes rows with missing values
4. filters out bad p-values
5. filters low INFO and low MAF variants
6. removes invalid or strand-ambiguous SNPs
7. determines sample size N
8. converts p-values into z-score magnitude
9. restores the sign of the z-score using the signed effect direction
10. aligns alleles if two studies need to be compared

### Formula: p-value to z-score magnitude

The code uses:

$$
|Z| = \sqrt{\chi^2_{1,\mathrm{isf}}(p)}
$$

Then it assigns the sign using the effect direction.

### Pseudocode

```text
read raw GWAS summary statistics
rename columns into LDSC standard names
drop rows with missing required values
filter out rows with bad p-values, low INFO, low MAF, invalid alleles
determine sample size N
compute absolute Z from p-value
use effect direction to assign the sign of Z
save a clean table with SNP, Z, N, A1, A2
```

## Stage 2: Compute LD Scores

This is the job of the LD-score part of the program.

The program takes standardized genotype columns and computes local SNP-to-SNP correlations.

### Correlation between SNP j and SNP k

If $X_j$ and $X_k$ are normalized genotype columns, then the sample correlation is approximately:

$$
r_{jk} = \frac{1}{n} X_j^T X_k
$$

### Unbiased squared-correlation estimate

The implementation does not use raw $r^2$ directly. It corrects it as:

$$
\widehat{r^2}_{jk,\mathrm{unbiased}} = r_{jk}^2 - \frac{1-r_{jk}^2}{n-2}
$$

### LD Score for SNP j

Within a local genomic window, the LD Score is:

$$
\ell_j = \sum_{k \in \mathrm{window}(j)} \widehat{r^2}_{jk,\mathrm{unbiased}}
$$

If there are annotations, the category-specific LD Score is:

$$
\ell_{j,c} = \sum_{k \in \mathrm{window}(j)} a_{kc} \widehat{r^2}_{jk,\mathrm{unbiased}}
$$

### Interpretation

If $\ell_j$ is large, SNP $j$ tags many nearby SNPs and therefore can tag more polygenic signal.

### Pseudocode

```text
for each SNP j:
    identify nearby SNPs k inside the LD window
    for each nearby SNP k:
        compute correlation r_jk
        compute unbiased squared correlation
    LD_score[j] = sum of unbiased squared correlations

if annotations exist:
    for each category c:
        LD_score_category[j, c] = sum of annotation[k, c] * unbiased squared correlation
```

## Stage 3: Merge Summary Statistics and LD Information

Once the program has clean summary statistics and LD Scores, it merges them by SNP.

After that, each SNP row contains the quantities needed for regression, such as:

1. SNP ID
2. Z-score
3. N
4. LD Score
5. optional annotation-specific LD Scores
6. regression-weight LD Score

This merged table is the real input to the statistical model.

### Pseudocode

```text
read clean summary statistics
read reference LD Scores
read regression-weight LD Scores
merge all tables by SNP
drop SNPs that are missing from any required input
```

## Stage 4: Heritability Regression

This is the core step for one trait.

### Response variable

For SNP $j$:

$$
y_j = Z_j^2 = \chi_j^2
$$

### Predictor variable

In the simplest case with one LD Score column:

$$
x_j = \frac{N_j}{M} \ell_j
$$

where:

1. $N_j$ is sample size at SNP $j$
2. $M$ is the number of SNPs used in the LD model
3. $\ell_j$ is the LD Score

### Regression equation

The main LDSC equation is:

$$
E[Z_j^2] \approx \alpha + \frac{N_j h_g^2}{M} \ell_j
$$

For partitioned heritability:

$$
E[Z_j^2] \approx \alpha + \frac{N_j}{M} \sum_c \tau_c \ell_{j,c}
$$

### Meaning of the terms

1. $\alpha$ is the intercept
2. $h_g^2$ is SNP heritability in the simple one-score case
3. $\tau_c$ is the contribution coefficient for annotation $c$

### Why the intercept matters

If signal is due to polygenicity, it should increase with LD Score.

If inflation is caused by confounding, some of that inflation appears as a baseline shift that does not scale with LD Score. The intercept tries to capture that shift.

## A Useful Geometric Picture

The heritability regression can be viewed as a projection problem.

The response vector is:

$$
y =
\begin{bmatrix}
Z_1^2 \\
Z_2^2 \\
\vdots \\
Z_m^2
\end{bmatrix}
$$

and the design matrix in the simple case is:

$$
X =
\begin{bmatrix}
\ell_1 & 1 \\
\ell_2 & 1 \\
\vdots & \vdots \\
\ell_m & 1
\end{bmatrix}
$$

Regression finds a fitted vector $\hat y$ that lies in the span of the columns of $X$ and is as close as possible to $y$.

In other words, the method projects the observed GWAS signal vector onto the space explained by LD Score and the intercept.

An intuitive picture is:

```text
                 y
                /
               /
              /
             /   residual = y - y_hat
            /
           /.
          / .
         /  .
        /   .
       /    .
      /     .
     /      .
    /_______._ _ _ _ _ _ span(X)
           y_hat
```

With weights, the same idea still holds, but some SNPs count more than others.

The weighted least-squares formula is:

$$
\hat\beta = (X^T W X)^{-1} X^T W y
$$

where $W$ is a diagonal matrix of weights.

### Pseudocode

```text
y = Z squared
X = [scaled LD Score, intercept]
initialize weights
repeat:
    fit weighted least squares
    update weights from current parameter estimates
final fit gives slope and intercept
```

## Stage 5: Convert Coefficients into Heritability Quantities

In the partitioned model, the coefficient for each annotation is converted into per-category heritability.

If $M_c$ is the number of SNPs in category $c$, then:

$$
h_c^2 = M_c \tau_c
$$

Total heritability is:

$$
h_g^2 = \sum_c h_c^2
$$

The proportion of heritability in category $c$ is:

$$
\mathrm{Prop}_c = \frac{h_c^2}{h_g^2}
$$

The enrichment of category $c$ is:

$$
\mathrm{Enrichment}_c = \frac{h_c^2 / M_c}{h_g^2 / M}
$$

### Interpretation

If a category contains 5 percent of SNPs but explains 20 percent of heritability, its enrichment is 4.

### Pseudocode

```text
for each annotation c:
    h2_category[c] = M_category[c] * tau[c]

total_h2 = sum over categories of h2_category[c]

for each annotation c:
    prop_h2[c] = h2_category[c] / total_h2
    enrichment[c] = (h2_category[c] / M_category[c]) / (total_h2 / M_total)
```

## Stage 6: Cross-Trait Genetic Covariance

For two traits, LDSC changes the response variable.

### Response variable

For SNP $j$:

$$
y_j = Z_{1j} Z_{2j}
$$

If SNP effects tend to point in the same direction for both traits, this product tends to be positive.

### Predictor variable

$$
x_j = \frac{\sqrt{N_{1j}N_{2j}}}{M} \ell_j
$$

### Regression equation

$$
E[Z_{1j} Z_{2j}] \approx \alpha_{12} + \frac{\sqrt{N_{1j}N_{2j}}}{M} \rho_g \ell_j
$$

For partitioned covariance:

$$
E[Z_{1j} Z_{2j}] \approx \alpha_{12} + \frac{\sqrt{N_{1j}N_{2j}}}{M} \sum_c \rho_c \ell_{j,c}
$$

### Meaning of the terms

1. $\rho_g$ is genetic covariance
2. $\alpha_{12}$ is the cross-trait intercept

### Pseudocode

```text
for each SNP j:
    y[j] = Z1[j] * Z2[j]
    x[j] = sqrt(N1[j] * N2[j]) * LD_score[j] / M

fit weighted regression of y on x and intercept
extract slope as genetic covariance estimate
```

## Stage 7: Genetic Correlation

The program does not estimate genetic correlation directly in a single regression.

Instead it does the following:

1. estimate heritability for trait 1
2. estimate heritability for trait 2
3. estimate genetic covariance between them
4. standardize covariance by the two heritabilities

### Formula

$$
r_g = \frac{\rho_g}{\sqrt{h_1^2 h_2^2}}
$$

### Interpretation

1. $\rho_g$ is shared genetic signal on an absolute scale
2. $r_g$ rescales that signal so it becomes comparable across traits
3. therefore $r_g$ is a standardized measure of shared genetic architecture

### Pseudocode

```text
h2_trait1 = LDSC(trait1)
h2_trait2 = LDSC(trait2)
rho_g = cross_trait_LDSC(trait1, trait2)
rg = rho_g / sqrt(h2_trait1 * h2_trait2)
```

## Stage 8: Why the Program Uses Weights

LDSC does not weight every SNP equally.

This matters because SNPs in high-LD regions are more redundant and their test statistics have larger variance.

### Heritability weights

The implementation uses weights proportional to the inverse of an approximate conditional variance:

$$
w_j \propto \frac{1}{\ell_j^{\mathrm{weight}} \; 2\left(\alpha + \frac{N_j h_g^2}{M} \ell_j\right)^2}
$$

### Cross-trait weights

The code defines:

$$
a_j = \alpha_1 + \frac{N_{1j} h_1^2}{M} \ell_j
$$

$$
b_j = \alpha_2 + \frac{N_{2j} h_2^2}{M} \ell_j
$$

$$
c_j = \alpha_{12} + \frac{\sqrt{N_{1j}N_{2j}} \rho_g}{M} \ell_j
$$

and then uses weights proportional to:

$$
w_j \propto \frac{1}{\ell_j^{\mathrm{weight}} (a_j b_j + c_j^2)}
$$

### Interpretation

If a SNP is expected to be noisier or more redundant, it gets less influence in the fit.

## Stage 9: Standard Errors from the Block Jackknife

LDSC estimates uncertainty using a block jackknife.

It:

1. divides SNPs into blocks
2. removes one block at a time
3. refits the model each time
4. measures how much the estimates change
5. converts that variability into standard errors

### Pseudocode

```text
split SNPs into B blocks
for each block b:
    remove block b
    refit the regression
    store the delete-one-block estimate

combine delete values into a jackknife variance and standard error
```

## How the Results Are Used Afterward

After the regression, the quantities are interpreted as follows:

1. total $h_g^2$ estimates how much phenotypic variation is tagged by SNPs
2. partitioned heritability identifies annotations that explain more heritability than expected
3. the intercept helps separate confounding from real polygenic signal
4. $\rho_g$ measures absolute shared genetic signal between two traits
5. $r_g$ measures standardized similarity of their genetic architectures

## One Complete Computational Recipe

```text
input:
    GWAS summary statistics
    reference genotypes
    optional annotations

step 1:
    clean summary statistics
    compute signed Z scores

step 2:
    standardize reference genotypes
    compute local SNP correlations
    compute LD Scores

step 3:
    merge Z, N, LD Scores, and regression weights by SNP

step 4:
    fit weighted regression:
        Z squared on LD Score for heritability
        Z1 times Z2 on LD Score for covariance

step 5:
    convert slopes to:
        total heritability
        category-specific heritability
        enrichment
        genetic covariance
        genetic correlation

step 6:
    compute standard errors with the block jackknife
```

## Three Equations To Remember

If you only remember three equations, remember these:

$$
\ell_j = \sum_k \widehat{r^2}_{jk,\mathrm{unbiased}}
$$

$$
E[Z_j^2] \approx \alpha + \frac{N_j h_g^2}{M} \ell_j
$$

$$
r_g = \frac{\rho_g}{\sqrt{h_1^2 h_2^2}}
$$

These capture the main logic of the program.