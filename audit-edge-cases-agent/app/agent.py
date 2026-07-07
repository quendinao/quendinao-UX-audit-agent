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
import json
import re
from typing import Any
import google.auth
import google.auth.exceptions
from dotenv import load_dotenv

load_dotenv()

from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.workflow import Workflow, Edge, node, START
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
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
)


def load_skill_instruction(skill_name: str) -> str:
    """Reads a SKILL.md file and extracts only the instruction markdown body, stripping YAML frontmatter."""
    skill_path = os.path.join(".agents", "skills", skill_name, "SKILL.md")
    if not os.path.exists(skill_path):
        return ""
    try:
        with open(skill_path, "r", encoding="utf-8") as f:
            content = f.read().strip()
        # Strip YAML frontmatter if present
        clean_content = re.sub(r"^---.*?---", "", content, flags=re.DOTALL).strip()
        return clean_content
    except Exception as e:
        print(f"Warning: Could not load skill '{skill_name}': {e}")
        return ""


@node
def router_node(ctx: Context, node_input: types.Content):
    """Routes the user input to either the Q&A general chat or the structured audit flow."""
    text = ""
    if node_input and node_input.parts:
        text = "".join(part.text for part in node_input.parts if part.text)

    text_lower = text.lower().strip()
    # Clean punctuation for checking simple greetings or questions
    text_clean = re.sub(r"[^\w\s]", "", text_lower).strip()

    is_general_chat = False
    if not text_clean:
        is_general_chat = True
    elif text_clean in [
        "hi",
        "hello",
        "hey",
        "halo",
        "xin chao",
        "chao",
        "xin chào",
        "chào",
    ]:
        is_general_chat = True
    elif any(
        q in text_clean
        for q in ["why is the sky blue", "how are you", "who are you", "help"]
    ):
        is_general_chat = True

    has_audit_keywords = any(
        kw in text_clean
        for kw in [
            "audit",
            "figma",
            "prd",
            "rules",
            "matrix",
            "compliance",
            "heuristics",
        ]
    )

    if is_general_chat and not has_audit_keywords:
        return Event(output=text, route="chat")
    else:
        return Event(output=text, route="audit")


@node
def chat_node(ctx: Context, node_input: str):
    """Handles general user Q&A inquiries using the Gemini client directly."""
    from google import genai
    import time

    client = genai.Client()

    # Retry on transient API errors (e.g. 503 Unavailable)
    response_text = (
        "I'm sorry, I'm currently experiencing high demand. Please try again later."
    )
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=node_input,
                config=types.GenerateContentConfig(
                    system_instruction="You help the user answer general questions."
                ),
            )
            response_text = response.text
            break
        except Exception as e:
            if attempt == 2:
                print(f"Error calling Gemini in chat_node after 3 attempts: {e}")
            else:
                time.sleep(1)

    yield Event(
        content=types.Content(
            role="model", parts=[types.Part.from_text(text=response_text)]
        )
    )
    yield Event(output=response_text)


@node
def requirement_analysis_node(ctx: Context, node_input: str) -> Event:
    """Sanitizes requirements and calls LLM to infer the business compliance matrix."""
    prd_path = "storage/raw_prd.txt"
    figma_url = "https://www.figma.com/file/mock_file_key"

    # Try to extract Figma URL and PRD path from prompt text
    figma_match = re.search(r"(https?://[^\s]*figma[^\s]*)", node_input)
    if figma_match:
        figma_url = figma_match.group(1)

    path_match = re.search(r"(storage/[^\s]*)", node_input)
    if path_match:
        prd_path = path_match.group(1)

    ctx.state["prd_path"] = prd_path
    ctx.state["figma_url"] = figma_url

    # Run the local sanitization script
    run_sanitizer(prd_path)

    sanitized_path = "storage/sanitized_prd.txt"
    if os.path.exists(sanitized_path):
        with open(sanitized_path, "r", encoding="utf-8") as f:
            sanitized_content = f.read()
    else:
        sanitized_content = node_input

    # Extract structural happy paths, rules, and edge cases from document
    from google import genai
    import time

    client = genai.Client()

    prd_skill = load_skill_instruction("prd-logic-extractor")

    extract_system_prompt = f"""You are an expert Business Analyst. 
    Use the following PRD logic extraction skill instructions to guide your analysis:
    
    SKILL INSTRUCTIONS:
    {prd_skill}
    
    Your task is to analyze the user's PRD/User Story requirements and structure it into a comprehensive business compliance matrix in JSON format.
    
    Specifically:
    1. Identify the explicit happy path flow stages.
    2. Identify all explicit business rules and system constraints.
    3. Perform Gap Detection: Think critically and infer potential edge cases (e.g. frozen status, daily limits, offline, invalid permissions) that are NOT explicitly mentioned in the PRD, but are standard requirements for this kind of application.
    
    You MUST respond ONLY with a raw JSON object matching this schema (no markdown blocks, no triple backticks, just raw JSON):
    {{
      "domain": "A concise name for the flow",
      "happy_paths": [
        "Step 1 -> Step 2 -> Step 3"
      ],
      "explicit_business_rules": [
        "Rule 1 description",
        "Rule 2 description"
      ],
      "inferred_edge_cases": [
        {{
          "id": "EC-001",
          "scenario": "Short description of the edge case",
          "expected_behavior": "Expected system response or error handling"
        }}
      ]
    }}"""

    matrix_json = {
        "domain": "App Audit",
        "happy_paths": [],
        "explicit_business_rules": [],
        "inferred_edge_cases": [],
    }

    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=sanitized_content,
                config=types.GenerateContentConfig(
                    system_instruction=extract_system_prompt,
                    response_mime_type="application/json",
                ),
            )
            matrix_str = response.text
            matrix_str = re.sub(r"^```json\s*", "", matrix_str.strip())
            matrix_str = re.sub(r"\s*```$", "", matrix_str)
            matrix_json = json.loads(matrix_str)
            break
        except Exception as e:
            if attempt == 2:
                print(f"Error parsing matrix after 3 attempts: {e}")
            else:
                time.sleep(1)

    save_business_matrix(json.dumps(matrix_json))

    return Event(output=matrix_json, state={"business_matrix": matrix_json})


@node(rerun_on_resume=True)
def hitl_checkpoint_1(ctx: Context, node_input: Any):
    """Checkpoint 1: Asynchronously halts workflow for user confirmation of business matrix."""
    decision = ctx.resume_inputs.get("checkpoint_1_decision")
    if not decision:
        yield RequestInput(
            interrupt_id="checkpoint_1_decision",
            message="Please review and confirm the inferred business matrix. Enter your feedback or 'OK' to proceed.",
        )
        return

    yield Event(
        content=types.Content(
            role="model",
            parts=[
                types.Part.from_text(text=f"Business matrix confirmed: '{decision}'")
            ],
        )
    )
    yield Event(output=ctx.state.get("business_matrix"))


@node
def ui_topology_node(ctx: Context, node_input: Any) -> Event:
    """Triggers extracting the actual Figma UI Graph topology."""
    figma_url = ctx.state.get("figma_url", "https://www.figma.com/file/mock_file_key")
    run_ui_topology_analyzer(figma_url)

    ui_graph = {}
    ui_graph_path = "storage/actual_ui_graph.json"
    if os.path.exists(ui_graph_path):
        try:
            with open(ui_graph_path, "r", encoding="utf-8") as f:
                ui_graph = json.load(f)
        except Exception as e:
            print(f"Error loading UI graph: {e}")

    return Event(output=ui_graph, state={"actual_ui_graph": ui_graph})


@node
def prepare_audit_prompt_node(ctx: Context, node_input: Any) -> Event:
    """Formats business rules and topology graph into a single prompt for auditing."""
    matrix = ctx.state.get("business_matrix", {})
    ui_graph = ctx.state.get("actual_ui_graph", {})

    prompt = f"""Please perform a detailed Usability Audit by cross-referencing the required business rules with the actual UI topology graph.
    
REQUIRED BUSINESS MATRIX:
{json.dumps(matrix, indent=2)}

ACTUAL UI TOPOLOGY GRAPH:
{json.dumps(ui_graph, indent=2)}

Referencing the requirements and Jakob Nielsen's 10 Usability Heuristics:
1. Detect Compliance gaps (missing screens from the happy paths required by the PRD).
2. Detect Coverage gaps (edge cases from the matrix that are not addressed in the UI topology).
3. Identify usability violations (such as dead-ends, missing confirmation/review screen cancel/back actions, or missing system status visibility details).

Produce a concise bullet-point summary of the discrepancies found.
"""
    return Event(output=prompt)


@node(rerun_on_resume=True)
def hitl_checkpoint_2(ctx: Context, node_input: Any):
    """Checkpoint 2: Runs automated audit and asks user to arbitrate discrepancies."""
    # Initialize the rule-based 3-layer audit
    run_3_layer_audit()

    decision = ctx.resume_inputs.get("checkpoint_2_decisions")
    if not decision:
        yield RequestInput(
            interrupt_id="checkpoint_2_decisions",
            message="Please review the usability audit findings and arbitrate the discrepancies. Input your decisions (e.g. ignore specific issues or 'OK' to proceed).",
        )
        return

    if decision and decision.lower().strip() != "ok":
        ignored_path = "storage/ignored_decisions.json"
        ignored = []
        if os.path.exists(ignored_path):
            try:
                with open(ignored_path, "r", encoding="utf-8") as f:
                    ignored = json.load(f)
            except Exception:
                pass
        if decision not in ignored:
            ignored.append(decision)
            with open(ignored_path, "w", encoding="utf-8") as f:
                json.dump(ignored, f, indent=2)

        # Re-run rule auditor logic to update files
        run_3_layer_audit()

    yield Event(
        content=types.Content(
            role="model",
            parts=[types.Part.from_text(text=f"Decisions applied: '{decision}'")],
        )
    )
    yield Event(output="checkpoint_2_done")


@node
def final_reporting_node(ctx: Context, node_input: Any):
    """Reads final generated audit report and streams it to the user."""
    report_path = "audit_report.md"
    report_content = ""
    if os.path.exists(report_path):
        with open(report_path, "r", encoding="utf-8") as f:
            report_content = f.read()
    else:
        report_content = "# Audit Report\nNo report was generated."

    yield Event(
        content=types.Content(
            role="model", parts=[types.Part.from_text(text=report_content)]
        )
    )
    yield Event(output=report_content)


# --- STEP 1: DEFINE SINGLE LLM AGENT ---
audit_skill_instruction = load_skill_instruction("3-layer-product-auditor")
if not audit_skill_instruction:
    audit_skill_instruction = "You are the Usability Audit Specialist. Analyze the compliance matrix and Figma topology graph, find gaps, and detail the usability issues."

audit_llm_agent = LlmAgent(
    name="audit_llm_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=audit_skill_instruction,
)

# --- STEP 2: CONNECT WORKFLOW GRAPH ---
root_workflow = Workflow(
    name="figma_audit_workflow",
    edges=[
        ("START", router_node),
        (router_node, {"chat": chat_node, "audit": requirement_analysis_node}),
        (
            requirement_analysis_node,
            hitl_checkpoint_1,
            ui_topology_node,
            prepare_audit_prompt_node,
            audit_llm_agent,
            hitl_checkpoint_2,
            final_reporting_node,
        ),
    ],
)

root_agent = root_workflow

# --- STEP 3: APP WRAPPER ---
app = App(
    root_agent=root_agent,
    name="app",
)
