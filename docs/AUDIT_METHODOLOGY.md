> Historical engine 1.0.0 methodology. For current runs use [the corrected methodology](CORRECTED_AUDIT_METHODOLOGY.md).

# Audit methodology

## Interpretation

Every finding has an ID, module, status, sample size, evidence, decision reference, method, limitations and next investigation. The parent report binds those findings to input hashes and configuration. A flag is a screening result. A pass indicates that the configured screen did not trigger or that a descriptive calculation met its prerequisites. Inconclusive includes limited evidence and descriptive comparisons with no acceptance rule. Missing inputs produce not tested. Unselected modules are outside the run and appear as untested in the interface. The outcome count is never a score.

The current dataset supplies the evaluation population. Unless specified, n counts current rows. Missing labels, predictions and groups are excluded from the relevant pairs. This can bias estimates. Compare eligible n with the original count. Independent observations and comparable sampling frames are assumptions to review before interpreting intervals and p-values. No adjustment covers trying multiple configurations after viewing results. Preserve a separate confirmation sample.

## Data quality

The parser treats empty or whitespace-only text as absent. It recognizes wholly numeric columns except leading-zero identifiers. Mixed fields retain strings. Configure type and domain rules for known invalid values. Numeric bounds are inclusive. Datetime rules use UTC parsing. Allowed values are compared as string labels. Nulls are tested separately. Text categories are screened by trimming and case folding. Joint missingness patterns show the ten most common combinations. Distributions show 16 equal-width numeric bins when there are over 12 distinct values, otherwise the top 12 levels.

Defaults flag over 5% missing, mode share at least 99%, text distinct counts over 90% of rows, a single class or smallest class below 10%, and observed numeric values beyond the quartiles by more than 1.5 IQR for positive IQR. Binary codes, skewed tails and sampling design can produce valid extremes. Exact duplicates count additional complete row representations including repeated null positions. Near matches count additional collisions after two-decimal rounding and text normalization, subtracting exact repeats. This is a narrow screen that can miss fuzzy matches.

## Leakage and methodology

Exact overlap uses complete feature tuples. Entity checks require a selected split ID. Temporal checks compare each observed evaluation time to the latest training time in UTC. Prefer ISO 8601 timestamps. Random splitting with a declared time or entity structure and fitting preprocessing before splitting require review. Declarations cannot prove pipeline behavior.

With at least 20 varying complete pairs, absolute Pearson correlation covers numeric regression and binary numeric targets. Normalized mutual information covers low-cardinality classification when feature distinct count is at most a quarter of n and target cardinality at most 30. The default screen is 0.98. A target copy can trigger this screen, as can a legitimate predictor. Trace every flagged feature to the operational prediction time. Nonlinear, multivariate and indirect leakage can escape detection.

## Evaluation

Accuracy is the fraction of correct labels. Precision divides true positives by predicted positives, recall by actual positives. F1 is their harmonic mean. Undefined class terms contribute zero. Micro pools counts, macro weights classes equally and weighted averaging uses true support. Rows in the confusion matrix represent observed labels. The class universe is the observed and predicted union, capped at 30. Accuracy includes a Wilson 95% interval. Fewer than 20 pairs or constant ground truth limits interpretation.

Binary scores require an explicit positive class and both outcomes. For full vectors supply a class-to-column map covering observed labels, finite entries in [0,1] and row sums within 1e-6. Missing vectors are omitted. Fewer than 20 vectors or fewer than five cases in a class makes the probability check inconclusive. Invalid observed vectors invalidate score metrics. ROC and PR use the chosen positive class or a macro one-vs-rest mean. PR-AUC uses trapezoids. Average precision is reported separately. Log loss averages negative natural log true-class probability clipped below at machine epsilon. Binary Brier uses squared positive-probability error. Multiclass Brier sums squared errors over classes then averages rows. Calibration uses ten equal-width bins and reports bin counts. Threshold sweeps include the configured threshold and 0.05 increments using score ≥ threshold. Supplied hard predictions remain unchanged. Select operating points on validation data.

Regression residuals equal actual minus predicted. MAE averages absolute residuals, MSE their squares and RMSE takes the square root. R² is one minus residual sum of squares divided by centered target sum of squares. A constant target yields null. MAPE excludes absolute targets up to the configurable tolerance, default 1e-8. All excluded gives null. Error examples show up to 200 largest absolute residuals or first 200 misclassifications. Indices are zero-based. Prediction quartiles characterize segmentation. With 30 or more pairs and sufficient variation, Spearman correlation of absolute error against prediction screens for monotone spread changes using absolute rho at least 0.3 and p below alpha. Small-sample p-values are approximate. Conditional bias can also produce this pattern.

## Drift and fairness

KS compares continuous empirical distributions. Ties affect the approximation. For text categories and classification predictions the engine uses Pearson chi-square and total variation, half the sum of absolute probability differences. Expected cells under five are inconclusive. Missingness uses a two-sided Fisher exact test with absolute rate difference. Each sample needs 20 observations for a decision. Benjamini–Yekutieli correction covers the available shift-test p-values jointly. Defaults require adjusted p below 0.05 and effect at least 0.15. Numeric plot curves connect relative frequencies in 30 shared bins for visual inspection. Performance delta is current minus reference accuracy or MAE on complete pairs. Confounding by cohort composition precludes a degradation verdict.

Groups are explicit, limited to 2–30 observed values. Classification compares accuracy and, for binary tasks with an explicit positive label, selection, true-positive and false-positive rates. Demographic parity difference is the selection range. Equalised odds difference is the larger conditional-rate range. The screen applies a default absolute gap of 0.10 to accuracy and available parity measures. A missing or small denominator under the default 30 makes the result inconclusive. Wilson 95% intervals are marginal and unadjusted. Regression uses group MAE with approximate Student t intervals when variance and n permit. Neither interval overlap nor a rate gap establishes discrimination or compliance.

## Benchmark interpretation

Opt in to fit standardized logistic regression for two classes or ridge regression for numeric targets. At least 20 labelled training cases, target variation and matching numeric features are required. Imputation medians and scaling come exclusively from training. Check split overlap first. Exact interventional linear SHAP is coefficient times the difference between a standardized feature and its training mean. The base value plus contributions reconstructs the fitted response or second-class log odds. Mean absolute contributions summarize the current sample. Permutation importance is mean increase in misclassification rate or MAE over five seeded column shuffles on labelled evaluation rows. Neither method establishes causality. Correlated features can distort the interpretation.

Stress tests independently replace cells with training medians, add Gaussian noise or increase one feature at a time. The level controls masking probability, noise SD and positive shift in standardized units. Default 0.15, seed 42. PCG64 draws the masking matrix followed by Gaussian noise. Results include baseline, perturbed loss and signed difference. Group sensitivity uses the same disturbances on eligible labelled rows when selected. These scenarios do not cover unknown externally fitted models. Repeat realistic disturbances and validate on independent data.

## Technical references

- [Scikit-learn evaluation definitions](https://scikit-learn.org/stable/modules/model_evaluation.html)
- [SciPy false discovery control](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.false_discovery_control.html)
- [Fairlearn equalized odds difference](https://fairlearn.org/main/api_reference/generated/fairlearn.metrics.equalized_odds_difference.html)
- [SHAP linear explanation formula](https://shap.readthedocs.io/en/latest/generated/shap.LinearExplainer.html)

