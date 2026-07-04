# UX & Figma Edge Case Auditor Agent

An intelligent, AI-assisted ReAct agent designed to automatically audit UI design prototypes in Figma. It cross-references interactive design flows against Business Requirements (PRDs/User Stories) and Jacob Nielsen's UX Heuristics to catch omissions, edge cases, and usability issues early in the product lifecycle.

---

## 🚀 Overview & Workflow

The agent operates in a **3-step workflow** to ensure robust, deterministic, and safe evaluation:

1. **Extracting Domain Logic (`extracting_domain_logic`):**
   Parses user stories or PRDs (PDF, DOCX, XLSX, TXT) to compile a structured matrix of happy paths, business rules, and potential hidden edge cases.
   * *Output:* `required_business_matrix.json`

2. **Analyzing UI Topology (`analyzing_ui_topology`):**
   Scans the Figma document tree and interactive prototype connections (using the Figma REST API) combined with Vision LLM processing of screens to map coordinates and hotspot links.
   * *Output:* `actual_ui_graph.json`

3. **Auditing Product Logic (`auditing_product_logic`):**
   Determines compliance and detects gaps by comparing the actual UI topology against the required business matrix across three layers:
   * **Layer 1 (Compliance):** Happy path business rules check.
   * **Layer 2 (Coverage):** Edge cases coverage and developer/designer bonus points.
   * **Layer 3 (UX Heuristics):** Usability checks (e.g., dead-ends, review step visibility, escape hatches).
   * *Output:* `audit_report.md` & `storage/audit_issues.json`

---

## 📦 Project Structure

```
.
├── audit-edge-cases-agent/      # Main application package
│   ├── app/                     # Core Agent & Web server code
│   │   ├── agent.py             # Main agent workflow & prompt logic
│   │   ├── fast_api_app.py      # FastAPI server backend & SSE logging
│   │   ├── tools.py             # Registered tools for requirements parsing/audit
│   │   └── static/              # Web dashboard frontend (HTML/CSS/JS)
│   ├── scripts/                 # Core parsing and comparison algorithms
│   │   ├── ui_parser.py         # Figma API connection & UI graph constructor
│   │   ├── auditor_logic.py     # Comparison & markdown report compiler
│   │   └── sanitizer.py         # Local data scrubbing pipeline
│   ├── tests/                   # Load and unit tests
│   ├── pyproject.toml           # Package declarations and dependencies
│   ├── uv.lock                  # Lockfile
│   └── GEMINI.md                # Gemini-assisted development guide
└── README.md                    # Root project documentation
```

---

## ✨ Features

- **Double-Safe Local Sanitization**: Uses a local `sanitizer.py` script to automatically strip email addresses, tokens, and credentials from inputs before they are sent to Cloud LLMs.
- **Interactive Vibe Audit Dashboard**: A web interface featuring:
  - Dynamic interactive layout canvas with zoom & pan controls.
  - Coordinate-based visual hotspots overlaid on Figma screens.
  - Step-by-step progress toast notifications and live audit output.
  - Persistent User Checkpoints: Approve or ignore detected edge cases to prevent repetitive warnings across sessions.

---

## 🛠️ Installation & Local Setup

### 1. Prerequisites
- **Python 3.11+**
- **uv**: Astral's Python package manager ([Installation Guide](https://docs.astral.sh/uv/getting-started/installation/))
- **google-agents-cli**: Google ADK wrapper ([Install Command](https://github.com/google-gemini/agents-cli): `uv tool install google-agents-cli`)

### 2. Configure Environment
Copy the environment template inside the package and configure your API tokens:
```bash
cp audit-edge-cases-agent/.env.example audit-edge-cases-agent/.env
```
Open `audit-edge-cases-agent/.env` and fill in:
- `GEMINI_API_KEY`: Your Google AI Studio API key.
- `FIGMA_ACCESS_TOKEN`: Your Personal Access Token for the Figma REST API (used to fetch the node graphs and layout screenshots).

### 3. Launch Development Server
Navigate to the application subdirectory and install dependencies:
```bash
cd audit-edge-cases-agent
uv sync
```

Launch the local web playground using `agents-cli`:
```bash
agents-cli playground
```
This will open the Interactive Vibe Audit Dashboard locally (typically at `http://127.0.0.1:8000`).

---

## 🔒 Constraints & Safety Rules
- **Read-Only Figma Access**: The agent never alters design documents.
- **Deterministic Evaluation**: Graph mapping and coverage comparisons are implemented via local Python algorithms in `scripts/` instead of prompting to avoid LLM hallucinations.
- **PII Guardrail**: Safe locally, redacting sensitive corporate data prior to any API requests.
