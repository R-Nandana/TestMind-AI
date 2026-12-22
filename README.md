# TestMind AI

**Intelligent Software Testing and Defect Prediction System**

A local-first Python software quality research prototype by Nandana R, combining static analysis, explainable experimental defect-risk modelling, editable test generation, isolated execution design, repository retrieval and version comparison.

> This is a working portfolio MVP, not a production security scanner or a validated real-world defect predictor. The bundled training corpus is synthetic. Use it to demonstrate the engineering and ML pipeline, and replace it with suitable independently labelled data before making benchmark claims.

## Quick start (Windows / VS Code)

Extract this archive, open the **TestMind-AI** folder in VS Code, then run in the integrated PowerShell terminal:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

If PowerShell blocks activation, use the virtual environment directly:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py
```

Open **http://127.0.0.1:8000**. Interactive API documentation: **http://127.0.0.1:8000/docs**. Stop the server with Ctrl+C.

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

Requires Python 3.10+ (tested with Python 3.12), and internet during dependency installation. The default app needs no AI API key or JavaScript build process. The frontend is responsive HTML/CSS/JavaScript, intentionally dependency-free so the Python backend serves everything.

## Interview demonstration

1. Open Code analysis; the built-in Python source loads and is analysed.
2. Explain the four initial findings: mutable default argument, two potentially unguarded divisions and possible out-of-range indexing.
3. Explore the Experimental risk score and sensitivity values. These are model signals, not measured failure probabilities.
4. Open Automated testing, then Run built-in before/after demo. It runs only the bundled trusted fixtures; 4 of 8 pass before correction and 8 of 8 pass after correction. Notice that both can have 100% traced-line coverage: passing through every executable line does not establish correctness.
5. Open Regression analysis and compare the original and corrected source. The static rules are conservative, so guarded operations can still be flagged. A lower rule count is not the same as a confirmed bug fix.
6. Open Model lab and explain grouped train/test splitting, baselines, F1, confusion matrices and why synthetic data is limited.
7. In Code intelligence, ask "mutable default argument" or "division by zero" to retrieve function-level code and rule guidance.
8. Import a local project ZIP, review findings, export JSON/CSV and inspect local analysis history.

## Implemented modules

| Module | Implementation |
|---|---|
| Code analyser | Python AST, twelve rule categories, syntax diagnostics, complexity and source metrics |
| ML risk prediction | Random Forest inference, Logistic Regression and Dummy baselines, optional XGBoost |
| Model lab | Grouped hold-out and cross-validation; accuracy, precision, recall, F1, ROC-AUC, average precision (PR summary), confusion matrices; permutation importance |
| Explainability | Local one-feature replacement sensitivity; optional TreeSHAP when installed and enabled |
| Test generation | AST-derived candidate inputs, editable expected values / exceptions, downloadable Pytest script |
| Test execution | Built-in trusted demo executes immediately; arbitrary uploaded source restricted to Docker container runner |
| Coverage | Approximate bytecode-mapped executed source-line tracing (not branch/statement Coverage.py) |
| Regression | Static finding count comparison by rule and actual before/after fixture tests |
| Project import | ZIP scan (including authorised downloads from GitHub), no extraction/execution |
| Code intelligence | Local TF-IDF retrieval with source references; optional local CodeBERT embedding retrieval; optional consent-gated compatible LLM endpoint |
| Reports | JSON/CSV exports, local SQLite summaries, clear history |
| UI | Responsive light/dark theme, source editor, test workspace, regression comparison, model lab |
| Engineering | FastAPI REST API, Docker configuration, automated unit/API tests, GitHub Actions workflow |

## System design

```mermaid
flowchart TD
  U[Browser workspace] --> A[FastAPI]
  A --> S[AST static analysis]
  A --> M[Scikit-learn model pipeline]
  A --> T[Test candidate generator]
  A --> R[Local retrieval]
  A --> H[SQLite summary history]
  S --> M
  M --> E[Feature sensitivity / optional SHAP]
  T --> D[Isolated Docker runner]
  R --> O[Optional LLM with consent]
  D --> C[Pass fail and line trace]
  E --> U
  C --> U
```

The analysis, prediction, and candidate-generation services are deterministic modules; the application is **not an autonomous multi-agent system**. 

## Dataset and methodology

`data/synthetic_demo.csv` contains 240 paired synthetic examples, representing 12 defect patterns, 10 named groups and buggy/corrected versions. One pair has a semantic issue not directly captured by static rules. These examples were authored for the project; they are not collected from open-source bug repositories.

Features include function counts, conditional counts, loops, complexity, nesting, exception handling, division, indexing, and the twelve rule-count measurements.

A GroupShuffleSplit holds out 2 of 10 groups (48 rows). GroupKFold evaluates only the training partition (192 rows); related examples within one group remain together. **Critical limitation:** the same defect templates appear across multiple groups, so holdout results may be optimistic. There is no claim of external validation or calibrated risk. Use a real project-level independent holdout before production use.

Real measured results from the included synthetic evaluation (see `data/model_evaluation.json`):

| Model | Accuracy | F1 | ROC-AUC | Group CV F1 |
|---|---:|---:|---:|---:|
| Dummy classifier | 0.5000 | 0.0000 | 0.5000 | 0.0000 |
| Logistic Regression | 0.9583 | 0.9565 | 0.9896 | 0.8745 |
| Random Forest | 0.9167 | 0.9091 | 0.9479 | 0.8745 |

The default Random Forest is selected as an instructional tree-based model, not because it outperformed Logistic Regression. Models may differ across library versions. Do not use these demonstration metrics as resume claims of real-world accuracy.

Re-run experiments:

```bash
python scripts/export_dataset.py
python scripts/evaluate.py
```

### Independent dataset path

Use a suitable, licensed dataset of labelled Python source versions; BugsInPy is one possible bug-reproduction benchmark, but dataset acquisition, mapping to file/function labels, project-level splitting and independent evaluation are separate research tasks. No external benchmark has been downloaded or evaluated.

Create a JSONL manifest of source, binary label and project or defect-family group:

```json
{"source":"def f(x):\n    return x / 0", "label":1, "group":"confirmed-project-id"}
```

Export compatible AST feature vectors:

```bash
python scripts/export_dataset.py --manifest dataset.jsonl --output data/verified.csv
```

Set TESTMIND_DATASET to the generated CSV and restart the server. Ensure provenance, label validity, class balance and leakage controls. The exporter does not invent ground truth.

## Executing your own source code securely

Install and start Docker Desktop, then pull the runner image:

```bash
docker pull python:3.12-slim
```

Launch the app directly on your host using `python run.py`. Click Run in Docker after verifying expected outcomes.

The worker uses a read-only root filesystem, no network, dropped capabilities, no-new-privileges, an unprivileged user, memory/CPU/PID limits, small tmpfs and a wall-clock timeout. It does not mount host source or secrets. The API fails closed when Docker or the image is unavailable. Docker is not a perfect security boundary; do not expose this service as a public arbitrary-code execution platform. The test harness cannot guarantee trustworthy results against intentionally adversarial source.

Run the trusted examples without Docker from the command line:

```bash
python -m testmind.runner examples/buggy.py examples/cases.json --trusted-local
python -m testmind.runner examples/fixed.py examples/cases.json --trusted-local
```

**Never use --trusted-local with code you did not write or do not fully trust.** This explicit CLI mode executes source on the host; the normal arbitrary-code API does not use it.

Docker Compose can also launch the dashboard:

```bash
docker compose up --build
```

The dashboard container deliberately does not mount the Docker socket. Its arbitrary-code runner will be unavailable; built-in demos remain functional. Use the direct host-local setup to work with Docker Desktop.

## Optional advanced features

Install advanced packages separately (Torch can be a large download):

```bash
python -m pip install -r requirements-advanced.txt
```

* XGBoost is automatically included in model evaluation if installed.
* Enable SHAP by setting TESTMIND_SHAP=1. If unavailable, the UI explicitly labels the local one-feature replacement method instead.
* Supply an already-downloaded CodeBERT-compatible local model directory in TESTMIND_CODEBERT_MODEL. The retrieval service uses mean-pooled Transformer embeddings, not an untrained defect classifier. It falls back to TF-IDF if embeddings cannot load.
* For optional retrieval-augmented generation, set TESTMIND_LLM_URL to your compatible chat completions endpoint, TESTMIND_LLM_MODEL to the model identifier, and TESTMIND_LLM_KEY if required. The endpoint must be HTTPS or localhost. The UI sends retrieved excerpts and question only after the consent checkbox is checked. Without an endpoint, local retrieval still works. No provider is configured in the delivered project.
* The optional XGBoost, SHAP, CodeBERT, LLM provider and Docker path need verification in your own environment; they were not live-tested in the build environment. The LLM consent gate was tested with a mock.

Use environment variables in PowerShell, for example:

```powershell
$env:TESTMIND_SHAP="1"
$env:TESTMIND_CODEBERT_MODEL="C:\models\codebert"
python run.py
```

## Verification

```bash
python -m unittest discover -s tests -v
node --check testmind/web/app.js
```

The delivered baseline passed 21 automated tests in the build environment, including syntax diagnostics, mutable defaults, defect-risk prediction, test generation, before/after test runs, project ZIP analysis, API routes, history management and consent gating. The original fixture fails four tests; the corrected version passes all eight.

See `data/verification.txt`. JavaScript syntax and the frontend-serving API were checked; no interactive browser QA, live Docker test or hosted deployment was performed here.

## File structure

```
TestMind-AI/
  testmind/
    api.py           FastAPI API and static application
    analyzer.py      AST rules and feature extraction
    ml.py            Grouped ML experiments and inference
    retrieval.py     TF-IDF / optional CodeBERT
    llm.py           Consent-gated configurable LLM
    testgen.py       Test candidates and pytest export
    runner.py        Docker isolation and trusted CLI
    harness.py       Test execution and source line tracing
    storage.py       SQLite history
    demo.py          Trusted examples and confirmed tests
    web/             Dashboard HTML, CSS and JavaScript
  examples/          Buggy and corrected source + expected tests
  scripts/           Dataset exporter and model evaluation
  tests/             Engine and API verification
  data/              Synthetic dataset and actual evaluation output
  .github/workflows/ CI workflow
  requirements.txt
  requirements-advanced.txt
  Dockerfile
  compose.yaml
  run.py
```

## Limitations and future research

This local MVP uses HTML/CSS/JavaScript instead of React, and SQLite instead of MongoDB. No login, OAuth, direct GitHub API authentication, PR review, autonomous agents, PDF report export, public deployment, validated deep defect classifier, branch coverage or real-world benchmark results are included. The ML model can miss semantic defects; static rules produce false positives. Add project-specific independent evaluation, secure authentication and tenant isolation before deploying publicly. Improve the test oracle with explicit requirements, use Coverage.py in the isolated worker and implement dependency-aware test selection. Extend to further languages only after a robust Python baseline.

## Resume-ready description

**TestMind AI – Intelligent Software Testing and Defect Prediction System**

- Built a Python/FastAPI software quality assessment platform integrating AST-based defect identification, machine learning risk scoring, repository-aware retrieval and explainable model predictions.
- Developed automated test generation, Pytest export, regression comparison, and an isolated Docker execution workflow; verified the baseline with 21 automated tests and reproducible synthetic ML experiments.

Do not describe optional integrations or benchmark evaluation as completed until you have enabled and verified them. Be ready to explain each module in an interview.


## Vercel hosted portfolio demo

Import this repository into Vercel as a FastAPI project. The root `app.py` exports the ASGI app. The hosted mode uses ephemeral browser-session history instead of shared SQLite, disables arbitrary code execution and provider-backed LLM calls, and runs only the built-in reviewed regression fixtures. Actual Python AST analysis, scikit-learn risk prediction, test generation, ZIP analysis, TF-IDF retrieval and model metrics run on the backend. Use the local Docker setup for uploaded-code execution. Do not submit confidential code to the public demo.

## Redesigned verification workspace

The redesigned web workspace includes a new overview, responsive light/dark themes, and a runnable requirement-verification example. The checkout requirement specifies a 10% discount for purchases of 1,000 units or more. The original implementation incorrectly excludes exactly 1,000; the corrected implementation passes the same four predefined tests. The website executes only fixed, reviewed code for this demonstration. Its pass/fail indicators apply only to these cases, not to unrestricted software or a full release approval. The desktop monitor, VS Code extension, real-world model validation, mutation testing and ML-driven test prioritization remain future development work.

## Version 2 — local-first live error monitoring

The core deliverable is now the standalone desktop companion, not a website that requires manually uploading code. The Vercel site provides downloads and a live sample editor. Install either or both:

- **Desktop:** [download portable ZIP](https://testmind-ai-five.vercel.app/download/desktop). Extract, install Python 3.10+ with Tk, double-click `Start TestMind.bat` (Windows), or run `python3 -m testmind.desktop.main` (macOS/Linux). Select a project directory; the app rescans changed saved Python files about every 1.5 seconds, reports new/resolved findings, and exports summaries locally.
- **IDE:** [download VSIX](https://testmind-ai-five.vercel.app/download/vscode). VS Code Extensions → … → Install from VSIX. Python must be on PATH or configured with the user-level `testmind.pythonPath` setting. It scans unsaved edits after a 450 ms debounce and publishes Problems diagnostics; approved missing-colon quick fixes are applied to the current document version.
- **Runtime evidence:** Run the program yourself, e.g. `python app.py 2> errors.log`, then attach that log to the desktop app. It tracks appended Python tracebacks and shows exception, file, and line. It does not intercept arbitrary terminal sessions or execute project code.
- **Repairs:** Only unambiguous missing-colon repairs that pass compilation are automated, after explicit review. Other findings show evidence and recommendations; no blanket auto-fixing or guarantees of behavioral correctness.
- **AI:** Optional experimental Random Forest risk ranking on desktop (install the included requirements-ml.txt), existing web model lab, and rule/AST analysis. Synthetic training data is not field-validated. The standalone monitor and IDE extension operate offline and do not upload source; the website sends typed demo code to its API, so avoid private code there.
- **Limits:** Python 3.10+, max 500 Python files, 120 KB each, excludes dependency/cache directories and symlinks. Desktop ZIP requires Python/Tk; not a signed native executable. VSIX is locally installable, not listed in the VS Code Marketplace. No background system service; keep the desktop window open. Full requirement-based test generation/execution remains in the local Docker/web workspace.

Development: run `python -m testmind.desktop.main` or use `python -m unittest discover -s tests -v`. The download endpoints generate packages from the committed sources.
