Yes — that formula is **correct**, and it’s the standard way to scale genomic inflation (λ) to a study with 1000 cases and 1000 controls (λ₁₀₀₀).

What you wrote:
$$
\lambda_{1000} = 1 + (\lambda - 1)\cdot \frac{\left(\frac{1}{1000} + \frac{1}{1000}\right)}{\left(\frac{1}{N_{\text{cases}}} + \frac{1}{N_{\text{controls}}}\right)}
$$

This matches the accepted definition used in GWAS QC.

---

### Why this works (quick intuition)

* The genomic inflation factor $\lambda$ scales with **sample size**.
* Larger studies naturally inflate test statistics even without confounding.
* So we normalize λ to a standard design (1000/1000) to make studies comparable.

---

### Simplified form

Since:
$$
\frac{1}{1000} + \frac{1}{1000} = \frac{2}{1000} = \frac{1}{500}
$$

You can rewrite it as:
$$
\lambda_{1000} = 1 + (\lambda - 1)\cdot \frac{1/500}{\left(\frac{1}{N_{\text{cases}}} + \frac{1}{N_{\text{controls}}}\right)}
$$

---

### Practical note $important$

* Use this **only for case–control GWAS**.
* For quantitative traits, a different scaling (based on total N) is typically used.
* If your case/control ratio is very imbalanced, interpretation becomes less stable.

---

If you want, I can give you a small R function to compute λ₁₀₀₀ directly from your GWAS summary stats.
