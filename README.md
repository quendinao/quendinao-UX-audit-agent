# 🔍 UX & Figma Edge Case Auditor Agent

An intelligent, AI-assisted ReAct agent designed to automatically audit UI design prototypes in Figma. It cross-references interactive design flows against Business Requirements (PRDs/User Stories) and Jakob Nielsen's UX Heuristics to catch omissions, edge cases, and usability issues early in the product lifecycle.

---

## 🚀 Overview & Workflow

The agent operates in a **3-step workflow** to ensure robust, deterministic, and safe evaluation:

```mermaid
graph TD
    A[Raw Requirements: PDF/DOCX/TXT] -->|1. sanitizer.py| B[Sanitized PRD]
    B -->|2. requirement_analysis_node| C[Business Matrix: json]
    D[Figma Design URL] -->|3. ui_parser.py| E[UI Topology Graph: json]
    C -->|4. Compare & Audit| F[auditor_logic.py]
    E -->|4. Compare & Audit| F
    F -->|5. Multi-layer Discrepancies| G[Vibe Audit Dashboard / human checkpoint]
    G -->|6. User Arbitration| H[audit_report.md & audit_issues.json]
```

1. **Extracting Domain Logic (`extracting_domain_logic`):**
   Parses user stories or PRDs (PDF, DOCX, XLSX, TXT) using Gemini models to compile a structured matrix of happy paths, business rules, and potential hidden edge cases.
   * *Output:* [required_business_matrix.json](file:///d:/Program/Audit%20Edge%20cases%20agent/audit-edge-cases-agent/storage/required_business_matrix.json)

2. **Analyzing UI Topology (`analyzing_ui_topology`):**
   Scans the Figma document tree and interactive prototype connections (using the Figma REST API) combined with Vision LLM processing of screens to map coordinates and hotspot links.
   * *Output:* [actual_ui_graph.json](file:///d:/Program/Audit%20Edge%20cases%20agent/audit-edge-cases-agent/storage/actual_ui_graph.json)

3. **Auditing Product Logic (`auditing_product_logic`):**
   Determines compliance and detects gaps by comparing the actual UI topology against the required business matrix across three layers:
   * **Layer 1 (Compliance):** Happy path business rules check.
   * **Layer 2 (Coverage):** Edge cases coverage and developer/designer bonus points.
   * **Layer 3 (UX Heuristics):** Usability checks based on Jakob Nielsen's heuristics (e.g., dead-ends, review step visibility, escape hatches).
   * *Output:* [audit_report.md](file:///d:/Program/Audit%20Edge%20cases%20agent/audit-edge-cases-agent/audit_report.md) & [audit_issues.json](file:///d:/Program/Audit%20Edge%20cases%20agent/audit-edge-cases-agent/storage/audit_issues.json)

---

## 📦 Project Structure

```
.
├── audit-edge-cases-agent/      # Main application package
│   ├── .agents/                 # Local agent configuration files
│   │   └── skills/              # Custom skill instruction prompts
│   │       ├── 3-layer-product-auditor/
│   │       ├── figma-topology-analyzer/
│   │       └── prd-logic-extractor/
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
├── .agents-cli-spec.md          # Project agent specification file
└── README.md                    # Root project documentation
```

---

## ✨ Features

- **Double-Safe Local Sanitization**: Uses a local [sanitizer.py](file:///d:/Program/Audit%20Edge%20cases%20agent/audit-edge-cases-agent/scripts/sanitizer.py) script to automatically strip email addresses, tokens, and credentials from inputs before they are sent to Cloud LLMs.
- **Interactive Vibe Audit Dashboard**: A web interface featuring:
  - Dynamic interactive layout canvas with zoom & pan controls.
  - Coordinate-based visual hotspots overlaid on Figma screens.
  - Step-by-step progress toast notifications and live audit output.
  - **Persistent User Checkpoints**: Approve or ignore detected edge cases to prevent repetitive warnings across sessions.
- **Robust 3-Layer Auditing**:
  - **Compliance Check**: Verifies that every happy path stage in the requirements has a matching UI screen.
  - **Coverage Audit**: Validates that critical edge cases are properly handled.
  - **Usability Heuristics**: Applies Jakob Nielsen's heuristics to catch dead ends, lack of feedback, and missing escape hatches.

---

## 🛠️ Installation & Local Setup

### 1. Prerequisites
- **Python 3.11+**
- **uv**: Astral's Python package manager ([Installation Guide](https://docs.astral.sh/uv/getting-started/installation/))
- **google-agents-cli**: Google ADK wrapper:
  ```bash
  uv tool install google-agents-cli
  ```

### 2. Configure Environment
Copy the environment template inside the package and configure your API tokens:
```bash
cp audit-edge-cases-agent/.env.example audit-edge-cases-agent/.env
```
Open `audit-edge-cases-agent/.env` and fill in:
- `GEMINI_API_KEY`: Your Google AI Studio API key.
- `FIGMA_ACCESS_TOKEN`: Your Personal Access Token for the Figma REST API.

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

## 🖥️ FastAPI App & API Endpoints

The web backend is served by [fast_api_app.py](file:///d:/Program/Audit%20Edge%20cases%20agent/audit-edge-cases-agent/app/fast_api_app.py) which exposes the following API routes:

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| **GET** | `/api/figma-accounts` | Retrieves Figma API credentials and files. |
| **POST** | `/api/figma-accounts` | Registers a Figma access token and files. |
| **DELETE**| `/api/figma-accounts/{id}` | Removes registered Figma configuration. |
| **GET** | `/api/history` | Lists previous audit execution histories. |
| **POST** | `/api/audit/extract-matrix` | Sanitizes the upload file and runs business rule extraction. |
| **POST** | `/api/audit/run-figma-audit` | Connects to Figma API, builds UI graph, and executes the 3-layer discrepancy analysis. |
| **POST** | `/api/audit/ignore-issue` | Registers human arbitration choices to ignore specific audit findings. |

---

## 🔒 Constraints & Safety Rules

- **Read-Only Figma Access**: The agent never alters design documents.
- **Deterministic Isolation**: Graph mapping and coverage comparisons are implemented via local Python algorithms in `scripts/` instead of prompting to avoid LLM hallucinations.
- **PII Guardrail**: Safe locally, redacting sensitive corporate data prior to any API requests.

