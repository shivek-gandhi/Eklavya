# FinSight AI — Implementation Report

**1. Approach.** FinSight AI compares TCS, Infosys and Wipro using their FY2025–26 annual reports. It processes 1,306 PDF pages into 4,627 searchable chunks, combining structured financial analysis with cited extractive question answering.

**2. Tools.** Python, PyMuPDF, regex, SQLite FTS5/BM25, Decimal, FastAPI, Pydantic, HTTPX, JavaScript, HTML/CSS, SVG and pytest support implementation. Optional MiniLM embeddings, FAISS, reciprocal rank fusion, and Groq GPT-OSS, Gemini and Grok integrations support enhanced retrieval and evidence selection.

**3. Constraints.** Limited development time, PDF layout complexity, computing resources, API availability and report-only grounding shaped implementation. Eight low-text pages were flagged without OCR.

**4. Assumptions.** The supplied report editions remain unchanged; consolidated Ind AS statements provide comparable financial metrics. Missing evidence must not be interpreted as zero.

**5. Design decisions.** (i) Separate numerical processing from narrative retrieval; (ii) normalize financial units and calculate deterministically; (iii) preserve physical page provenance; (iv) retrieve evidence independently per company; (v) validate excerpts and evidence identifiers, with explicit abstention and offline fallback.

**6. AI assistance.** ChatGPT helped design, generate, debug, test and document the implementation. Core statement pages were inspected, and extracted values were checked against numerical fixtures and original evidence.

**7. Prior work.** The official challenge brief, FinSight implementation roadmap and three supplied annual reports guided development. Established information retrieval techniques and open-source libraries were used; no other team's implementation was used.

**8. Failed attempts.** Initial strategy retrieval missed TCS and selected generic Wipro evidence; synonyms and section hints improved retrieval. Refusal failures involving plural share prices and FY2028 notation were corrected. Geographic revenue misrouting prompted scope guards. Unavailable Streamlit prompted a native browser interface. Port 8000 conflicts occurred during local startup.

The revised build recorded 39 passing pytest tests, 29 passing regression questions and 39 successful citation checks. These do not establish unseen-question accuracy; live LLM APIs and dense retrieval remain unverified.
