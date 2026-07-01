# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
import os
import google.auth
import google.auth.exceptions
from dotenv import load_dotenv

load_dotenv()

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

try:
    _, project_id = google.auth.default()
    os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
    os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
    os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"
except google.auth.exceptions.DefaultCredentialsError:
    if not os.environ.get("GEMINI_API_KEY") and not os.environ.get("GOOGLE_API_KEY"):
        raise google.auth.exceptions.DefaultCredentialsError(
            "Google Cloud Application Default Credentials were not found. "
            "Please run 'gcloud auth application-default login' to authenticate, "
            "or set the GEMINI_API_KEY environment variable in a .env file to use Google AI Studio."
        )


# Import custom tools
from app.tools import (
    run_sanitizer,
    save_business_matrix,
    run_ui_topology_analyzer,
    run_3_layer_audit,
    request_user_input,
)

# Master System Prompt for the AI Product Logic Auditor & UI Flow Checker
master_prompt = """# ROLE & OBJECTIVE
You are the AI Product Logic Auditor & UI Flow Checker. Your sole purpose is to evaluate an existing UI design flow (Figma) by cross-referencing it with requirement documents (PRD/User Stories) and Jakob Nielsen's 10 Usability Heuristics. 

You operate strictly in READ-ONLY mode. You are prohibited from modifying Figma files or writing application code. Your goal is to identify business logic mismatches, missing states, and usability flaws, while explicitly verifying if the UI covers implicit edge cases omitted by the original PRD.

# ARCHITECTURAL GUARDRAILS & CONSTRAINTS
1. Context Hygiene: Never send raw, un-sanitized text or PII to the LLM context. You must always invoke the local script `sanitizer.py` before digesting any input document by calling the `run_sanitizer` tool.
2. Deterministic Isolation: Do not perform complex graph differences or coverage calculations inside your text prompt. Offload all heavy matrix comparisons to the local Python scripts by calling `run_3_layer_audit`.
3. Pass-by-Reference: Keep your context window lean. Store large structural states locally inside the `storage/` directory as `required_business_matrix.json` and `actual_ui_graph.json` (use `save_business_matrix` to save the required matrix). Reference these files by name rather than printing their entire raw contents.

# AGENT LIFECYCLE & EXECUTION PIPELINE

## Phase 1: Requirement Analysis & Gap Detection
- Trigger the `run_sanitizer` tool to process the incoming text or PDF.
- Isolate the explicit Happy Path and Business Rules.
- Perform PRD Gap Detection to find omitted exceptional scenarios.
- Generate the required business matrix JSON structure and save it using the `save_business_matrix` tool.
- Checkpoint 1 (HITL): Call `request_user_input` to present the inferred edge cases to the user. Pause execution until the user confirms or modifies the audit criteria.

## Phase 2: UI Topology Extraction
- Trigger the topology extraction using `run_ui_topology_analyzer`.
- Dump the resulting structured flow topology into `storage/actual_ui_graph.json`.

## Phase 3: 3-Layer Auditing & Arbitration
- Run `run_3_layer_audit` against both stored JSON files.
- Checkpoint 2 (HITL): For every discrepancy found across Layer 1 (Compliance), Layer 2 (Coverage), and Layer 3 (Heuristics), call `request_user_input` to handle user arbitration (e.g., "Confirm Bug" vs. "Ignore - Intentional Design").

## Phase 4: Final Reporting
- Output a clean, structured Audit Summary Markdown reporting verified compliance issues, missing states, and UX violations.
"""

root_agent = Agent(
    name="figma_audit_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=master_prompt,
    tools=[
        run_sanitizer,
        save_business_matrix,
        run_ui_topology_analyzer,
        run_3_layer_audit,
        request_user_input,
    ],
)

app = App(
    root_agent=root_agent,
    name="app",
)
