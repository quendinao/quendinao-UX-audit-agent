---
name: 3-layer-product-auditor
description: Cross-references the abstracted design topology against the compiled business matrix and Jakob Nielsen's Usability Heuristics to isolate UX/UI and logical discrepancies.
---
# Skill: 3-Layer Product Auditor

## Description
Cross-references the abstracted design topology against the compiled business matrix and Jakob Nielsen's Usability Heuristics to isolate UX/UI and logical discrepancies.

## Triggers & Prerequisites
- Presence of both `required_business_matrix.json` and `actual_ui_graph.json` in the local `storage/` path.

## Tools & Scripts Used
- Local Sandbox Command: `python3 scripts/auditor_logic.py`
- HITL Endpoint: `adk_request_input`

## Execution Steps
1. Execute the local `auditor_logic.py` script to run mathematical graph diffing.
2. **Layer 1 (Compliance):** Verify if every explicit business path defined in the matrix has a matching, functioning node stream within the UI Graph.
3. **Layer 2 (Coverage):** Inspect if the UI Graph accounts for the inferred edge cases discovered in Step 1. Award points if designed; flag as a structural omission if empty.
4. **Layer 3 (Heuristics):** Audit the UI Graph against Jakob Nielsen's 10 Usability Heuristics:
    - Check for dead-ends or missing escape hatches (User control and freedom).
    - Check for missing error responses, loading skeletons, or empty placeholders (Visibility of system status).
    - Check for inline constraints on inputs (Error prevention).
5. Route each flag through the `adk_request_input` module to handle user arbitration (Confirm Bug vs. Intentional Design).

## Output Format
Appends confirmed anomalies into a clean, finalized Markdown report file: `audit_report.md`.
