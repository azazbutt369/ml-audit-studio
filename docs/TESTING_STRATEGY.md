# Validation strategy and results

## Reproduce

Use the repository root and an activated clean Python 3.12 environment. Close manually started servers on ports 8111 and 8112 first.

```bash
python -m pip install -r dev.lock
python studio.py build
python -m playwright install chromium
ruff check apps packages tests sample_data studio.py
ruff format --check apps packages tests sample_data studio.py
npm --prefix apps/web run lint
python -m pytest -q --cov=packages/audit_core --cov=apps/api --cov=apps/chatgpt --cov-report=term-missing --cov-fail-under=80 --durations=5
```

For a local Chromium executable set CHROMIUM_PATH. The browser harness expects both builds. Tests use a temporary SQLite file and fresh loopback service processes. The suite makes no requests to ChatGPT.

## Evidence

The final Linux run completed **46 tests with 46 passes** in 54.81 seconds. Python line coverage was 94.01% across 1,002 executable statements with 60 missed. The core had 492 of 510 covered statements. Browser tests exercise JavaScript through Chromium. These percentages describe Python coverage only. See [captured results](VALIDATION_RESULTS.txt).

The clean environment used Python 3.12.16, Node 24.24.0 and npm 11.21.3. Python dependencies were installed from dev.lock. Both npm ci builds, TypeScript checks, Ruff lint and formatting checks passed. The host Chromium wrapper was missing its executable and Playwright's browser CDN was unavailable. The run used an independently installed @sparticuz/chromium executable with Playwright. No browser binary is distributed.

Four warnings occurred. Two came from a single-class confusion matrix in generated tests. Starlette warned about the future TestClient transport and the MCP dependency emitted a Pydantic settings forward-reference warning. No warnings were suppressed. Docker and live ChatGPT verification remain outstanding.

## Test design

- test_metrics.py compares scores to manual counts and independent expressions, including integrals, loss, calibration support, zero handling, weighted metrics and class order. Hypothesis checks row permutation and whole-table replication while excluding intervals whose denominators change.
- test_audit.py separates the development examples from independently constructed split, group, drift, regression and SHAP fixtures. The linear reconstruction check uses the closed-form ridge solution. A bounded benchmark checks 10,000 by 12 values against a 15-second test budget on the executing host. This budget is a regression guard, not a latency promise.
- test_edges.py covers sparse denominators, invalid roles, missing predictions, group stress, mocked authorized file delivery and every demo through the upload parser. The development missingness fixture was adjusted to inject a shift above the pre-existing effect threshold. No threshold was optimized on acceptance fixtures.
- test_api.py covers three real file formats, rejected inputs, archive and filename validation, ownership, deletion, background processing and PDF/JSON parity.
- test_mcp.py negotiates Streamable HTTP with a real MCP client, reads the HTML resource and calls tools through the server. test_browser.py drives desktop and phone navigation, evidence filtering, CSV ingestion and report downloads. A host harness forwards widget calls to the real MCP endpoint through the MCP Apps bridge.

The suite validates implementation behavior on these inputs. It cannot establish external validity, sensitivity to every type of leakage, a universal false-positive rate or compliance for a particular deployment.

