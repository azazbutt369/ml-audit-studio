# ML Audit Studio

A workbench for inspecting tabular datasets, supplied predictions and validation procedures. The browser and ChatGPT widget use the same FastAPI jobs and Python checks. Start with the synthetic credit example, open an issue and inspect its measurements before changing any thresholds.

## Run locally

Use Python 3.12 and Node.js 24 LTS with npm. Open this folder in VS Code, Antigravity or a terminal. Use an isolated Python environment. On Windows, replace the activation command with `.venv\Scripts\Activate.ps1` in PowerShell.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r dev.lock
python studio.py build
python studio.py web
```

Visit [the studio](http://127.0.0.1:8111). In a second activated terminal run `python studio.py mcp` for the private [MCP endpoint](http://127.0.0.1:8112/mcp). An MCP client must initiate protocol requests. Local use requires no OpenAI key. For containers use `docker compose up --build`. The deployment guide covers runtime limits and unverified environments.

## First audit

1. Open Datasets and select an example or add one evaluation file with optional training and reference files. Upload aligned columns in the same row order within each file. Join separate prediction files to labels by stable ID upstream.
2. In Audit settings map the task and columns. Quality profiling works without a model. For classification choose an explicit positive label for binary scores and parity checks. Select groups only with appropriate permission.
3. Choose modules and thresholds, then run. Select a check for measured evidence and assumptions. Inspect per-class errors, residuals or shifts from the sidebar.
4. Download the evidence PDF or full JSON from Audit reports. Compare another run on the same workspace. Delete private data from Datasets when finished.

CSV must use UTF-8 with a header. XLSX uses the first sheet. Parquet must be flat. Files are limited to 4 MiB, 20,000 rows and 60 columns each. Workspaces are private to the browser tab or the dedicated MCP instance. They expire after 24 hours by default. Export before closing the tab.

## Scope and safety

Use locally or behind a trusted, single-user boundary. Public demonstrations should disable uploads. Authentication, tenancy, external deployment and ChatGPT registration are separate operational work. The optional linear benchmark uses only user-selected numeric training features. It cannot explain or stress-test the unknown model behind an uploaded prediction column. No artifact deserialization or external AI inference occurs.

## Engineering guide

- [Architecture and endpoints](docs/ARCHITECTURE.md)
- [Methods, assumptions and references](docs/AUDIT_METHODOLOGY.md)
- [Synthetic examples](docs/DEMO_GUIDE.md)
- [Validation and coverage](docs/TESTING_STRATEGY.md)
- [ChatGPT and MCP](docs/CHATGPT_INTEGRATION.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Implementation status](docs/IMPLEMENTATION_STATUS.md)
- [Security](SECURITY.md), [contributing](CONTRIBUTING.md) and [licensing](THIRD_PARTY_NOTICES.md)

Licensed under the [MIT License](LICENSE). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for third-party dependency notices.

