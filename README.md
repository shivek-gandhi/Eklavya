# FinSight AI — evidence-grounded annual-report intelligence

HCLTech AI Hackathon, NIT Kurukshetra · Use Case 2 · FY 2025–26

FinSight compares three NSE-listed IT companies using only the supplied annual reports. It includes a dashboard, configurable comparison chart, natural-language report analyst, original-page evidence explorer, AI/risk research view and CLI evaluation results. The core can run offline after dependency installation: no API key, network access, external financial data, or model download is required in extractive mode.

## Quick start (Windows, Python 3.11–3.13)

Extract the ZIP, open a terminal in `FinSight-AI`, then run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open **http://127.0.0.1:8000** in Chrome/Edge. Alternatively double-click `START_WINDOWS.bat`. If port 8000 is occupied, run `.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8501` and open port 8501.

Linux/macOS: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && python app.py`.

The bundled SQLite database was generated from the included three PDFs. On startup source SHA-256 values are checked; changed PDFs cause re-ingestion. The statement page mappings are specifically for these exact editions and must be revalidated for replacements. Rebuild with `python -m scripts.ingest`. Run `python -m pytest -q` and `python -m scripts.evaluate` (use the venv Python). API schema: `/docs`.

## Architecture

```mermaid
flowchart TD
    A[Original annual-report PDFs] --> B[PyMuPDF physical page extraction]
    B --> C[Known consolidated P&L rows]
    B --> D[Page bounded overlapping chunks]
    C --> E[Decimal unit normalization]
    E --> F[(SQLite facts)]
    D --> G[(SQLite FTS5 BM25)]
    D -. optional .-> H[Sentence Transformers + FAISS]
    I[Question] --> J[Scope and intent router]
    J --> F
    J --> G
    H -. RRF .-> K[Company balanced evidence retrieval]
    G --> K
    K --> L[Quote validation / optional LLM evidence selection]
    F --> M[Deterministic calculations]
    L --> N[Answer / partial / not found]
    M --> N
    N --> O[FastAPI dashboard + original PDF page viewer]
```

- **R1:** 7 extracted financial metrics across two years and three companies (42 rows), plus derived margin and growth (9 rows). Every value links to the original physical PDF page; Wipro INR million ÷ 10 converts to crore. The primary charts use reported consolidated Ind AS data, not adjusted headlines.
- **R2:** deterministic SQL/Decimal for comparable facts; per-company BM25 with synonym expansion and verified contiguous report excerpts for qualitative answers; conservative scope/refusal rules. The analyst also parses FY26 headline workforce counts from original pages with a boundary warning. Narrative output is evidence extraction, not unverified free-form generation.
- Source page rendering uses PyMuPDF directly. Physical page 168 in TCS is printed page 197. The API never trusts a model-produced page number.
- Browser UI: FastAPI + native HTML/CSS/JS/SVG (no CDN). This replaces the roadmap's Streamlit/Plotly stack because Streamlit was absent in the validation environment and a single tested offline app is preferable.


The redesigned application opens directly to the AI analyst. The AI strategy & risks page contains curated source-checked summaries, not generated rankings. Citations are hyperlinks to the original PDF with physical page fragments; page preview is still available in source details. Related question chips submit fresh independent questions, not context-dependent conversation memory. The executive overview and evaluation lab navigation have been removed; regression testing remains available via the CLI.

## Source register

All PDFs supplied by the team in this conversation, fiscal year 2025–26. The acquisition/download date is **unknown** (not the filing date). Official references below are obtained from the covers; exact original acquisition URLs for TCS and Wipro are not supplied. Fill those and actual download dates from team records before submission.

| Report | Filing date | Official reference | Physical pages | Core P&L PDF / printed |
|---|---|---|---:|---|
| TCS Integrated Annual Report 2025–26 | 2026-05-15 | https://www.tcs.com/ | 361 | 168 / 197 |
| Infosys Integrated Annual Report 2025–26 (revised) | 2026-05-30 | https://www.infosys.com/investors/reports-filings/annual-report/annual/documents/infosys-ar-26.pdf | 384 | 288 / 318 |
| Wipro Integrated Annual Report 2025–26 | 2026-06-22 | https://www.wipro.com/investors/annual-reports/ | 561 | 297 / 310 |

Hashes and extraction health are in the app's source register and `data/processed/source_register.json`. All 1,306 pages were processed; 1,298 met the minimum text threshold, 8 flagged low-text pages were not OCRed. 4,627 page-bounded chunks indexed. Raw extraction order can be imperfect for multi-column layouts; source-page image remains authoritative.

## Demo sequence (5 minutes)

1. Company comparison: show 3 companies, normalized revenue and FY25/FY26 chart. Click Wipro PDF p.297 and point at the million unit.
2. Analyst: `Which company had the highest consolidated revenue in FY26?` (TCS; all three sources). Ask `Compare revenue growth for FY26` (Infosys 9.61% highest; values and formula). Ask `TCS revenue minus Infosys` (88,371 crore).
3. Ask `Compare AI strategies disclosed by all three companies` (TCS PDF p.6, Infosys p.3, Wipro p.24). Click evidence, explain lexical retrieval and citation checks.
4. Demonstrate two refusals: `What will be Infosys actual FY2028 revenue?` and `What is Apple FY26 consolidated revenue?`. Explain scope and no guesses.
5. AI strategy & risks: show plain-language risk and mitigation comparisons. Explain optional dense/provider modes honestly. Show CLI test results, `REPORT.md` and team commits.

## Validation and limitations

- 29/29 fixture cases and 39/39 pytest tests passed in the revised runtime; 39/39 citation identity/row or excerpt checks passed. These are not a claim of 100% answer accuracy on unseen questions. The fixture set was used while tuning and is not a held-out benchmark. Run again on your laptop.
- Backend endpoints tested with FastAPI TestClient; actual front-end DOM, chart, ask, evidence image, metric selection and evaluation were smoke-tested in Chromium with a TestClient bridge. Direct local browser navigation was blocked by the sandbox, not verified as a live local browser session here. Windows installation itself was not tested.
- Fallback retrieval uses lexical matching and a limited set of synonyms and known section anchors. A matching quote can still be incomplete or irrelevant, especially for precise narrative questions. Only comparable structured metrics have deterministic numerical validation. Some alternate financial definitions are intentionally refused even when a disclosure exists elsewhere. No full cross-company attrition normalization, broad automated table parsing, multi-turn reasoning or comprehensive qualitative entailment evaluation. Chart data is not hardcoded: regex locates rows on the known audited statement pages. Source row parsing is edition-specific.
- No external web facts used. No predictions or investment advice. No authentication or production security hardening; local use only.

## Failed attempts / changes actually observed

1. Initial AI strategy retrieval missed TCS and returned a generic Wipro industry passage. Added synonym expansion and known report-section search hints; rerun retrieved TCS p.6, Infosys p.3, Wipro p.24.
2. Initial evaluation failed two refusal cases (plural share prices and FY2028 notation). Fixed regex; reran fixtures and pytest successfully.
3. Region-specific revenue originally matched group totals; added known geography and specialized scope guards. Still not comprehensive for every conceivable qualifier.
4. Streamlit and neural/LLM dependencies were unavailable; used installed FastAPI and offline BM25. The optional provider paths have mocked contract tests; live providers and FAISS remain untested. An intermediate code edit caused an indentation error, fixed before tests.
5. Direct Chromium localhost navigation was blocked by sandbox policy. Used browser DOM test with actual backend responses through TestClient; verified UI and rendered original-page image.
6. During the team's Windows startup, installation succeeded but Uvicorn could not bind to port 8000 (WinError 10048). Release the existing server or run on a different port as shown in Quick start; successful restart was not confirmed in the supplied record.

## Team contributions

R1 is the cited, like-for-like financial comparison chart. R2 is report-only natural-language question answering with citations and explicit refusals. The team confirmed shared ownership as follows; individual sentences describe the scope of each member's assigned requirement, not an independently verified division of coding tasks.

### Shivek Gandhi — 123109037 (R2)

Shivek jointly handled the report-grounded question-answering requirement with Kuldeep. Their shared R2 work covers page-aware document chunking, BM25 retrieval and company-balanced evidence selection for narrative questions. His R2 responsibility includes ensuring the analyst retrieves relevant annual-report passages rather than relying on external information.

### Kuldeep — 123109042 (R2)

Kuldeep jointly handled the report-grounded question-answering requirement with Shivek Gandhi. Their shared R2 work covers query routing, cited answers, evidence validation and explicit not-found responses when support is insufficient. His R2 responsibility includes the analyst's reliable operation through configurable LLM-assisted selection and offline fallback.

### Dev Goel — 123107010 (R1)

Dev jointly handled the financial comparison requirement with Sourabh Sahu. Their shared R1 work covers extracting consolidated financial statement rows, matching fiscal years and normalizing INR million values into INR crore. His R1 responsibility includes ensuring the comparison uses consistent reported financial definitions and traceable source figures.

### Sourabh Sahu — 123107029 (R1)

Sourabh jointly handled the financial comparison requirement with Dev Goel. Their shared R1 work covers presenting comparable metrics through interactive charts and tables with original report-page citations. His R1 responsibility includes ensuring the dashboard communicates financial values, units and year selections clearly.

AI assistance: ChatGPT generated and debugged substantial portions of the implementation using the supplied brief, roadmap and PDFs. Core statement pages were visually inspected, data extracted, regression tests executed, and UI DOM smoke-tested during the assisted build. The team should verify the individual responsibility descriptions against actual work before committing; no AI-generated code is attributed solely to an individual. The supplied roadmap is credited as a design reference; open-source packages are credited by name in requirements. No copied project or other team code was used in the assisted build.

## Submission

`REPORT.md` contains a 300-word technical report (body, excluding title). The brief contains contradictory freeze times (4 PM and 6:30 PM); confirm with organizers and submit by the earlier deadline. The supplied project snapshot is not a record of three team hackathon checkpoints. Preserve genuine commits and do not backdate or fabricate checkpoints. Commit the updated README and REPORT.md to your actual team repository and push the current branch to GitHub.

```powershell
git status
git add README.md REPORT.md
git commit -m "Finalize submission documentation"
git push
```

If the folder was extracted from a ZIP and is not a Git working tree, copy these two documents into the actual team repository first. The bundled snapshot is not a live GitHub repository. The PDFs and database are ignored by Git; provide the source PDFs to anyone reproducing the application, as described in the source register.

