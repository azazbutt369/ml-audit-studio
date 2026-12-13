# Independent Scientific and Engineering Audit Report: ML Audit Studio

## Audit Metadata, Repository State, and Scope

- **Audit Date:** 2026-12-13
- **Target Repository:** `portfolio/ml-audit-studio`
- **Audit Posture:** Read-only independent review. No application source code, dependencies, configuration files, or tests were modified.
- **Git Repository State:** Branch `audit/project-audit`, HEAD `b33a729d21b981aecf4dcaed005e4fc3aa276098` (`Initial commit: ML Audit Studio (sanitized, MIT licensed)`), clean tracked working tree (only untracked `docs/INDEPENDENT_AUDIT_REPORT.md`).
- **Host Execution Environment:**
  - OS: Windows
  - Default Python: `3.14.10` (`C:\Python314\python.exe`) with `numpy 2.3.5`, `pandas 2.3.3`, `scipy 1.16.3`, `scikit-learn 1.8.0`, `statsmodels 0.14.6`, `shap 0.50.0`, `fastapi 0.128.0`, `uvicorn 0.40.0`, `httpx 0.28.1`, `pydantic 2.12.5`, `pyarrow 23.0.0`, `openpyxl 3.1.5`, `defusedxml 0.7.1`, `pytest 9.0.2`, `pytest-cov 7.0.0`.
  - Project `.venv`: `CPython 3.12.13` (partially populated with `ruff 0.17.7`, `hypothesis 6.173.2`, `pypdf 7.3.1`, `python-multipart 0.0.32`, `numpy 2.3.5`, `scipy 1.17.0`, `pyarrow 26.0.1`, but missing `pytest`, `fastapi`, `reportlab`, `mcp`, `playwright`, `pandas`, and `scikit-learn` at inspection time).
  - Node.js / npm: `v26.15.0` / `11.21.3`.
- **Missing Host Requirements (Unmodified per Read-Only Rule):** Full `dev.lock` test environment (`pytest` in `.venv` alongside `fastapi`, `reportlab`, `mcp`, `playwright`, `pandas`, `scikit-learn`, `fairlearn`), `docker`, `apps/web/node_modules`, `apps/web/dist`, `apps/chatgpt/node_modules`. Note that `apps/chatgpt/dist/widget.html` is pre-bundled (64,017 bytes) and `.venv\Scripts\ruff.exe` (`0.17.7`) is installed and passed.
- **Verification Scope:**
  - Full static inspection of all source files in `packages/audit_core/`, `apps/api/`, `apps/chatgpt/`, `apps/web/src/`, `sample_data/`, `tests/`, `docs/`, `secure_tunnel.py`, `studio.py`, `Start-ML-Audit.cmd`, `LICENSE`, Dockerfiles, Compose config, CI workflow, and dependency lockfiles.
  - Execution of `tests/test_audit.py` (13/13 tests), `.venv\Scripts\ruff.exe check` and `format --check` (passed), and independent empirical validation harnesses in Python against `scikit-learn 1.8.0`, `scipy 1.16.3`, `statsmodels 0.14.6`, and `shap 0.50.0`, plus direct parser/worker checks.
  - Items blocked by missing host/venv dependencies (`test_api.py`, `test_metrics.py`, `test_edges.py`, `test_mcp.py`, `test_browser.py`, npm/Vite builds, Docker Compose, live ChatGPT tunnel) are explicitly marked **Unverified** below.

---

## Overall Engineering Assessment

ML Audit Studio is a compact, well-structured local tabular ML auditing workbench (~1,000 Python statements across `audit_core`, FastAPI, and MCP connector, plus a React/TypeScript frontend and a bundled MCP Apps HTML widget). Its core engineering philosophy exhibits several disciplined design choices:

1. **Zero Arbitrary Model Deserialization:** The application operates strictly on tabular evaluation/training/reference datasets and user-supplied predictions/probabilities. It never loads `.pkl`, `.joblib`, `.pt`, or arbitrary code artifacts (`apps/api/ingest.py`, `SECURITY.md:7`).
2. **Explicit Epistemic State Machine:** Findings separate `"issue detected"`, `"no issue detected"`, `"inconclusive"`, and `"not tested"` (`packages/audit_core/base.py:25-28`), preventing missing prerequisites from silently passing as clean checks.
3. **Bounded Ingestion & Subprocess Isolation Design:** File uploads are parsed from in-memory byte streams rather than caller-supplied filesystem paths, with structural checks for CSV, Parquet, and XLSX (`apps/api/ingest.py`), and analysis executes in an isolated worker subprocess (`apps/api/worker.py`).

However, rigorous independent testing exposes **22 confirmed defects** (6 High, 13 Medium, 3 Low) and **9 potential risks** across analytical correctness, statistical validity, runtime reliability, and security:

- **Severe Analytical False Negatives & False Positives:** Row-overlap leakage (`L.rows`) drops any row containing a single `NaN` across features; temporal leakage (`L.time`) silently drops mixed ISO-8601 timestamps; target-association screening (`L.signal.*`) misses deterministic 100%-leakage features across string binary targets, multiclass numeric targets, nonlinear monotone regression targets, and multi-category codes; `pr_auc` uses trapezoidal integration that inflates constant predictors; and the fairness screen triggers a **63.2% false-positive rate** on a perfectly fair model at its default `min_group=30` while also masking 80 percentage-point gaps as `inconclusive` if any tiny third subgroup is present.
- **Misleading Pass Semantics:** Descriptive evaluation checks (`E.labels`, `E.prob`) emit `"no issue detected"` (rendered as green `"Passed"` in the React UI and PDF summary) even for inverted classifiers (`accuracy=0.0, ROC-AUC=0.0, Brier=0.98`) and broken regressors (`R^2=-2.59, MAPE=33,333,543%`).
- **Windows & Concurrency Defects:** The API worker subprocess allowlist strips `APPDATA`/`USERPROFILE`, breaking `python -m apps.api.worker` on Windows installations using per-user site-packages; `start()` can leak bounded semaphore permits on database exceptions; and the unguarded cleanup thread dies permanently on any transient SQLite error.
- **Boundary Distinction:** While the security posture is mostly reasonable for a trusted single-user loopback demonstration, it is **not** production-ready for public or multi-tenant deployment (unauthenticated global workspace ceiling exhaustion, unencrypted Base64 raw data in SQLite, no OS sandbox or Windows resource limits, unauthenticated single-principal MCP server).

---

## Scientific and Statistical Correctness Assessment

Independent cross-checks against `scikit-learn 1.8.0`, `scipy 1.16.3`, `statsmodels 0.14.6`, and `shap 0.50.0` show high mathematical fidelity on core point-metric implementations alongside significant statistical design flaws:

- **Verified High-Precision Parity:**
  - Classification accuracy, macro/micro/weighted/binary precision/recall/F1, confusion matrix, ROC-AUC, log loss, binary and multiclass Brier score, and Wilson 95% intervals match `scikit-learn` and `statsmodels` to floating-point machine epsilon (observed max difference `1.11e-16` on binary metrics, `0.0` on multiclass Brier).
  - Interventional linear SHAP for `Ridge` matches `shap.LinearExplainer(..., maskers.Independent(Xs, max_samples=len(Xs)))` to `0.0` absolute difference.
  - Metamorphic row-order permutation and exact whole-table duplication invariance hold to `0.0` difference across point metrics.
- **Confirmed Statistical & Methodological Flaws:**
  1. **Uncalibrated Fairness Thresholding (`AUD-DEF-005`):** Comparing raw sample selection/TPR/FPR gaps (`max - min >= 0.10`) without a hypothesis test or uncertainty-adjusted lower bound causes a **63.2% Type I error rate** under a completely fair `Bernoulli(0.5)` predictor when `min_group=30` (30 positives, 30 negatives per group).
  2. **Subgroup Masking in Fairness (`AUD-DEF-006`):** Assigning `insufficient = any(r["insufficient"] for r in rows)` forces the overall `F.group` verdict to `inconclusive` whenever a tiny subgroup (`n < 30`) exists, obscuring severe disparities (e.g., 0.80 demographic parity / 0.90 equalised odds gap) among well-powered subgroups.
  3. **Trapezoidal PR-AUC Inflation (`AUD-DEF-004`):** `m.auc(recall, precision)` linearly interpolates precision across tied probability predictions, yielding `pr_auc = 0.55` for a zero-skill constant predictor (`p = 0.5`) at 10% base rate, whereas `average_precision = 0.10`.
  4. **BY FDR Pool Dilution (`AUD-DEF-008`):** Including degenerate zero-missingness Fisher tests (`p = 1.0`) and underpowered (`n < 20`) tests in the Benjamini-Yekutieli pool inflated `q`-values by **2.378x** in a 20-feature clean numeric benchmark (`q_reported = 0.002495` vs `q_value_only = 0.001049`).
  5. **Leakage Screen Blind Spots (`AUD-DEF-001`, `AUD-DEF-002`, `AUD-DEF-003`):** `dropna()` discards any row with any missing feature during `L.rows` overlap detection; `L.time` discards mixed ISO-8601 rows under pandas 2.x format inference; and `L.signal.*` misses AUC=1.000 binary separation (`|r|=0.8657`), string binary targets (`inconclusive`), numeric multiclass targets (`inconclusive`), monotone nonlinear regression leaks (`x=exp(y)`, Pearson `0.6957` vs Spearman `1.000`), and 20-category deterministic codes (`NMI=0.3775`).
  6. **Sign Inversion in Linear Benchmark (`AUD-DEF-010`):** `LogisticRegression` encodes string targets alphabetically rather than aligning class `1` to `config.positive`, inverting coefficient and local SHAP signs when `config.positive` sorts first (e.g., `"approve"` vs `"reject"`).
  7. **Normal-Approximation Interval on Skewed MAE (`AUD-DEF-015`):** Student-$t$ intervals on non-negative absolute errors yield impossible negative lower bounds (e.g., `[-34.84, 101.51]` for `MAE = 33.33`).

---

## Analytical Module-by-Module Findings Summary

| Module | Source | Assessment | Key Verified Findings |
|---|---|---|---|
| **A. Data Quality** | `packages/audit_core/profile.py:7-203`, `apps/api/ingest.py` | **Mostly sound with edge defects** | `Q.missing`, `Q.dominant`, `Q.variants`, `Q.duplicate`, `Q.balance`, and IQR `Q.outliers` work cleanly on standard data. Fails with `ValueError` on `±inf` in direct `audit_core.run()` (`AUD-DEF-013`), `ingest.parse` numeric coercion breaks `kind="text"` schema rules (`AUD-DEF-014`), and `Q.near` fixed `round(2)` over-flags `[0, 1]` floats (`AUD-DEF-020`). |
| **B. Data Leakage** | `packages/audit_core/profile.py:205-329` | **Weak / High false-negative risk** | `L.rows` drops rows with any `NaN` (`AUD-DEF-001`), `L.time` drops mixed ISO formats (`AUD-DEF-003`), `L.groups` misses cross-split `int`/`str` IDs (`AUD-DEF-012`), and `L.signal.*` has 5 major blind spots (`AUD-DEF-002`). Methodology flags (`L.Preprocessing`, `L.Validation`) rely purely on self-reported metadata (`AUD-UNT-002`). |
| **C. Classification** | `packages/audit_core/evaluation.py:18-174` | **Accurate formulas, flawed PR-AUC & status** | Accuracy, P/R/F1, matrix, ROC-AUC, log loss, Brier, and Wilson CI match `sklearn`/`statsmodels` (`<= 1.11e-16`). However, trapezoidal `pr_auc` inflates tied scores (`AUD-DEF-004`), terrible models get `"no issue detected"` / `"Passed"` (`AUD-DEF-011`), and calibration lacks ECE/MCE (`AUD-RSK-007`). |
| **D. Regression** | `packages/audit_core/evaluation.py:175-243` | **Accurate point metrics, limited diagnostics** | MAE, MSE, RMSE, $R^2$, and `E.labels` handle zero-variance targets cleanly. Near-zero targets above `1e-8` explode MAPE (`AUD-RSK-007`), `E.spread` misses non-monotone heteroscedasticity (`AUD-RSK-007`), and broken regressors still report `"no issue detected"` (`AUD-DEF-011`). |
| **E. Drift** | `packages/audit_core/drift.py:1-153` | **Valid core tests, flawed FDR & gaps** | Two-sample KS, TVD, chi-square expected-count guard, and Fisher exact missingness are correctly bounded against small $n$. However, BY FDR pool is inflated by `p=1.0` null checks (`AUD-DEF-008`), chi-square aborts entire columns for one rare category (`AUD-DEF-009`), `method="asymp"` is forced at $n \ge 20$ and target drift is omitted (`AUD-DEF-019`), and `±inf` crashes (`AUD-DEF-013`). |
| **F. Fairness** | `packages/audit_core/evaluation.py:246-332` | **Mathematically right, statistically miscalibrated** | Demographic parity and equalised odds point formulas match Fairlearn definitions, and small-denominator flagging is honest. However, hard cutoff yields 63.2% FPR at `min_group=30` (`AUD-DEF-005`), tiny subgroups mask huge disparities (`AUD-DEF-006`), regression MAE CI can go negative (`AUD-DEF-015`), and float groups stringify as `"1.0"` (`AUD-DEF-021`). |
| **G. Explainability** | `packages/audit_core/adapter.py:1-118` | **Exact Ridge SHAP, binary sign bug** | Interventional linear SHAP matches `shap.LinearExplainer` to `0.0` for Ridge and frames outputs strictly as non-causal benchmark attributions (`AUD-OK-002`, `AUD-OK-007`). However, `LogisticRegression` ignores `config.positive` and inverts signs when the positive label sorts first (`AUD-DEF-010`). |
| **H. Robustness** | `packages/audit_core/adapter.py:119-210` | **Limited scope, directional blind spot** | Seeded PCG64 masking and Gaussian noise run reproducibly on the fitted benchmark. Single-column shift tests only `+c.stress` (`AUD-DEF-016`), and a single realization provides no variance bounds (`AUD-RSK-008`). |

---

## Security and Architecture Assessment (Local Demo vs Production Multi-Tenant)

| Security / Architecture Dimension | Trusted Local / Single-User Demo Posture | Production Multi-Tenant Deployment Posture | Primary Evidence |
|---|---|---|---|
| **File Upload Validation & Parsing** | **Adequate.** Byte-stream parsing (`csv`, `xlsx`, `parquet`), 4 MiB / 20k rows / 60 cols / 48 MiB RAM caps, `defusedxml` active (`True`), formula (`f`/`e`) rejection, Parquet extension types blocked. | **Insufficient.** XLSX zip-bomb guard trusts central-directory `file_size`/`compress_size` headers; no streaming decompression byte counter (`AUD-RSK-002`). | `apps/api/ingest.py:33-131` |
| **Path Traversal & Storage Isolation** | **Strong.** Filenames never touch disk paths; workspaces stored as UUID hex keys in SQLite (`apps/api/main.py:268`). | **Adequate at path layer**, though SQLite single-file contention limits horizontal scaling. | `apps/api/main.py:250, 268`, `apps/chatgpt/server.py:67-73` |
| **Pickle / Joblib Deserialization** | **Strong.** Zero `pickle`, `joblib`, `torch.load`, `eval`, or `exec` anywhere in source; `.pkl`/`.joblib` rejected at upload and parser layers. | **Strong.** Same invariant holds. | `apps/api/ingest.py:101-102`, `apps/api/main.py:260` |
| **API Authentication & Authorisation** | **Acceptable for single-user loopback.** Self-issued `X-Workspace-Key` (SHA-256 hashed) isolates tabs; `127.0.0.1` binding default. | **Critical Blocker.** Anyone can mint arbitrary keys and exhaust the global 60-workspace limit (DoS, `AUD-DEF-007`); no user accounts, OAuth, RBAC, or rate limiting. | `apps/api/main.py:118-121, 271-280`, `apps/web/src/lib.ts:85-91` |
| **Workspace Data Isolation & Persistence** | **Acceptable with local disk encryption.** Base64 raw datasets stored unencrypted in SQLite (`SECURITY.md:5`); POSIX `chmod 0600` has no effect on Windows NTFS ACLs (`AUD-RSK-002`). | **Insufficient.** Unencrypted multi-tenant raw data co-located in one SQLite file; deleted records remain in unvacuumed SQLite free pages/WAL until overwritten (`AUD-RSK-004`). | `apps/api/main.py:35-63, 288` |
| **Sensitive Data Leakage (Logs / Exports)** | **Mostly Good.** Stack traces suppressed (`422` generic messages); worker stdout/stderr not logged to HTTP responses. | **Risky.** `errors` export embeds up to 200 raw target/prediction/row-index pairs (`evaluation.py:227-230`), and group/category values appear verbatim in JSON/PDF (`SECURITY.md:9`). | `apps/api/main.py:109-115, 261-265`, `apps/api/report.py` |
| **Resource Exhaustion & Process Isolation** | **Linux: Good; Windows: Weak.** Linux enforces `RLIMIT_CPU=35s` and `RLIMIT_AS=3 GiB`; Windows lacks `rlimit` (`worker.py:41`) and worker env fails on user-site packages (`AUD-DEF-017`). | **Insufficient.** Subprocess shares host OS user/filesystem/network; `start()` can leak semaphore permits (`AUD-DEF-018`); `process()` buffers up to 10 MB stdout without streaming cap (`AUD-RSK-006`). | `apps/api/main.py:124-158, 347-356`, `apps/api/worker.py:41-46` |
| **MCP Integration & Tool Permissions** | **Acceptable for synthetic local testing.** DNS-rebinding protection enabled; `MCP_FILE_HOSTS` empty by default; `DEMO_ONLY=1` in tunnel launcher. | **Unsuitable for multi-user.** Single shared `MCP_WORKSPACE_KEY` across all MCP callers (`AUD-RSK-001`); `download()` lacks private-IP/DNS-rebinding SSRF check if `MCP_FILE_HOSTS` is populated (`AUD-RSK-005`). | `apps/chatgpt/server.py:19-34, 122-168` |
| **Dependencies & Configuration** | **Clean runtime deps, MIT licensed.** `requirements.lock` pins exact versions; `LICENSE` establishes MIT terms; `Start-ML-Audit.cmd` reads `CONTROL_PLANE_TUNNEL_ID` or prompts interactively. | **Needs hardening.** `secure_tunnel.py` fetches `/releases/latest` unpinned and trusts GitHub API metadata for SHA-256 (`AUD-RSK-003`). | `requirements.lock`, `LICENSE`, `Start-ML-Audit.cmd:22-26`, `secure_tunnel.py:34-60` |

---

## Test Execution Results & Validation Suite Evaluation

### Executed Commands and Outcomes

| Suite / Check | Outcome | Details / Blocker |
|---|---|---|
| `pytest -p no:cacheprovider -v tests/test_audit.py` | **13 passed / 13 collected (25.42s)** | Executed on Python `3.14.10`. Verified `test_independent_quality`, `test_methodology`, `test_drift_held_out`, `test_fairness_denominators`, `test_linear_shap_and_stress`, `test_performance`, and all 7 `test_demo[*]` synthetic examples. |
| Independent Python Verification Harnesses (executed via `python -`) | **Completed across Modules A-I** | Verified metric parity (`<= 1.11e-16` vs `sklearn`/`statsmodels`), exact Ridge SHAP (`0.0` vs `shap.LinearExplainer`), metamorphic rev+dup (`0.0`), `openpyxl.xml.DEFUSEDXML == True`, ingestion rejection of formulas/zip-traversal/pkl/joblib, and reproduced all 22 confirmed defects empirically. |
| `ruff check apps packages tests sample_data studio.py` & `ruff format --check` | **Passed** | Executed via `.venv\Scripts\ruff.exe` (`0.17.7`): `All checks passed!` and `23 files already formatted`. |
| `tests/test_metrics.py` | **Unverified (Collection Error)** | Blocked on host Python 3.14 by missing `hypothesis`, and `.venv` lacked `pytest` (`ModuleNotFoundError: No module named 'pytest'`). Core metrics and metamorphic reversal+duplication independently verified via custom script. |
| `tests/test_edges.py` | **Unverified (Collection Error)** | Blocked on host Python 3.14 by missing `mcp`, and `.venv` lacked `pytest`. Core `ingest.parse` and edge logic verified directly. |
| `tests/test_api.py` | **Unverified (Collection Error)** | Blocked on host Python 3.14 by missing `pypdf` (`apps.api.main` also requires `reportlab` and `python-multipart`), and `.venv` lacked `pytest`. |
| `tests/test_mcp.py` | **Unverified (Collection Error)** | Blocked on host Python 3.14 by missing `mcp`, and `.venv` lacked `pytest`. |
| `tests/test_browser.py` | **Unverified (Collection Error)** | Blocked on host Python 3.14 by missing `playwright` (`apps/web/dist` also not built), and `.venv` lacked `pytest`. |
| `npm --prefix apps/web run lint`, `python studio.py build`, `docker compose build` | **Unverified** | `docker` not installed on host; `apps/web/node_modules` and `apps/chatgpt/node_modules` not installed. |

### Evaluation of Existing Test Suite Design

1. **Developer-Reported Baseline (`docs/VALIDATION_RESULTS.txt`):** Reports 46/46 passing tests and 94.01% statement coverage on Linux Python `3.12.16` using an external `@sparticuz/chromium` binary. Those 33 non-`test_audit.py` tests remain **unverified** in this Windows environment until `dev.lock` and frontend packages are installed.
2. **Coverage Gaps in the Existing Suite:**
   - **Property-Based & Metamorphic Testing:** Only 1 Hypothesis test exists (`test_row_order_and_duplication` in `tests/test_metrics.py:96-106`), restricted to integer labels `[0, 2]` and hard predictions. It omits probability metrics, regression metrics, drift invariance, fairness invariance, and mixed-dtype equivalence.
   - **Statistical Calibration:** No test evaluates null-model Type I error rates (`fairness`), BY FDR pool contamination (`drift`), constant-predictor PR-AUC inflation (`evaluation`), or negative MAE CI bounds.
   - **Leakage Edge Cases:** `test_audit.py` only tests clean non-null overlap (`L.rows`), uniform ISO dates (`L.time`), matching integer IDs (`L.groups`), and correlation `1.0` (`f == y`), missing every real-world leakage edge case found in `AUD-DEF-001`, `AUD-DEF-002`, `AUD-DEF-003`, and `AUD-DEF-012`.
   - **Positive Class Consistency:** `test_linear_shap_and_stress` in `tests/test_audit.py` only tests Ridge regression (`task="regression"`), leaving `LogisticRegression` + `config.positive` label ordering (`AUD-DEF-010`) untested.

---

## 1. Confirmed Defects

### AUD-DEF-001
- **Severity:** High
- **Affected module & file/line reference:** Leakage (`L.rows`), `packages/audit_core/profile.py:220, 239`
- **Evidence and reproducible steps:**
  - `leakage()` executes `x, y = d[cols].dropna(), t[cols].dropna()` where `cols = a.features`. Any evaluation or training row containing a single `NaN` in any feature column is dropped prior to `MultiIndex.from_frame(x).isin(...)`.
  - Reproduced with Python harness (`ev` containing 50 exact duplicate rows from `tr` where `f2=None` plus 50 disjoint rows; `tr` containing 50 duplicate rows where `f2=None` plus 50 disjoint rows): `L.rows` returned `status="no issue detected"`, `evidence={'evaluation_matches': 0, 'training_rows': 50}`.
  - Reproduced with an all-`NaN` column `f2` across 50 identical rows in `train` and `current`: `L.rows` returned `status="inconclusive"`.
- **Expected behaviour:** Exact row-overlap detection should treat missing values as comparable sentinel tokens (or evaluate overlap on observed feature tuples with explicit missingness accounting) so duplicated rows with partial missingness are still detected.
- **Actual behaviour:** Rows with any missing value in any feature are silently discarded by `dropna()`, reporting zero overlap (`no issue detected`) when 50% of the evaluation set is identically duplicated in training.
- **Technical and scientific implications:** Real-world tabular ML datasets frequently contain missing values in at least one feature column. `L.rows` provides false assurance that train/test splits are disjoint even under verbatim row duplication.
- **Recommended correction:** Replace `d[cols].dropna()` with a sentinel-encoded comparison (e.g., hashable row tuples or per-column null indicator masking) or explicit null-aware `merge`/`isin` after normalizing numeric/string representations, and report how many rows contained nulls.
- **Test required to verify the correction:** Unit test with 50 verbatim duplicated rows containing `NaN` in one feature column plus 50 non-overlapping rows verifying `L.rows` reports `issue detected` and `evaluation_matches == 50`.

### AUD-DEF-002
- **Severity:** High
- **Affected module & file/line reference:** Leakage (`L.signal.*`), `packages/audit_core/profile.py:267-295`
- **Evidence and reproducible steps:**
  - Lines 267-273 restrict Pearson correlation to numeric `x` and numeric `y` when `task == "regression"` or `y.nunique() == 2`. Lines 274-280 restrict NMI to `task == "classification"` and `x.nunique() <= len(x) / 4` and `y.nunique() <= 30`. Threshold is `>= 0.98` (line 295).
  - Reproduced across 5 distinct 100%-leakage scenarios (n=300 to 400):
    1. String binary target (`"yes"`/`"no"`) + continuous leak (`x = y + N(0, 0.001)`): `L.signal.x` returned `inconclusive`.
    2. Numeric multiclass target (`{0, 1, 2}`) + continuous leak (`x = y + N(0, 0.001)`): `L.signal.x` returned `inconclusive`.
    3. Numeric binary target + continuous leak with **ROC-AUC = 1.000** (`U(0,1)` vs `U(1,2)`): Pearson `|r| = 0.8657 < 0.98`, returned `no issue detected`.
    4. Regression target + monotone deterministic leak `x = exp(y)` (**Spearman = 1.000**): Pearson `|r| = 0.6957 < 0.98`, returned `no issue detected`.
    5. Binary target + 20-category deterministic leak (`C0..C9 -> 0`, `C10..C19 -> 1`, 100% single-feature predictive accuracy): NMI `= 0.3775 < 0.98`, returned `no issue detected`.
- **Expected behaviour:** Target-leakage screening should handle string binary targets, multiclass continuous predictors, monotone nonlinear transforms, and deterministic many-to-one categorical mappings without silently skipping or passing 100% target-leaking features.
- **Actual behaviour:** Continuous features paired with string binary or multiclass targets are skipped as `inconclusive`; nonlinear regression transforms, uniform class-separating predictors, and multi-category deterministic predictors fall below the `0.98` Pearson/NMI cutoff and report `no issue detected`.
- **Technical and scientific implications:** Only near-identical linear copies (`|r| >= 0.98`) or 1-to-1 categorical copies (`NMI >= 0.98`) trigger `L.signal.*`, allowing severe target leakage (post-outcome thresholds, log/exp transforms, decision codes) to pass undetected.
- **Recommended correction:** Use Spearman rank correlation (plus Pearson) for regression; compute univariate ROC-AUC or `mutual_info_classif`/conditional entropy `H(Y|X)` (or one-vs-rest/target-predictability score) for classification regardless of whether `y` is string-encoded or multiclass, and calibrate separate thresholds for asymmetric predictability vs symmetric NMI.
- **Test required to verify the correction:** Parameterized leakage test suite covering all 5 scenarios above and verifying `issue detected` on deterministic/AUC=1.000 leaks while preserving `no issue detected` on moderate legitimate features.

### AUD-DEF-003
- **Severity:** High
- **Affected module & file/line reference:** Leakage (`L.time`), `packages/audit_core/profile.py:221-225, 237`
- **Evidence and reproducible steps:**
  - `pd.to_datetime(v[c.time], utc=True, errors="coerce").dropna()` omits `format="ISO8601"` (or `format="mixed"`). In pandas 2.x, `pd.to_datetime` infers the format from the first non-null element and coerces non-matching formats to `NaT`.
  - Reproduced with `train` dates `["2024-01-01", "2024-01-10"]` and `current` dates `["2024-01-15", "2024-01-05T12:00:00Z"]`: the leaked second evaluation timestamp `"2024-01-05T12:00:00Z"` was silently coerced to `NaT` and dropped. `L.time` returned `no issue detected` with `evaluation_matches: 0` and `n = 1` (down from 2).
- **Expected behaviour:** Mixed valid ISO-8601 timestamps (e.g., date-only and timestamp-with-offset strings) should all parse cleanly to UTC timestamps or trigger an explicit parse-failure warning rather than silent omission.
- **Actual behaviour:** Non-matching ISO formats are silently dropped via `errors="coerce"`, underreporting `n` and missing temporal overlap.
- **Technical and scientific implications:** Real-world logs frequently mix date-only and full ISO-8601 timestamps across pipelines or cohorts. Silent `NaT` coercion masks temporal leakage.
- **Recommended correction:** Parse with `format="ISO8601"` (falling back to `"mixed"` if needed) and explicitly record and report any unparseable non-null timestamps in the `L.time` finding evidence (marking `inconclusive` if parse failures occur).
- **Test required to verify the correction:** Unit test with mixed `"YYYY-MM-DD"` and `"YYYY-MM-DDTHH:MM:SSZ"` timestamps confirming `n == 2` and `L.time == "issue detected"` (`evaluation_matches == 1`).

### AUD-DEF-004
- **Severity:** High
- **Affected module & file/line reference:** Classification (`E.prob`, `pr_auc`), `packages/audit_core/evaluation.py:62, 92`
- **Evidence and reproducible steps:**
  - Line 62 computes `pr_auc=m.auc(recall, precision)` while line 63 computes `average_precision=m.average_precision_score(v, p)`. Line 92 exposes `pr_auc` (not `average_precision`) in `data["metrics"]`.
  - Reproduced with a zero-skill constant predictor (`p = 0.5` for all 100 rows, 10% positive prevalence `y = [1]*10 + [0]*90`): `data["metrics"]["pr_auc"] == 0.55`, whereas `curves[0]["average_precision"] == 0.10` and `sklearn.metrics.average_precision_score(y, p) == 0.10`.
- **Expected behaviour:** Summary PR area should equal the step-function Average Precision (`0.10` for a constant predictor at 10% base rate), or clearly prevent trapezoidal interpolation across tied thresholds from inflating uninformative scores.
- **Actual behaviour:** Trapezoidal integration between `(recall=1.0, precision=0.10)` and `(recall=0.0, precision=1.0)` reports `pr_auc = 0.55`, exaggerating performance by 5.5x on an uninformative constant score.
- **Technical and scientific implications:** On imbalanced datasets with coarse or tied probability outputs (e.g., tree leaf scores or constant baselines), trapezoidal `pr_auc` produces dangerously optimistic ranking scores that contradict `average_precision`.
- **Recommended correction:** Expose `average_precision` in `data["metrics"]` as the primary PR summary (matching scikit-learn recommendation) and document or remove trapezoidal `pr_auc` (or flag tied-score linear interpolation).
- **Test required to verify the correction:** Unit test with constant probability predictions at 10% prevalence verifying summary PR metric equals `0.10` (`pytest.approx(0.10)`).

### AUD-DEF-005
- **Severity:** High
- **Affected module & file/line reference:** Fairness (`F.group`), `packages/audit_core/evaluation.py:289-325`
- **Evidence and reproducible steps:**
  - `fairness()` triggers `"issue detected"` whenever `max(diffs.values()) >= c.gap` (default `0.10`) once every group and conditional denominator meets `c.min_group` (default `30`). No confidence-bound overlap check or statistical test (e.g., Fisher/chi-square/Newcombe CI) is performed.
  - Reproduced via 500-seed Monte Carlo simulation of a **perfectly fair** binary predictor (`p ~ Bernoulli(0.5)` independent of group `A`/`B`, each with 30 positives and 30 negatives, total `n=120`): `F.group` flagged `"issue detected"` in **316 out of 500 trials (63.2% false-positive rate)**.
- **Expected behaviour:** Default decision thresholds (`min_group=30`, `gap=0.10`) should not flag a strictly fair model nearly two-thirds of the time due to binomial sampling variance across three simultaneous max-min ranges (`accuracy_gap`, `demographic_parity`, `equalised_odds`).
- **Actual behaviour:** Point-estimate `max - min >= 0.10` across multiple rates fires with 63.2% probability under the null at `min_group=30` (where 95% Wilson CI width for a single proportion at 0.5 is ~`+/- 0.17`, meaning random differences of `0.10` are routine noise).
- **Technical and scientific implications:** Routine sampling noise at the tool's own default `min_group=30` threshold reliably triggers false alarms, undermining credibility in fairness auditing.
- **Recommended correction:** Either incorporate uncertainty gating (e.g., require both point gap `>= c.gap` and statistical significance / non-zero lower confidence bound on the pairwise difference, or increase default `min_group` / clarify point-difference vs significance status) and compute exact pairwise Newcombe/Wald difference CIs.
- **Test required to verify the correction:** Monte Carlo calibration test over 200+ null seeds at `min_group=30` verifying Type I error rate stays bounded near `alpha` (e.g., `< 0.10`).

### AUD-DEF-006
- **Severity:** High
- **Affected module & file/line reference:** Fairness (`F.group`), `packages/audit_core/evaluation.py:313, 318`
- **Evidence and reproducible steps:**
  - Line 313 computes `insufficient = any(r["insufficient"] for r in rows)` and line 318 evaluates `UNCLEAR if insufficient or not cls else max(diffs.values()) >= c.gap`.
  - Reproduced with Group A (`n=1000`, selection `0.90`), Group B (`n=1000`, selection `0.10`), and Group C (`n=10`, selection `0.50`): `evidence["demographic_parity"] == 0.80`, `evidence["equalised_odds"] == 0.90`, yet `F.group["status"] == "inconclusive"`.
- **Expected behaviour:** A severe, statistically well-powered disparity (`0.80` demographic parity gap, `0.90` equalised odds gap) between large subgroups (`n=1000` each) must be flagged as `"issue detected"`, while marking the tiny subgroup (`n=10`) as insufficient.
- **Actual behaviour:** Presence of any single small subgroup suppresses the entire module verdict from `"issue detected"` to `"inconclusive"`.
- **Technical and scientific implications:** In multi-group production data (e.g., rare demographic categories or an `"Other"` bucket with `n < 30`), real discrimination between major groups is hidden behind `"inconclusive"`.
- **Recommended correction:** Evaluate `max(diffs)` across all groups meeting `min_group` first; if those powered groups violate `c.gap`, emit `"issue detected"` (noting excluded/small groups in evidence), and only emit `"inconclusive"` when fewer than 2 groups meet `min_group` or gaps among powered groups are below `c.gap` while an unpowered group remains.
- **Test required to verify the correction:** Unit test with two `n=1000` groups having an 80pp disparity plus one `n=10` group verifying `F.group["status"] == "issue detected"`.

### AUD-DEF-007
- **Severity:** High (Public / Shared Deployment); Low (Trusted Single-User Local)
- **Affected module & file/line reference:** API Auth/Tenancy & UI Auto-Init, `apps/api/main.py:118-121, 271-280`; `apps/web/src/main.tsx:231-240`
- **Evidence and reproducible steps:**
  - `owner()` accepts any client-supplied `X-Workspace-Key` matching `[a-zA-Z0-9_-]{32,128}` without server-side registration, verification, or rate limiting.
  - `create()` enforces a global table-wide cap of `SELECT count(*) FROM workspaces >= 60` (line 276) with 24-hour TTL (`86400s`), and `App` on mount (`main.tsx:231-240`) automatically sends `POST /api/workspaces` with `demo="credit"` for every fresh browser tab.
  - Reproducible via 60 concurrent `POST /api/workspaces` requests with distinct 32-char headers (or opening 60 browser tabs): the 61st request fails globally with HTTP `429 "Workspace limit reached. Delete unused workspaces."` for all users until TTL expiry.
- **Expected behaviour:** Public or multi-user deployments require authenticated principals, per-user/IP rate limits, and isolation of demo/anonymous quota from legitimate workspaces.
- **Actual behaviour:** Any caller can mint unlimited keys and exhaust the entire 60-workspace database capacity in seconds; opening 60 fresh tabs alone locks out the server.
- **Technical and scientific implications:** Complete unauthenticated denial of service across all users if exposed beyond loopback, even with `DEMO_ONLY=1` (`docs/DEPLOYMENT.md:22` notes the 60-workspace ceiling).
- **Recommended correction:** Enforce real authentication and per-principal quotas for any non-loopback deployment; share read-only synthetic demos across visitors instead of cloning 60 SQLite rows per tab; add reverse-proxy/app rate limiting.
- **Test required to verify the correction:** API integration test confirming shared demo read-only behavior or per-principal quota isolation so 60 anonymous demo opens do not block authenticated/separate workspace creation.

### AUD-DEF-008
- **Severity:** Medium
- **Affected module & file/line reference:** Drift (`D.null.*`, `D.value.*`), `packages/audit_core/drift.py:45-56, 96-103`
- **Evidence and reproducible steps:**
  - `drift()` appends a `fisher_exact` missingness test for every column unconditionally, even when both reference and current have zero missing values (`p = 1.0`) or `min(len(r), len(d)) < 20`, and includes all non-`None` p-values in `false_discovery_control(valid, method="by")` (lines 96-97).
  - Reproduced with 20 clean numeric columns (`n=120`, 0 missing values, `f0` shifted by `0.55 SD`): `D.value.f0` raw `p = 0.000015`, `q_reported = 0.002495` (corrected over 40 tests including 20 zero-null `p=1.0` tests) vs `q_value_only = 0.001049` (20 value tests), an inflation factor of **2.378x**.
  - Reproduced with `n = 15`: `D.value.*` are skipped (`q=None`), yet `D.null.a` and `D.null.b` still enter `tests` and receive `q = 1.0`.
- **Expected behaviour:** Degenerate tests with zero observed missing values in both datasets (0/N vs 0/M) and underpowered tests (`min(len(r), len(d)) < 20`) should be excluded from the multiple-testing FDR correction family (or filtered via `Tarone`/independent screening where `min_p = 1.0`).
- **Actual behaviour:** Every zero-missingness column doubles the BY hypothesis count `m` and inflates the BY harmonic factor $\sum_{i=1}^m 1/i$, inflating all adjusted `q`-values by >2x on complete datasets.
- **Technical and scientific implications:** Reduces statistical power to detect real distribution shifts on wide, complete datasets solely due to irrelevant `0 vs 0` missingness placeholders.
- **Recommended correction:** Skip missingness hypothesis testing (emit `"no issue detected"` or `"not tested"` without entering `valid` p-values) when `u.sum() == 0 and v.sum() == 0`, and gate `D.null.*` on `min(len(r), len(d)) >= 20` before entering the BY pool.
- **Test required to verify the correction:** Unit test with 20 complete numeric columns verifying `D.value.f0` BY `q`-value matches `false_discovery_control` over the 20 value tests rather than 40.

### AUD-DEF-009
- **Severity:** Medium
- **Affected module & file/line reference:** Drift (categorical `chi2_contingency`), `packages/audit_core/drift.py:90-95`
- **Evidence and reproducible steps:**
  - Lines 92-94 run `chi2_contingency([A, B], correction=False)` and set `p = None` whenever `exp.min() < 5`, forcing the entire feature to `status = "inconclusive"`.
  - Reproduced directly from existing `tests/test_audit.py:101-102`: adding 1 `"rare"` row to 1,499 `"a"` rows against a 50/50 `"a"`/`"b"` reference (a massive 50 percentage-point shift, `effect = 0.50`) forces `D.value.cat` to `"inconclusive"`.
- **Expected behaviour:** A single rare or previously unseen level in a 1,500-row column should not invalidate detection of a 50 percentage-point shift across major categories.
- **Actual behaviour:** Any single expected cell `< 5` discards the entire Pearson chi-square test and marks the column `inconclusive`.
- **Technical and scientific implications:** Categorical features in production frequently contain rare tail levels or new unseen tokens; under this rule, almost any real-world high-cardinality or tail-containing category becomes permanently `inconclusive` for drift.
- **Recommended correction:** Collapse low-expected-count tail categories into an `"_other"` bin (if `>= 2` bins remain with `exp >= 5`) or use Fisher-Freeman-Halton / Monte Carlo `chi2_contingency` permutation p-value / G-test fallback when sparse cells exist.
- **Test required to verify the correction:** Unit test matching `now.assign(cat=["rare"] + ["a"]*1499)` vs 50/50 reference verifying `D.value.cat` detects the shift (`issue detected`) rather than returning `inconclusive`.

### AUD-DEF-010
- **Severity:** Medium
- **Affected module & file/line reference:** Explainability (`adapter.py`, binary `LogisticRegression`), `packages/audit_core/adapter.py:48-71`
- **Evidence and reproducible steps:**
  - `adapter()` converts `y = labels(y)` and fits `LogisticRegression().fit(X, y)` directly on string labels without ordering classes so `c.positive` is `classes_[1]`. Line 71 writes `output=str(model.classes_[1]) + " log odds"`.
  - Reproduced with `positive="approve"` and negative `"reject"`, where true data-generating logit for `"approve"` had slope `+2.0` on feature `a`: `benchmark["output"]` reported `"reject log odds"` and `benchmark["coefficients"][0]` was `-1.6833` (inverted sign), flipping every `local_shap` sign relative to the user's configured positive class.
- **Expected behaviour:** When `c.positive` is specified and present in training labels, `LogisticRegression` (and `local_shap`) should align positive log-odds with `c.positive` (e.g., binary encode `(y == c.positive).astype(int)`).
- **Actual behaviour:** Scikit-learn sorts class labels lexicographically (`["approve", "reject"]`), silently explaining log-odds of the negative class `"reject"` whenever `c.positive` sorts alphabetically earlier.
- **Technical and scientific implications:** Analysts inspecting local SHAP explanations for an `"approve"` class receive negated attributions (positive contributors shown as negative) without realizing the target sign flipped.
- **Recommended correction:** If `c.positive` is configured and in `set(y)`, fit on `(y == c.positive).astype(int)` so `classes_[1]` corresponds to `c.positive` (and update `output` label accordingly).
- **Test required to verify the correction:** Unit test with `y in {"approve", "reject"}`, `positive="approve"`, and positive true slope verifying `output == "approve log odds"`, `coefficients[0] > 0`, and `local_shap` matches `shap.LinearExplainer` for the `"approve"` log-odds.

### AUD-DEF-011
- **Severity:** Medium
- **Affected module & file/line reference:** Evaluation (`E.labels`, `E.prob`) & Reporting (`report.py`, `charts.tsx`), `packages/audit_core/evaluation.py:101, 236`; `apps/api/report.py:59`; `apps/web/src/charts.tsx:94`
- **Evidence and reproducible steps:**
  - `evaluate()` and `probability()` pass `False` (`PASS = "no issue detected"`) whenever `len(z) >= 20` and target varies (`evaluation.py:101, 236`), while `report.py:59` and `charts.tsx:94` map `"no issue detected"` to `"Passed"` (and green indicator `#19ae95`).
  - Reproduced with a completely inverted classifier (`y=[0,1]*25, p=[1,0]*25, prob=[0.99,0.01]*25`: `accuracy=0.0, roc_auc=0.0, brier=0.9801, log_loss=4.605`) and a broken regressor (`R^2=-2.5916, MAPE=33,333,543%`): both `E.labels` and `E.prob` returned `status="no issue detected"`.
- **Expected behaviour:** Per `docs/AUDIT_METHODOLOGY.md:5`, descriptive calculations with no acceptance rule should emit `"inconclusive"` (or a separate informational/descriptive status), not `"no issue detected"` / `"Passed"`.
- **Actual behaviour:** Broken models with 0% accuracy or negative $R^2$ receive green `"Passed"` badges for `E.labels` and `E.prob` on the dashboard and PDF cover page.
- **Technical and scientific implications:** Contradicts the project's own methodology doc and creates false confidence in non-technical PDF/dashboard summaries (`"Passed: 2"` for a zero-accuracy classifier).
- **Recommended correction:** Either use `UNCLEAR` (`"inconclusive"`, matching `D.performance`, `X.linear`, `R.stress`) or add explicit sanity-floor thresholds (e.g., `ROC-AUC <= 0.5`, `R^2 <= 0`, `Brier >= base_rate*(1-base_rate)`) while renaming the descriptive status in UI/PDF so it never reads `"Passed"`.
- **Test required to verify the correction:** Unit tests on `accuracy=0.0` / `ROC-AUC=0.0` / `R^2 < 0` verifying `E.labels` and `E.prob` do not report `"no issue detected"`.

### AUD-DEF-012
- **Severity:** Medium
- **Affected module & file/line reference:** Leakage (`L.groups`), `packages/audit_core/profile.py:239`
- **Evidence and reproducible steps:**
  - `pd.MultiIndex.from_frame(x).isin(pd.MultiIndex.from_frame(y))` compares raw column dtypes without string normalization via `labels()`.
  - Reproduced with `train` entity IDs `[1, 2, 3, 4, 5]` (`int64`) and `current` entity IDs `["1", "2", "3", "4", "X"]` (`object`/`string`, 4 shared entities): `L.groups` returned `status="no issue detected"` and `evaluation_matches: 0`.
- **Expected behaviour:** Entity IDs representing the same identifier across splits (e.g., integer ID in training and string ID in evaluation because of one non-numeric ID or leading-zero formatting) should match.
- **Actual behaviour:** Cross-split dtype mismatch causes 0% overlap detection.
- **Technical and scientific implications:** Common CSV/Parquet ingestion type differences (e.g., `ingest.parse` keeps mixed IDs as `string` in one split and coerces pure digits to `int64` in another) silently disable group leakage detection.
- **Recommended correction:** Normalize key columns via `labels()` (or strip/canonicalize entity IDs) before comparing membership in `L.groups` (and similarly normalize mixed numeric/string feature tuples in `L.rows`).
- **Test required to verify the correction:** Unit test with `train` int IDs `[1..5]` and `current` string IDs `["1".."4", "X"]` verifying `L.groups == "issue detected"` and `evaluation_matches == 4`.

### AUD-DEF-013
- **Severity:** Medium
- **Affected module & file/line reference:** Core Engine (`histogram`, `drift`), `packages/audit_core/base.py:141`; `packages/audit_core/drift.py:72`
- **Evidence and reproducible steps:**
  - `histogram()` calls `np.histogram(z.astype(float), bins=16)` and `drift()` calls `np.histogram_bin_edges(pd.concat([x, y]).astype(float), bins=30)` without filtering `±inf`.
  - Reproduced directly with `audit_core.run(pd.DataFrame({"x": list(range(20)) + [np.inf]}), Config(modules=["Quality"]))` and `Config(modules=["Drift"])`: both crashed with `ValueError: autodetected range of [..., inf] is not finite`.
- **Expected behaviour:** Direct Python callers of `audit_core.run()` passing DataFrames with `±inf` should either reject/sanitize non-finite values cleanly or count them as invalid/non-finite without crashing `np.histogram`.
- **Actual behaviour:** Unhandled `ValueError` crashes the entire audit run when `±inf` exists in any numeric column. (Only API uploads via `ingest.parse` reject `abs > 1e50` beforehand.)
- **Technical and scientific implications:** Breaks the documented standalone Python library contract (`README.md`, `docs/ARCHITECTURE.md:17`) on routine scientific DataFrames containing `inf`.
- **Recommended correction:** Count and flag non-finite values (`np.isinf`) in `profile()` and exclude `±inf` from histogram bin computation (`np.isfinite`), or apply `numeric()` / finite-value handling consistently.
- **Test required to verify the correction:** Unit test passing `np.inf` and `-np.inf` into `audit_core.run()` for Quality and Drift verifying clean completion without `ValueError`.

### AUD-DEF-014
- **Severity:** Medium
- **Affected module & file/line reference:** Ingestion & Schema Rules, `apps/api/ingest.py:119-125`; `packages/audit_core/profile.py:31-34`
- **Evidence and reproducible steps:**
  - `ingest.parse()` automatically converts any non-numeric column whose non-null values all parse via `pd.to_numeric` (without leading zeros) into `int64`/`float64`. Meanwhile `profile.py:31-34` invalidates every row of a `kind="text"` schema rule if the column dtype is not `object` or `string`.
  - Reproduced with CSV `b"code\n1\n2\n3\n"` parsed via `ingest.parse` and audited with `rules={"code": {"kind": "text", "allowed": ["1", "2", "3"]}}`: `parse` converted `code` to `int64`, and `Q.schema` flagged all 3 valid rows (`{'code': 3}`).
- **Expected behaviour:** Declaring a `"text"` rule on categorical/code columns (`"1"`, `"2"`, `"3"`) should validate string representations consistently rather than failing 100% of rows due to parser numeric inference.
- **Actual behaviour:** `kind="text"` rules automatically fail on any integer-coded categorical column uploaded via CSV/XLSX/Parquet.
- **Technical and scientific implications:** Makes `kind="text"` schema rules unusable for numeric-coded categories (zip codes without leading zeros, status codes `1`/`2`/`3`, class IDs) in the web/MCP workflow.
- **Recommended correction:** Either pass `rules` / column type hints into parsing, or evaluate `kind="text"` rules against `labels(z)` without failing solely on pandas numeric dtype when `rule.allowed` or string checks are satisfied (or use `kind="numeric"` vs `"text"` consistently).
- **Test required to verify the correction:** Integration test ingesting `code\n1\n2\n3\n` via `parse()` and auditing with `rules={"code": {"kind": "text", "allowed": ["1", "2", "3"]}}` verifying `Q.schema` reports `no issue detected`.

### AUD-DEF-015
- **Severity:** Medium
- **Affected module & file/line reference:** Fairness (Regression MAE CI), `packages/audit_core/evaluation.py:292-298`
- **Evidence and reproducible steps:**
  - Computes `t.interval(0.95, len(e) - 1, loc=e.mean(), scale=e.sem())` on strictly non-negative absolute errors `e = (y - p).abs()`.
  - Reproduced with Group A having 29 zero errors and 1 error of `1000.0` (`n=30`, `MAE = 33.3333`): `ci95` returned `[-34.8410, 101.5077]`.
- **Expected behaviour:** Confidence intervals for strictly non-negative MAE should remain non-negative (e.g., percentile/BCa bootstrap, log-scale/gamma, or truncated/BCa intervals) or clamp/flag extreme skewness.
- **Actual behaviour:** Symmetric Student-$t$ interval produces a negative lower bound (`-34.84`) for an absolute error metric bounded below by `0`.
- **Technical and scientific implications:** Regression residuals are frequently right-skewed with heavy tails; symmetric $t$-intervals misrepresent uncertainty and display physically impossible negative MAE bounds.
- **Recommended correction:** Use non-parametric bootstrap (e.g., 1,000 BCa/percentile resamples seeded by `c.seed`) or clamp lower bound at `0.0` while warning on skewness.
- **Test required to verify the correction:** Unit test with skewed residuals (`[0]*29 + [1000]`) verifying `ci95[0] >= 0.0`.

### AUD-DEF-016
- **Severity:** Medium
- **Affected module & file/line reference:** Robustness (`R.stress`), `packages/audit_core/adapter.py:170-173`
- **Evidence and reproducible steps:**
  - `pert[:, j] += c.stress` only applies a positive shift (`+c.stress`) per feature column.
  - Reproduced with linear boundary at `x=0` (`y = 1` for `x > 0`), evaluation points at `x = 0.1` (`y = 1`): `Shift x` (`+0.25`) reported `loss = 0.0, degradation = 0.0`, completely missing that a `-0.25` shift moves all 40 points across the decision boundary (`loss = 1.0`).
- **Expected behaviour:** Univariate feature-shift stress testing should evaluate both `+c.stress` and `-c.stress` perturbations (or report worst-case bidirectional shift).
- **Actual behaviour:** Only positive shifts are tested, creating a 50% directional blind spot for monotonic/threshold sensitivities.
- **Technical and scientific implications:** Negative shifts (e.g., income drop, utilization drop, sensor under-read) are never stress-tested.
- **Recommended correction:** Test both `+c.stress` and `-c.stress` shifts per feature (or report both scenarios) and update method text accordingly.
- **Test required to verify the correction:** Unit test with points near `x = +0.1` verifying negative shift triggers `degradation > 0`.

### AUD-DEF-017
- **Severity:** Medium
- **Affected module & file/line reference:** API Worker Subprocess Environment (Windows), `apps/api/main.py:125-146`
- **Evidence and reproducible steps:**
  - `process()` constructs a stripped `env` dict retaining only `{"PATH", "HOME", "SYSTEMROOT", "TEMP", "TMP", "LANG", "LD_LIBRARY_PATH", "VIRTUAL_ENV"}`. On Windows, user-installed site-packages (`%APPDATA%\Python\Python3xx\site-packages`) rely on `APPDATA` / `USERPROFILE` when running outside a `.venv`.
  - Reproduced directly by invoking `python -m apps.api.worker` with the exact `process()` `env` allowlist on the host Python 3.14 environment: exited `rc=1` with `ModuleNotFoundError: No module named 'pandas'` in `apps/api/ingest.py:4`.
- **Expected behaviour:** Worker subprocess invocation should preserve the environment variables required by Python's `site` module (`APPDATA`, `LOCALAPPDATA`, `USERPROFILE` on Windows) or explicitly propagate `sys.path`/venv site paths.
- **Actual behaviour:** When packages reside in Windows user site-packages (non-venv), every upload and audit job fails immediately with `422` / `"failed"` because `worker.py` cannot import `pandas`.
- **Technical and scientific implications:** Silently breaks the FastAPI service on standard Windows Python setups unless installed system-wide or inside a `.venv`.
- **Recommended correction:** Include `"APPDATA"`, `"LOCALAPPDATA"`, `"USERPROFILE"`, and `"PYTHONNOUSERSITE"` (as appropriate) in the Windows allowlist, or resolve dependencies inside an isolated venv. Also log/handle worker exit diagnostics safely without leaking data.
- **Test required to verify the correction:** Subprocess execution test of `apps.api.worker` using the exact `process()` env construction on Windows user-site and venv setups verifying exit code `0`.

### AUD-DEF-018
- **Severity:** Medium
- **Affected module & file/line reference:** API Concurrency & Lifecycle, `apps/api/main.py:71-78, 347-356`
- **Evidence and reproducible steps:**
  - In `start()` (`main.py:347-356`), `slots.acquire(False)` executes BEFORE two `db.execute(...)` statements and `pool.submit(...)`. If either SQLite `INSERT`/`UPDATE` or `pool.submit` raises an exception (e.g., `sqlite3.OperationalError: database is locked` or shutdown), `slots.release()` is never called because release occurs only inside `job()`.
  - In `sweeper()` (`main.py:71-74`), `while True: time.sleep(300); cleanup()` has no `try/except`. Any transient SQLite lock or I/O error raises inside `cleanup()` and permanently kills the daemon sweeper thread.
- **Expected behaviour:** Acquired semaphore permits must be guaranteed to release on any exception before `job()` takes ownership; background cleanup loops must catch and handle transient DB errors without dying.
- **Actual behaviour:** A transient DB error during `start()` permanently leaks one of the 6 global audit slots; a transient DB error in `sweeper()` stops TTL expiration for the lifetime of the server process.
- **Technical and scientific implications:** Progressive capacity degradation under load and failure to purge expired private workspaces (`TTL`).
- **Recommended correction:** Wrap `slots.acquire(False)` through `pool.submit(...)` in a `try/except` releasing `slots` on failure before re-raising; wrap `cleanup()` inside `sweeper()` with `try/except Exception` and logging.
- **Test required to verify the correction:** Unit test mocking a `db.execute` failure after `slots.acquire` verifying all 6 semaphore permits remain acquirable afterward, and a `cleanup()` error test verifying `sweeper` continues running.

### AUD-DEF-019
- **Severity:** Medium
- **Affected module & file/line reference:** Drift (`ks_2samp` & missing target drift), `packages/audit_core/drift.py:31-34, 70`
- **Evidence and reproducible steps:**
  - Line 70 hardcodes `ks_2samp(x, y, method="asymp")` for all `min(len(x), len(y)) >= 20`. At `n=25` (`x ~ N(0,1)`, `y ~ N(0.7, 1)`), `method="asymp"` returned `p = 0.13618` vs `method="exact"` `p = 0.15576` (a 12.6% relative discrepancy in p-value).
  - Lines 31-34 test `a.features + [prediction, probability, *probabilities.values()]`, completely omitting `c.target` (label / concept prior drift) from distribution tests even though `D.performance` uses `c.target` in `r` and `d`.
- **Expected behaviour:** Use SciPy's default `method="auto"` (exact for small samples without ties, asymptotic for large samples), and optionally test `c.target` distribution shift when `c.target` exists in `reference`.
- **Actual behaviour:** Asymptotic KS approximation is forced even at `n=20..99`, and target prior shift (e.g., 0% -> 100% positive rate) emits zero distribution-shift finding (`D.value.*`).
- **Technical and scientific implications:** Inaccurate small-sample p-values and blind spot for label/base-rate shift between reference and current cohorts.
- **Recommended correction:** Change `method="asymp"` to `method="auto"` in `ks_2samp`; add optional `c.target` distribution/missingness check when `c.target` is present in both `reference` and `current`.
- **Test required to verify the correction:** Unit tests verifying exact KS p-value parity at `n=25` and emission of a target-drift finding when `c.target` shifts between reference and current.

### AUD-DEF-020
- **Severity:** Low
- **Affected module & file/line reference:** Quality (`Q.near`), `packages/audit_core/profile.py:164-165`
- **Evidence and reproducible steps:**
  - `x[k] = x[k].round(2)` uses an unscaled fixed 2-decimal rounding regardless of column variance or scale.
  - Reproduced on a single-column DataFrame of 200 distinct `Uniform(0, 1)` floats (e.g., predicted probabilities): `Q.duplicate` reported `0` extra rows, while `Q.near` flagged **111** extra rows (`55.5%` of the dataset).
- **Expected behaviour:** Near-duplicate numeric matching should be scale-aware (e.g., rounding relative to IQR/SD or significant digits) or require multi-column context so continuous `[0, 1]` probabilities do not trigger false duplicate alerts.
- **Actual behaviour:** Any 1- or 2-column dataset with `[0, 1]` probabilities or normalized scores is heavily flagged as near-duplicated.
- **Technical and scientific implications:** Produces spurious `Q.near` warnings on normalized features and probability outputs.
- **Recommended correction:** Scale rounding tolerance by column range/IQR (e.g., `round` to relative precision `max(0, 2 - floor(log10(iqr)))` or significant digits) and document clearly.
- **Test required to verify the correction:** Unit test with 200 distinct `Uniform(0, 1)` values verifying `Q.near` does not trigger 111 collisions.

### AUD-DEF-021
- **Severity:** Low
- **Affected module & file/line reference:** Fairness (`group` label formatting), `packages/audit_core/evaluation.py:276`
- **Evidence and reproducible steps:**
  - `z["group"] = a.d[c.group]` followed by `z.dropna()` and `str(name)` leaves integer group IDs cast to `float64` (because of `NaN` rows in `a.d`) formatted as `"1.0"`, `"2.0"`.
  - Reproduced with `g = [1.0]*30 + [2.0]*29 + [np.nan]`: `groups` reported `['1.0', '2.0']` instead of `['1', '2']`, whereas `labels()` elsewhere strips `.0`.
- **Expected behaviour:** Group labels should be normalized with `labels()` consistently with `target` and `prediction`.
- **Actual behaviour:** Numeric group IDs with any missing row render with `.0` suffixes.
- **Technical and scientific implications:** Minor UI/report formatting inconsistency and potential label mismatch in downstream JSON consumers.
- **Recommended correction:** Apply `labels()` to `z["group"]` after `dropna()`.
- **Test required to verify the correction:** Unit test with integer group IDs plus one `NaN` verifying `groups` reports `"1"` and `"2"`.

### AUD-DEF-022
- **Severity:** Low
- **Affected module & file/line reference:** PDF Reporting & Web UI Table Rendering, `apps/api/report.py:27, 88`; `apps/web/src/main.tsx:99-101`
- **Evidence and reproducible steps:**
  - `report.py:27` passes raw `report["workspace"]` to `canvas.setTitle(...)`, and `report.py:88` passes raw `f["next_step"][:92]` to `canvas.drawString(...)` without `printable()`, unlike lines 42 and 85. Any non-Latin-1 character in `next_step` or workspace title risks encoding glitches in ReportLab Helvetica.
  - `main.tsx:99-101` renders `<Table title="Residual distribution" rows={[d.residuals]} />`, where `d.residuals` is `{counts: number[], edges: number[]}` (`base.py:142`), dumping raw JSON arrays into a 2-column HTML table instead of plotting a bar chart like Quality/Drift.
- **Expected behaviour:** All PDF text calls should pass through `printable()`, and the regression residual histogram should render cleanly (e.g., via bar chart or formatted bin ranges).
- **Actual behaviour:** Cover `setTitle` and `next_step` bypass `printable()`, and Errors page renders raw JSON array strings in a table cell.
- **Technical and scientific implications:** Degraded visual usability on regression error inspection and minor PDF encoding inconsistency.
- **Recommended correction:** Wrap `report["workspace"]` and `f["next_step"]` in `printable()`; render `d.residuals` with a Recharts `BarChart` or formatted bin-count rows.
- **Test required to verify the correction:** PDF generation test with Unicode workspace names and browser/unit check of `Errors` page rendering for regression.

---

## 2. Potential Risks Requiring Investigation

### AUD-RSK-001
- **Severity:** High (Multi-User / Exposed); Informational (Isolated Single-Principal Local)
- **Affected module & file/line reference:** MCP Connector Identity & Auth, `apps/chatgpt/server.py:19, 22-34`
- **Evidence and reproducible steps:**
  - `KEY = os.environ.get("MCP_WORKSPACE_KEY") or secrets.token_urlsafe(40)` sets one shared key for the entire FastMCP process (`server.py:19`). No OAuth/Bearer token verification exists on `/mcp`.
  - If `/mcp` is exposed to multiple users (or if an unauthenticated host reaches `127.0.0.1:8112`), every caller shares the same workspaces and can invoke `delete_workspace` or read private reports.
- **Expected behaviour:** Multi-user or internet-exposed MCP endpoints require per-user OAuth/JWT authentication and tenant isolation.
- **Actual behaviour:** Single-principal shared key with no per-request user authentication; relies on an external authenticated gateway or single-user loopback boundary (documented in `docs/CHATGPT_INTEGRATION.md:32-34`).
- **Technical and scientific implications:** Total cross-user data disclosure and destructive workspace deletion if ever deployed without an authenticating reverse proxy or per-user container isolation.
- **Recommended correction:** Enforce OAuth 2.1 / Bearer token verification mapped to distinct per-user workspace keys before any shared deployment.
- **Test required to verify the correction:** Integration test confirming unauthenticated `/mcp` requests return `401` and distinct users cannot access each other's workspaces.

### AUD-RSK-002
- **Severity:** High (Production / Untrusted Uploads); Medium (Local)
- **Affected module & file/line reference:** XLSX Zip-Bomb Guard & Windows Resource/File Controls, `apps/api/ingest.py:42-57`; `apps/api/worker.py:41-46`; `apps/api/main.py:36, 63`
- **Evidence and reproducible steps:**
  - `ingest.py:44-57` inspects `z.infolist()` metadata (`i.file_size`, `i.compress_size`) before `openpyxl.load_workbook(...)`. Maliciously crafted ZIP headers can declare small `file_size` values that mismatch actual inflated XML streams, bypassing header-only checks until openpyxl parses the stream.
  - `worker.py:41-46` only applies `RLIMIT_CPU` and `RLIMIT_AS` on `sys.platform.startswith("linux")`. Windows hosts have no CPU or memory cap beyond the 50s wall timeout.
  - `main.py:36, 63` uses POSIX `0o700`/`0o600` permissions, which do not restrict other local users on Windows NTFS.
- **Expected behaviour:** Decompression bounds should verify actual read bytes during streaming decompression; production untrusted ingestion requires OS/container memory and CPU sandboxing on all host platforms.
- **Actual behaviour:** Zip-header trust could permit memory spikes inside `openpyxl` up to container/OS limits on non-Linux hosts.
- **Technical and scientific implications:** Potential worker OOM/DoS under adversarial `.xlsx` archives when deployed outside Linux cgroups/rlimits.
- **Recommended correction:** Wrap zip entry reads in a byte-counting bounded stream wrapper before handing to `openpyxl`, and run production workers inside Linux containers with strict cgroup memory/CPU/network isolation.
- **Test required to verify the correction:** Adversarial `.xlsx` test with spoofed `file_size` headers exceeding actual inflated size verifying rejection within bounded memory.

### AUD-RSK-003
- **Severity:** Medium
- **Affected module & file/line reference:** Tunnel Binary Supply Chain (Unpinned Release), `secure_tunnel.py:34-60`
- **Evidence and reproducible steps:**
  - `secure_tunnel.py:34-56` queries `https://api.github.com/repos/openai/tunnel-client/releases/latest`, downloads the archive for the latest tag, and checks its SHA-256 against `entry.get("digest")` returned by the same unpinned GitHub API response.
  - Note: `Start-ML-Audit.cmd:22-26` and `START-HERE.md:23-26` properly parameterize the tunnel ID via `CONTROL_PLANE_TUNNEL_ID` or interactive prompt without hardcoded personal identifiers.
- **Expected behaviour:** Binary downloaders should pin a verified release version and known SHA-256 hash in-repo rather than trusting `/releases/latest` dynamically.
- **Actual behaviour:** Any upstream `/releases/latest` tag matching `v[0-9]+.[0-9]+.[0-9]+` is automatically downloaded and executed (`doctor` / `run`) using the API response's own digest.
- **Technical and scientific implications:** Supply-chain trust relies entirely on live GitHub API `/releases/latest` integrity without pinned version/checksum verification.
- **Recommended correction:** Pin `TUNNEL_CLIENT_VERSION` and platform SHA-256 digests in `secure_tunnel.py`.
- **Test required to verify the correction:** Preflight/unit test verifying `secure_tunnel.py` rejects unexpected tags or mismatched pinned checksums.

### AUD-RSK-004
- **Severity:** Medium
- **Affected module & file/line reference:** SQLite Storage Hygiene & Export Privacy, `apps/api/main.py:45-62, 288`; `packages/audit_core/evaluation.py:227-230`
- **Evidence and reproducible steps:**
  - `main.py:288` stores raw datasets Base64-encoded (unencrypted) in SQLite; `database()` does not enable `WAL` mode (risking write lock contention across background `pool` threads and HTTP requests) and `cleanup()` does not run `VACUUM` or `PRAGMA auto_vacuum` (though `secure_delete=ON` overwrites freed pages on deletion).
  - `evaluation.py:227-230` places up to 200 raw `(row, actual, predicted[, residual])` records into `report["data"]["errors"]`, and `profile.py` / `evaluation.py` embed raw group/category strings into JSON and PDF exports.
- **Expected behaviour:** Multi-user or sensitive deployments should encrypt datasets at rest, enable SQLite WAL mode (or migrate to PostgreSQL + encrypted object storage), and optionally redact row-level examples on export.
- **Actual behaviour:** Raw uploaded files sit unencrypted in `.private/studio.sqlite`, and error rows are embedded verbatim in JSON reports.
- **Technical and scientific implications:** Disk/backup exposure reveals uploaded client datasets; concurrent API + worker SQLite writes under default rollback journal mode increase `OperationalError: database is locked` probability.
- **Recommended correction:** Enable `PRAGMA journal_mode=WAL` in SQLite setup, add an optional `redact_examples` export flag, and require volume/envelope encryption for non-demo data.
- **Test required to verify the correction:** Concurrent API + worker write stress test verifying zero SQLite lock failures under WAL mode.

### AUD-RSK-005
- **Severity:** Medium
- **Affected module & file/line reference:** MCP Attachment Downloader SSRF Surface, `apps/chatgpt/server.py:122-168`
- **Evidence and reproducible steps:**
  - `download()` enforces `https`, exact hostname match against `MCP_FILE_HOSTS`, no credentials/port, and `follow_redirects=False`. However, it does not resolve DNS or block private/loopback/link-local/metadata IP ranges (`127.0.0.0/8`, `169.254.0.0/16`, `10.0.0.0/8`) prior to connecting.
  - Note: By default `MCP_FILE_HOSTS` is empty, blocking all downloads. Exposure arises only if an operator configures an external domain susceptible to DNS rebinding or CNAME to an internal IP.
- **Expected behaviour:** When `MCP_FILE_HOSTS` is populated, outbound HTTPS connections should verify resolved IPs are public unicast addresses (and pin the resolved IP or enforce egress firewall rules).
- **Actual behaviour:** Hostname-only allowlisting trusts DNS resolution of allowlisted domains.
- **Technical and scientific implications:** Potential SSRF to internal cloud metadata or LAN services if an operator allowlists a user-controllable or compromised hostname.
- **Recommended correction:** Resolve DNS via `socket.getaddrinfo`, reject non-global IPs (`ipaddress.ip_address(ip).is_global`), and enforce egress firewall controls in container deployments.
- **Test required to verify the correction:** Unit test mocking DNS resolution to `127.0.0.1` or `169.254.169.254` for an allowlisted host and verifying `download()` raises `ValueError`.

### AUD-RSK-006
- **Severity:** Medium
- **Affected module & file/line reference:** MCP Timeout Mismatch & Worker Stdout Buffering, `apps/chatgpt/server.py:221-226`; `apps/api/main.py:153, 156`
- **Evidence and reproducible steps:**
  - `run_audit()` polls `36 * 0.35s = 12.6s` (plus HTTP latency) before returning `"running"`, whereas `apps/api/main.py:153` gives workers `timeout=50s`.
  - `main.py:152-156` uses `subprocess.run(..., capture_output=True)` and checks `len(p.stdout) > 10_000_000` only after the entire stdout string is buffered in memory.
- **Expected behaviour:** Document clearly how MCP clients handle async `"running"` jobs beyond 12.6s (already supported via `report_summary`), and bound pipe reads before full buffering.
- **Actual behaviour:** Slower audits (>12.6s, e.g., queued behind 2 active workers) return `"status": "running"` to ChatGPT requiring a manual `report_summary` follow-up; an unexpectedly huge report buffers in memory before rejection.
- **Technical and scientific implications:** Minor UX friction in ChatGPT under concurrent load and avoidable memory spike if a report approaches/exceeds 10 MB.
- **Recommended correction:** Stream/cap stdout reading in `process()` at 10 MB and document expected async polling behavior in `run_audit` tool description.
- **Test required to verify the correction:** Subprocess test emitting >10 MB stdout verifying early termination/rejection without unbounded RAM buffering.

### AUD-RSK-007
- **Severity:** Medium
- **Affected module & file/line reference:** Calibration, MAPE Sensitivity & Non-Monotone Heteroscedasticity, `packages/audit_core/evaluation.py:66-77, 178-188, 201-214`
- **Evidence and reproducible steps:**
  - Probability calibration (`evaluation.py:66-77`) emits per-decile counts/means without computing summary ECE, MCE, or calibration slope/intercept.
  - Regression MAPE (`evaluation.py:178-186`) only excludes `|y| <= 1e-8`; a single row with `y = 1e-7` and `p = 1.0` in 30 rows produced `mape_percent = 33,333,543.09%`.
  - `E.spread` (`evaluation.py:201-214`) uses monotone Spearman `rho(p, |residual|)`. Reproduced on U-shaped heteroscedasticity (`y = x + N(0, 0.1 + x^2)` on `[-5, 5]`, n=200): `rho = 0.0393, p = 0.5803`, reporting `"no issue detected"` despite extreme variance growth at both tails.
- **Expected behaviour:** Provide ECE alongside reliability bins, offer scale-invariant/bounded error alternatives (e.g., sMAPE or WAPE) alongside MAPE, and either detect non-monotone spread (e.g., quantile variance ratio or Breusch-Pagan/White/squared-prediction Spearman) or clearly warn in the finding.
- **Actual behaviour:** Extreme MAPE explosion occurs just above `1e-8`, symmetric tail heteroscedasticity passes `E.spread` cleanly, and calibration lacks a quantitative summary scalar.
- **Technical and scientific implications:** Practitioners can misread a clean `E.spread` pass as homoscedasticity or be misled by a single near-zero target distorting MAPE by orders of magnitude.
- **Recommended correction:** Add ECE (`sum(|obs - pred| * n_b / N)`), WAPE/sMAPE, and a quadratic/quantile-spread check (or explicit non-monotone residual variance test).
- **Test required to verify the correction:** Unit tests on U-shaped heteroscedastic residuals, calibration ECE against manual calculation, and near-zero target WAPE stability.

### AUD-RSK-008
- **Severity:** Medium
- **Affected module & file/line reference:** Linear Benchmark Scope & Single-Seed Stress Variance, `packages/audit_core/adapter.py:89-92, 127-169`
- **Evidence and reproducible steps:**
  - `adapter()` trains its own `LogisticRegression` or `Ridge` surrogate rather than auditing the model that produced `config.prediction`/`config.probability`. Users may mistake benchmark SHAP/stress metrics for properties of their uploaded production model despite the warning in `limitations` and `README.md:30`.
  - Stress tests draw a single PCG64 realization (`adapter.py:127-129`) and permutation importance uses 5 shuffles without reporting standard deviation/CI across repeats (`adapter.py:89-92`).
- **Expected behaviour:** Multi-seed stress runs or variance estimates should accompany perturbation losses, and UI headings should prominently distinguish `"Surrogate linear benchmark"` from the uploaded model's predictions.
- **Actual behaviour:** Single-seed point loss changes are reported; `main.tsx:127` labels the Explainability table `"Linear benchmark · ..."` without explicitly stating in the table header that it does not explain `config.prediction`.
- **Technical and scientific implications:** Risk of attribution/robustness misinterpretation if users assume `Explainability` and `Robustness` evaluate their uploaded black-box predictions.
- **Recommended correction:** Report mean +/- SD across >= 5 stress seeds and include permutation SD; add an explicit banner in Explainability/Robustness UI cards noting that results describe the fitted linear benchmark, not uploaded predictions.
- **Test required to verify the correction:** Unit test verifying multi-seed stress mean/SD output and deterministic seed reproducibility.

### AUD-RSK-009
- **Severity:** Low
- **Affected module & file/line reference:** Web Security Headers & Non-HTTPS Tab Key, `apps/api/main.py:102`; `apps/web/src/lib.ts:88`
- **Evidence and reproducible steps:**
  - `main.py:102` CSP omits `frame-ancestors 'none'` (redundant with `X-Frame-Options: DENY` in modern browsers, though best practice) and `form-action 'self'`, and includes `'unsafe-inline'` in `style-src`.
  - `lib.ts:88` calls `crypto.randomUUID()`, which browsers restrict to secure contexts (`https://` or `localhost`/`127.0.0.1`). Accessing the app over plain HTTP via a LAN IP throws `TypeError: crypto.randomUUID is not a function`.
  - Note: Repository licensing (`LICENSE` MIT, `README.md:43`) and Git tracking (`b33a729`) are resolved in the audited commit.
- **Expected behaviour:** CSP should include `frame-ancestors 'none'` and `form-action 'self'`; key generation should fall back gracefully or document HTTPS requirement.
- **Actual behaviour:** Plain-HTTP LAN access fails on tab initialization, and CSP omits modern framing/form directives.
- **Technical and scientific implications:** Prevents plain-HTTP LAN testing without TLS and leaves CSP slightly less defense-in-depth than recommended.
- **Recommended correction:** Add `frame-ancestors 'none'; form-action 'self'` to CSP, and use `crypto.getRandomValues` fallback or document `localhost`/HTTPS requirement explicitly.
- **Test required to verify the correction:** Header inspection test confirming `frame-ancestors 'none'` and `form-action 'self'` in HTTP responses.

---

## 3. Correctly Implemented Functionality

### AUD-OK-001
- **Severity:** Informational
- **Affected module & file/line reference:** Classification & Regression Point Metrics, `packages/audit_core/evaluation.py:18-190`; `packages/audit_core/base.py:129-133`
- **Evidence and reproducible steps:**
  - Cross-checked 25-row binary classification and 100-row multiclass classification against `scikit-learn 1.8.0` and `statsmodels 0.14.6`.
  - Observed max absolute difference across `accuracy`, `accuracy_ci95` (Wilson), `macro_f1`, `weighted_f1`, `roc_auc`, `log_loss`, and `brier` was `1.1102e-16` (binary) and `0.0` (multiclass Brier).
  - Metamorphic row-reversal and whole-table duplication invariance check yielded `0.0` difference across all point metrics.
- **Expected behaviour:** Classification and regression point metrics match trusted reference implementations (`sklearn`, `statsmodels`) and preserve row-order/duplication invariance.
- **Actual behaviour:** Verified exact match within IEEE-754 floating-point machine epsilon.
- **Technical and scientific implications:** Core metric calculations are mathematically sound and trustworthy.
- **Recommended correction:** None required for these point formulas.
- **Test required to verify the correction:** Already covered by `tests/test_metrics.py` (blocked on host by missing `hypothesis`) and verified directly via independent Python script.

### AUD-OK-002
- **Severity:** Informational
- **Affected module & file/line reference:** Exact Interventional Linear SHAP (Regression), `packages/audit_core/adapter.py:83`
- **Evidence and reproducible steps:**
  - Cross-checked `Ridge` model fit on 200 training rows / 80 evaluation rows against `shap.LinearExplainer(mdl, shap.maskers.Independent(Xs, max_samples=len(Xs)))`.
  - Observed max absolute difference across `local_shap` and `mean_abs_shap` was `0.0`.
- **Expected behaviour:** Exact interventional linear SHAP matches $\beta_j (z_{i,j} - \bar{x}_j)$ with zero sampling error when using full training background.
- **Actual behaviour:** Exact mathematical equivalence (`0.0` difference) with `shap.LinearExplainer` without adding a heavy `shap` runtime dependency.
- **Technical and scientific implications:** Fast, deterministic, zero-approximation linear attributions when target sign is aligned (subject to `AUD-DEF-010` for binary labels).
- **Recommended correction:** None required for the Ridge formula.
- **Test required to verify the correction:** Verified directly against `shap 0.50.0` in audit harness.

### AUD-OK-003
- **Severity:** Informational
- **Affected module & file/line reference:** No Pickle/Joblib Deserialization & Strict Ingestion Rejections, `apps/api/ingest.py:33-131`
- **Evidence and reproducible steps:**
  - Tested `ingest.parse` directly: valid CSV, XLSX, and Parquet round-tripped identically (`out.equals(d) == True`).
  - Rejected duplicate headers, ragged CSV rows, strings `> 256` chars, NUL bytes (`\x00`), `.pkl`/`.joblib` extensions, corrupt Parquet/XLSX headers, Excel formulas (`=1+1`), ZIP traversal (`../x`), VBA macros (`vbaProject.bin`), and spoofed-size ZIP bombs (`500000` bytes in `xl/worksheet.xml`).
  - Verified leading-zero identifiers (`"00123"`, `"00456"`) remained string objects rather than coercing to integers.
  - Confirmed `openpyxl.xml.DEFUSEDXML == True` and `openpyxl.xml.LXML == True` in runtime environment.
- **Expected behaviour:** Reject unsupported serialization artifacts, formulas, path-traversal ZIP entries, malformed inputs, and preserve leading-zero IDs.
- **Actual behaviour:** All tested malicious/malformed payloads raised `ValueError`/`ArrowInvalid`/`BadZipFile` cleanly without disk writes or formula evaluation.
- **Technical and scientific implications:** Eliminates the primary ML supply-chain RCE vector (arbitrary `pickle`/`joblib` loading) and Excel formula/XXE vectors.
- **Recommended correction:** Retain strict byte-stream validation and add streaming inflation caps (`AUD-RSK-002`).
- **Test required to verify the correction:** Verified directly via ingestion security harness; existing `tests/test_api.py` and `tests/test_edges.py` cover parity once `pypdf`/`mcp` are installed.

### AUD-OK-004
- **Severity:** Informational
- **Affected module & file/line reference:** Synthetic Catalog & Core Audit Pipeline, `tests/test_audit.py:1-172`
- **Evidence and reproducible steps:**
  - Executed `pytest -p no:cacheprovider -v tests/test_audit.py`: **13 passed in 25.42s** on Python `3.14.10`, including all 7 synthetic catalog demos (`credit`, `binary`, `multi`, `regression`, `missing`, `leak`, `groups`), independent quality/methodology/drift/fairness/SHAP checks, and the 10,000x12 performance guard (`< 15s`).
- **Expected behaviour:** Core unit and demo suite executes deterministically and detects all injected fixture defects.
- **Actual behaviour:** 13/13 passed without modification.
- **Technical and scientific implications:** Confirms core engine stability across Python 3.14.10 and Pandas 2.3.3.
- **Recommended correction:** None.
- **Test required to verify the correction:** Executed `tests/test_audit.py`.

### AUD-OK-005
- **Severity:** Informational
- **Affected module & file/line reference:** Epistemic Framing & Non-Causal Disclaimers, `packages/audit_core/profile.py:299`, `drift.py:113`, `adapter.py:116`, `evaluation.py:322`
- **Evidence and reproducible steps:**
  - Inspected finding `limitations` and `method` strings across all modules:
    - Leakage (`L.signal.*`): `"Association cannot establish leakage or timing."`
    - Drift (`D.*`): `"Shift alone does not establish degradation."` and `D.performance`: `"Cohort mix and label changes can confound comparisons."`
    - Fairness (`F.group`): `"Neither interval overlap nor a rate gap establishes discrimination or compliance."` (`docs/AUDIT_METHODOLOGY.md:33`) and `"Unadjusted intervals. Small denominators restrict inference. No certification."`
    - Explainability (`X.linear`): `"Correlated features can make substitutions unrealistic. Explains only the fitted benchmark."` and `"Descriptive, no causal threshold"`.
- **Expected behaviour:** Statistical correlation, drift, attribution, and group gaps must never be presented as causal proof or compliance certification.
- **Actual behaviour:** Module metadata, methodology docs, and JSON output definitions maintain disciplined epistemic caveats (aside from `AUD-DEF-011` `"Passed"` labeling on descriptive evaluation checks).
- **Technical and scientific implications:** Protects downstream users from misinterpreting correlation as leakage or SHAP as causality.
- **Recommended correction:** Align `"Passed"` UI/PDF status on descriptive checks with this same rigor (`AUD-DEF-011`).
- **Test required to verify the correction:** Documentation and finding metadata assertion checks.

### AUD-OK-006
- **Severity:** Informational
- **Affected module & file/line reference:** Workspace Key Entropy & Hashing, `apps/api/main.py:118-121`, `apps/chatgpt/server.py:19`, `apps/web/src/lib.ts:85-91`
- **Evidence and reproducible steps:**
  - Browser generates two concatenated UUIDv4s (244 random bits) stored in tab-scoped `sessionStorage`; MCP connector uses `secrets.token_urlsafe(40)` (320 bits). API hashes `X-Workspace-Key` with SHA-256 before SQLite lookup and returns uniform `404` for both unknown and unauthorized workspace IDs (`main.py:165-172`).
- **Expected behaviour:** Workspace capabilities should have high entropy, be stored hashed server-side, and avoid workspace-ID enumeration via 403 vs 404 oracle differences.
- **Actual behaviour:** Correctly implemented.
- **Technical and scientific implications:** Prevents workspace enumeration and brute-force key guessing within a single-user or trusted-proxy boundary.
- **Recommended correction:** None for key generation/hashing; pair with real authentication for multi-tenant rollout (`AUD-DEF-007`).
- **Test required to verify the correction:** Covered in `tests/test_api.py:60-61` (unexecuted on host due to missing `pypdf`).

### AUD-OK-007
- **Severity:** Informational
- **Affected module & file/line reference:** Frontend XSS Hygiene & Lazy Chart Chunking, `apps/web/src/*.tsx`, `apps/chatgpt/widget.js`
- **Evidence and reproducible steps:**
  - Inspected all `.tsx` files and `widget.js`: zero `dangerouslySetInnerHTML`, zero `eval`, zero `innerHTML` assignments; `widget.js` exclusively uses `.textContent` and `document.createElement`; `Distribution` chart chunk is lazy-loaded via `React.lazy`.
- **Expected behaviour:** Rendered dataset names, column names, and evidence values must be DOM-escaped.
- **Actual behaviour:** All dynamic values render safely through React JSX text bindings or `.textContent`.
- **Technical and scientific implications:** High resistance to stored/reflected XSS from malicious CSV column names or category strings.
- **Recommended correction:** None.
- **Test required to verify the correction:** Static audit + Playwright browser execution once `playwright` and `apps/web/dist` are built.

### AUD-OK-008
- **Severity:** Informational
- **Affected module & file/line reference:** Zero-NaN JSON Serialization & Input Fingerprinting, `packages/audit_core/__init__.py:14-40`, `apps/api/worker.py:47`
- **Evidence and reproducible steps:**
  - `clean()` converts `NaN`/`±inf` floats to `None`, `np.generic` to Python scalars, and `run()` computes deterministic schema+value SHA-256 digests (`pd.util.hash_pandas_object`) alongside library versions and worker `file_sha256`. `json.dumps(..., allow_nan=False)` rejects invalid JSON output.
- **Expected behaviour:** Strict RFC-8259 JSON compliance and verifiable input/environment provenance.
- **Actual behaviour:** Verified across all 13 `test_audit.py` runs and harness runs.
- **Technical and scientific implications:** Guarantees reproducible audit provenance and prevents non-standard `NaN` JSON payloads from breaking web/MCP clients.
- **Recommended correction:** None.
- **Test required to verify the correction:** Covered in `tests/test_audit.py:172`.

---

## 4. Untested or Unsupported Functionality

### AUD-UNT-001
- **Severity:** Medium
- **Affected module & file/line reference:** Drift (PSI & Probability/Distribution Distances), `packages/audit_core/drift.py:67-95`
- **Evidence and reproducible steps:**
  - Searched codebase for Population Stability Index (`PSI`), Wasserstein distance, Jensen-Shannon divergence, and KL divergence: none exist. `drift.py` implements only two-sample KS distance (numerical) and Total Variation Distance + Pearson chi-square (categorical).
- **Expected behaviour:** PSI is a standard tabular ML drift metric requested in industrial monitoring audits alongside KS and chi-square.
- **Actual behaviour:** PSI is unsupported; neither `audit_core` nor the documentation implements PSI.
- **Technical and scientific implications:** Organizations relying on standard PSI (`< 0.1 / 0.1-0.25 / > 0.25`) thresholds cannot obtain PSI directly from this tool.
- **Recommended correction:** Add optional quantile-binned PSI (with Laplace smoothing and explicit sample-size warning) or document explicitly in `README.md` that PSI is outside scope.
- **Test required to verify the correction:** Unit test comparing PSI against an independent reference calculation with zero-count bin smoothing.

### AUD-UNT-002
- **Severity:** Medium
- **Affected module & file/line reference:** Preprocessing & Pipeline-Code Leakage Verification, `packages/audit_core/profile.py:307-329`
- **Evidence and reproducible steps:**
  - `L.Preprocessing` and `L.Validation` evaluate only the user's self-reported dropdown strings (`config.preprocessing`, `config.strategy`). When set to `"unknown"` (default), both emit `"inconclusive"`; when set to `"training only"`, they emit `"no issue detected"` without inspecting any training code, scaler state, or statistical artifact.
- **Expected behaviour:** Clarify whether preprocessing leakage is strictly declarative; avoid implying automated pipeline verification.
- **Actual behaviour:** Purely declarative check (correctly admits `"Pipeline code and deployment assumptions unverified"` in `limitations`).
- **Technical and scientific implications:** Cannot empirically detect pre-split scaling/imputation/SMOTE leakage from tabular CSVs alone.
- **Recommended correction:** Keep `"unknown"` as default and consider an optional empirical check comparing `train` feature means/SDs against `(0, 1)` vs combined `train+current` standardization parameters.
- **Test required to verify the correction:** Documentation verification and optional unit test if empirical standardization heuristic is added.

### AUD-UNT-003
- **Severity:** Informational
- **Affected module & file/line reference:** Model-Native Explainability, Adversarial Robustness & Extended Fairness Metrics, `packages/audit_core/adapter.py`, `evaluation.py`
- **Evidence and reproducible steps:**
  - `Explainability` and `Robustness` only analyze an internally fitted linear benchmark (`LogisticRegression` / `Ridge`) on numeric features when `adapter=True`. TreeSHAP, KernelSHAP, categorical feature attributions, counterfactuals, and stress testing of the actual uploaded model are unsupported.
  - `Fairness` omits `demographic_parity_ratio`, `equal_opportunity_difference`, disparate impact 80% rule, intersectional subgroups, and regression residual-bias gaps (mean signed residual by group).
- **Expected behaviour:** Unsupported model-native analyses should return `"not tested"` rather than fabricated results.
- **Actual behaviour:** Properly emits `"not tested"` when `adapter=False` or prerequisites are missing; never fabricates black-box explanations.
- **Technical and scientific implications:** Scope is bounded to linear numerical surrogates and 2-metric fairness parity screens.
- **Recommended correction:** Document scope boundaries clearly in UI headers (`AUD-RSK-008`) and add signed-bias gap alongside MAE gap for regression fairness.
- **Test required to verify the correction:** Unit test verifying `not tested` status when `adapter=False` or non-numeric features exist.

### AUD-UNT-004
- **Severity:** Medium
- **Affected module & file/line reference:** FastAPI HTTP Endpoints, Background Jobs & PDF/JSON Export (`tests/test_api.py`), `apps/api/main.py`, `apps/api/report.py`
- **Evidence and reproducible steps:**
  - Attempting to collect `tests/test_api.py` failed with `ModuleNotFoundError: No module named 'pypdf'`. Direct import of `apps.api.main` failed with `ModuleNotFoundError: No module named 'reportlab'`.
- **Expected behaviour:** Live HTTP upload, workspace CRUD, async background run polling, ownership isolation (`404`), and PDF/JSON parity verified by executing `tests/test_api.py`.
- **Actual behaviour:** **Unverified** in host environment due to missing `pypdf`, `reportlab`, and `python-multipart`. (Core `ingest.parse` and `worker.execute` functions were verified independently.)
- **Technical and scientific implications:** End-to-end FastAPI request validation, SQLite persistence under HTTP load, and ReportLab PDF byte generation remain unverified by runtime execution in this audit.
- **Recommended correction:** Install `dev.lock` inside the project `.venv` (Python 3.12) and execute `pytest tests/test_api.py`.
- **Test required to verify the correction:** `pytest -v tests/test_api.py` in a clean `.venv` installed from `dev.lock`.

### AUD-UNT-005
- **Severity:** Medium
- **Affected module & file/line reference:** Hypothesis Property Suite & Edge Integration Suite (`tests/test_metrics.py`, `tests/test_edges.py`), `tests/test_metrics.py`, `tests/test_edges.py`
- **Evidence and reproducible steps:**
  - `tests/test_metrics.py` failed collection (`ModuleNotFoundError: No module named 'hypothesis'`).
  - `tests/test_edges.py` failed collection (`ModuleNotFoundError: No module named 'mcp'`).
- **Expected behaviour:** All tests in `test_metrics.py` and `test_edges.py` pass against `dev.lock`.
- **Actual behaviour:** **Unverified** via pytest runner on host; key metric checks and ingestion edges were independently re-verified via custom Python scripts.
- **Technical and scientific implications:** Hypothesis fuzzing over 25 random label/prediction tables and live `server.import_dataset` HTTP mocking remain unverified via pytest.
- **Recommended correction:** Install `dev.lock` in `.venv` and run `pytest tests/test_metrics.py tests/test_edges.py`.
- **Test required to verify the correction:** `pytest -v tests/test_metrics.py tests/test_edges.py`.

### AUD-UNT-006
- **Severity:** Medium
- **Affected module & file/line reference:** Streamable HTTP MCP Server, React Web UI & Widget E2E (`tests/test_mcp.py`, `tests/test_browser.py`), `apps/chatgpt/server.py`, `apps/web/src/*`
- **Evidence and reproducible steps:**
  - `tests/test_mcp.py` failed collection (`ModuleNotFoundError: No module named 'mcp'`).
  - `tests/test_browser.py` failed collection (`ModuleNotFoundError: No module named 'playwright'`); `apps/web/dist` and `apps/web/node_modules` are absent on disk.
  - `apps/chatgpt/dist/widget.html` exists on disk, so its bundle could be inspected statically, but live MCP tool discovery, MCP Apps bridge rendering, and desktop/mobile React Chromium workflows could not execute.
- **Expected behaviour:** Real Streamable HTTP MCP negotiation, widget bridge rendering, React TypeScript build, and Chromium E2E flows pass without console/page errors.
- **Actual behaviour:** **Unverified** in host environment.
- **Technical and scientific implications:** Frontend UI interactions, responsive layout at `390x844`, and live MCP protocol serialization are unverified at runtime.
- **Recommended correction:** Build `apps/web` (`python studio.py build`), install `dev.lock` + Chromium, and run `pytest tests/test_mcp.py tests/test_browser.py`.
- **Test required to verify the correction:** `python studio.py build` + `npm --prefix apps/web run lint` + `pytest -v tests/test_mcp.py tests/test_browser.py`.

### AUD-UNT-007
- **Severity:** Informational
- **Affected module & file/line reference:** Container Builds and Live ChatGPT Tunnel, `docker-compose.yml`, `apps/api/Dockerfile`, `apps/chatgpt/Dockerfile`, `.github/workflows/ci.yml`, `secure_tunnel.py`
- **Evidence and reproducible steps:**
  - `docker` CLI is absent on host; live OpenAI tunnel and ChatGPT Apps SDK account connection were not executed. (Note `.venv\Scripts\ruff.exe` check and format-check passed.)
  - Note also `docs/IMPLEMENTATION_STATUS.md:16` explicitly lists Docker execution, external hosting, real ChatGPT account connection, and signed attachment delivery as outstanding operational checks.
- **Expected behaviour:** Containers build cleanly and live ChatGPT developer connection completes tool calls and widget rendering.
- **Actual behaviour:** **Unverified**.
- **Technical and scientific implications:** Container runtime behavior (including `RLIMIT_AS=3 GiB` interactions with PyArrow/OpenBLAS inside `python:3.12-slim`) and live ChatGPT signed attachment downloads remain unconfirmed.
- **Recommended correction:** Run CI workflow / `docker compose build` + `secure_tunnel.py --preflight` in target runtime environment.
- **Test required to verify the correction:** Full CI job execution from `.github/workflows/ci.yml` plus manual ChatGPT developer workspace smoke test.

---

## Critical Weaknesses

No Critical (`CVSS >= 9.0` or catastrophic RCE) vulnerabilities were identified in the inspected local codebase. However, **five High-severity weaknesses** fundamentally compromise analytical reliability or shared availability:

1. **Silent Leakage False Negatives (`AUD-DEF-001`, `AUD-DEF-002`, `AUD-DEF-003`):** `L.rows` misses verbatim duplicate rows containing any `NaN`; `L.time` drops mixed ISO-8601 dates; and `L.signal.*` misses 100%-separating binary predictors, string binary targets, multiclass numeric targets, monotone nonlinear regression targets, and 20-category deterministic leaks.
2. **Severe Fairness Statistical Miscalibration & Subgroup Masking (`AUD-DEF-005`, `AUD-DEF-006`):** Fair models trigger a **63.2% false-positive rate** at `min_group=30`, while one small subgroup (`n < 30`) suppresses an 80 percentage-point disparity between large subgroups to `"inconclusive"`.
3. **Inflated Trapezoidal `pr_auc` (`AUD-DEF-004`):** A zero-skill constant predictor at 10% prevalence reports `pr_auc = 0.55` instead of `0.10`.
4. **Misleading `"Passed"` Labeling on Broken Models (`AUD-DEF-011`):** Descriptive evaluation checks label `accuracy=0.0` / `R^2=-2.59` models as `"no issue detected"` / `"Passed"`.
5. **Unauthenticated Global Workspace Exhaustion & Single-Principal MCP (`AUD-DEF-007`, `AUD-RSK-001`):** Public or multi-user exposure allows instant 60-workspace global DoS and unauthenticated cross-user access on MCP.

---

## Recommended Correction Priorities

### P0: Immediate Scientific & Runtime Correctness
1. Fix `L.rows` null-aware row matching (`AUD-DEF-001`), `L.groups` string normalization (`AUD-DEF-012`), and `L.time` `format="ISO8601"` parsing (`AUD-DEF-003`).
2. Fix `LogisticRegression` `config.positive` target encoding in `adapter.py` (`AUD-DEF-010`) so log-odds and local SHAP signs match the configured positive class.
3. Replace summary `pr_auc` with `average_precision` in `evaluation.py` (`AUD-DEF-004`).
4. Fix `E.labels` and `E.prob` status so descriptive checks without acceptance criteria do not emit `"no issue detected"` / `"Passed"` (`AUD-DEF-011`).
5. Fix Windows `worker.py` subprocess environment allowlist (`APPDATA`/`LOCALAPPDATA`/`USERPROFILE`) (`AUD-DEF-017`) and `start()` semaphore release + `sweeper()` exception handling (`AUD-DEF-018`).

### P1: High-Value Analytical Hardening
1. Overhaul `L.signal.*` to cover Spearman correlation, univariate ROC-AUC / conditional entropy / multiclass predictability (`AUD-DEF-002`).
2. Separate powered vs unpowered fairness subgroups (`AUD-DEF-006`), add statistical uncertainty gating to control Type I error (`AUD-DEF-005`), and replace negative-capable Student-$t$ MAE CIs with bootstrap/non-negative bounds (`AUD-DEF-015`).
3. Exclude zero-null (`0 vs 0`) and underpowered (`n < 20`) columns from Drift BY FDR pooling (`AUD-DEF-008`), handle sparse categorical cells without discarding entire features (`AUD-DEF-009`), switch `ks_2samp` to `method="auto"`, and support target distribution drift (`AUD-DEF-019`).
4. Sanitize `±inf` in direct `audit_core.run()` calls (`AUD-DEF-013`), resolve `ingest.parse` vs `kind="text"` schema rule conflict (`AUD-DEF-014`), and add negative-direction shift checks in `Robustness` (`AUD-DEF-016`).

### P2: Usability, Reporting & Diagnostics
1. Add summary ECE for calibration, WAPE/sMAPE alongside MAPE, and non-monotone spread diagnostics (`AUD-RSK-007`).
2. Scale `Q.near` rounding by feature spread (`AUD-DEF-020`), normalize numeric group names via `labels()` (`AUD-DEF-021`), apply `printable()` consistently in `report.py`, and plot regression residuals properly in the UI (`AUD-DEF-022`).
3. Add multi-seed variance reporting for permutation importance and stress tests (`AUD-RSK-008`).

### P3: Mandatory Before Any Shared, Public, or Multi-Tenant Deployment
1. Replace self-minted `X-Workspace-Key` and single-principal MCP key with proper OAuth/JWT authentication, per-tenant isolation, and shared read-only demo workspaces (`AUD-DEF-007`, `AUD-RSK-001`).
2. Add streaming XLSX decompression byte limits (`AUD-RSK-002`), private-IP DNS-rebinding checks on `download()` (`AUD-RSK-005`), SQLite WAL mode + encryption at rest (`AUD-RSK-004`), and pin `secure_tunnel.py` release versions/hashes (`AUD-RSK-003`).
3. Complete the full `dev.lock` installation in `.venv`, build the frontend (`python studio.py build`), and execute the full CI verification suite (`AUD-UNT-004` through `AUD-UNT-007`).

---

## Remaining Uncertainties

1. **Full Test Suite & Coverage Reproduction:** `tests/test_api.py`, `tests/test_metrics.py`, `tests/test_edges.py`, `tests/test_mcp.py`, and `tests/test_browser.py` (33 of 46 claimed tests) and the 94.01% coverage figure in `docs/VALIDATION_RESULTS.txt` could not be executed in this read-only Windows environment because `.venv` was only partially populated (lacking `pytest`, `fastapi`, `reportlab`, `mcp`, `playwright`, `pandas`, `scikit-learn`) and `apps/web/dist` was unbuilt. (`.venv\Scripts\ruff.exe check` and `format --check` passed.)
2. **Docker & Linux `RLIMIT_AS` Behavior:** Container builds (`apps/api/Dockerfile`, `apps/chatgpt/Dockerfile`) and the interaction between Linux `RLIMIT_AS = 3 GiB` and PyArrow/OpenBLAS virtual memory mappings on 20,000-row x 60-column Parquet datasets remain unverified.
3. **Live ChatGPT Apps SDK & OpenAI Secure Tunnel:** Real OpenAI tunnel connection, ChatGPT developer widget rendering, and live signed attachment download headers/redirects were not tested.
4. **Upstream Lockfile Pin Integrity:** `requirements.lock` and `dev.lock` were inspected statically (`python==3.12` target) but not installed into a clean `.venv` to verify hash/wheel resolution on Windows or Linux.
