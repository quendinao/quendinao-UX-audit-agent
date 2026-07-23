# Figma UI Edge Case Auditor (Agent Package)

This subdirectory contains the main agent package for the **Figma UI & UX Edge Case Auditor**, generated using the Google Agent Development Kit (ADK) and `agents-cli`.

For a high-level overview, architecture diagrams, and dashboard features, see the [Root README](file:///d:/Program/Audit%20Edge%20cases%20agent/README.md).

---

## 📦 Subpackage Directory Structure

```
audit-edge-cases-agent/
├── .agents/                    # Local Agent configuration files
│   └── skills/                 # Custom skill instruction prompts
│       ├── 3-layer-product-auditor/
│       ├── figma-topology-analyzer/
│       └── prd-logic-extractor/
├── app/                        # Core agent code
│   ├── agent.py                # Main workflow graph definition & routing
│   ├── fast_api_app.py         # FastAPI application with endpoints
│   ├── tools.py                # Tool integrations calling local scripts
│   ├── static/                 # Vibe Audit Dashboard web client (HTML/CSS)
│   └── app_utils/              # Typing schemas and telemetry setup
├── scripts/                    # Core algorithms (isolated from LLM)
│   ├── ui_parser.py            # Figma connection & layout graph assembler
│   ├── auditor_logic.py        # 3-Layer discrepancy comparison engine
│   └── sanitizer.py            # Local document sanitization utility
├── tests/                      # Testing suite (unit, integration, eval)
├── pyproject.toml              # Project dependencies & tool configurations
└── GEMINI.md                   # Agent guidelines & commands reference
```

---

## 🛠️ Commands Reference

Use these commands from within the `audit-edge-cases-agent` directory to run, verify, and manage your agent.

### Development & Execution

* **Install dependencies:**
  ```bash
  agents-cli install
  ```
  *(Uses `uv` under the hood to sync the project environment).*

* **Run the local environment:**
  ```bash
  agents-cli playground
  ```
  *Launches the FastAPI server and starts the web-based interactive workspace dashboard at `http://localhost:8000`.*

### Code Quality & Validation

* **Run linting and style checks (Ruff & Ty type check):**
  ```bash
  agents-cli lint
  ```

* **Run all tests:**
  ```bash
  uv run pytest tests/unit tests/integration
  ```

### Evaluations

* **Synthesize multi-turn scenarios:**
  ```bash
  agents-cli eval dataset synthesize
  ```

* **Generate evaluation traces:**
  ```bash
  agents-cli eval generate
  ```

* **Grade evaluation traces:**
  ```bash
  agents-cli eval grade
  ```

---

## 🔒 Security and PII Guardrail

All requirements documents uploaded via the FastAPI endpoints are passed through `scripts/sanitizer.py` before any data is sent to the Gemini API. This ensures that:
- Email addresses are redacted.
- API tokens, passwords, and secrets are detected and removed.
- High-integrity corporate parameters are protected.
