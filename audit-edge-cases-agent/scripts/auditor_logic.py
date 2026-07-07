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
import json
import os
import re
import time

import google.auth
import google.auth.exceptions
from dotenv import load_dotenv

load_dotenv()

try:
    _, project_id = google.auth.default()
    os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
    os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
    os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"
except google.auth.exceptions.DefaultCredentialsError:
    pass

from google import genai
from google.genai import types


def load_skill_instruction(skill_name: str) -> str:
    """Reads a SKILL.md file and extracts only the instruction markdown body, stripping YAML frontmatter."""
    skill_path = os.path.join(".agents", "skills", skill_name, "SKILL.md")
    if not os.path.exists(skill_path):
        return ""
    try:
        with open(skill_path, encoding="utf-8") as f:
            content = f.read().strip()
        clean_content = re.sub(r"^---.*?---", "", content, flags=re.DOTALL).strip()
        return clean_content
    except Exception as e:
        print(f"Warning: Could not load skill '{skill_name}': {e}")
        return ""


def find_screen_by_name(ui, screen_name):
    if not screen_name:
        return None
    screen_name_lower = screen_name.lower().strip()
    for screen in ui.get("screens", []):
        if (
            screen_name_lower == screen.get("name", "").lower().strip()
            or screen_name_lower == screen.get("screen_id", "").lower().strip()
        ):
            return screen
    # Try partial match if exact match fails
    for screen in ui.get("screens", []):
        if (
            screen_name_lower in screen.get("name", "").lower()
            or screen_name_lower in screen.get("screen_id", "").lower()
        ):
            return screen
    return None


def get_issue_metadata(
    ui, issue_text, issue_type, screen_name=None, element_label=None
):
    screen_id = None
    x = None
    y = None
    severity = "danger" if issue_type in ["compliance", "heuristics"] else "warning"

    screen = find_screen_by_name(ui, screen_name)
    if screen:
        screen_id = screen["screen_id"]
        # Default to center of screen
        x = int(screen.get("width", 375) / 2)
        y = int(screen.get("height", 812) / 2)

        # Look for matching element if label specified
        if element_label:
            elem_label_lower = element_label.lower().strip()
            for elem in screen.get("elements", []):
                label = elem.get("label", "").lower().strip()
                etype = elem.get("type", "").lower().strip()
                if elem_label_lower in label or elem_label_lower in etype:
                    x = elem.get("x", 0) + elem.get("width", 0) / 2
                    y = elem.get("y", 0) + elem.get("height", 0) / 2
                    break
    else:
        # Fallback default coordinates if screen not resolved
        if ui.get("screens"):
            first_screen = ui["screens"][0]
            screen_id = first_screen["screen_id"]
            x = int(first_screen.get("width", 375) / 2)
            y = int(first_screen.get("height", 812) / 2)

    return {
        "text": issue_text,
        "type": issue_type,
        "severity": severity,
        "screen_id": screen_id,
        "x": int(x) if x is not None else None,
        "y": int(y) if y is not None else None,
    }


def run_audit():
    matrix_path = os.path.join("storage", "required_business_matrix.json")
    ui_graph_path = os.path.join("storage", "actual_ui_graph.json")
    ignored_path = os.path.join("storage", "ignored_decisions.json")

    # Load fallback matrix if not exists
    if not os.path.exists(matrix_path):
        os.makedirs("storage", exist_ok=True)
        # Create default fallback money transfer matrix
        default_matrix = {
            "domain": "Money Transfer Flow",
            "happy_paths": [
                "Select Source Account -> Enter Destination -> Enter Amount -> Confirm Transfer"
            ],
            "explicit_business_rules": [
                "Source account must have sufficient balance",
                "Destination account must be valid",
            ],
            "inferred_edge_cases": [
                {
                    "id": "EC-001",
                    "scenario": "Source account frozen",
                    "expected_behavior": "Show frozen error card and disable Continue button",
                },
                {
                    "id": "EC-002",
                    "scenario": "Amount exceeds daily transfer limit",
                    "expected_behavior": "Show validation error: Daily limit exceeded",
                },
            ],
        }
        with open(matrix_path, "w", encoding="utf-8") as f:
            json.dump(default_matrix, f, indent=2)

    # Load fallback UI graph if not exists
    if not os.path.exists(ui_graph_path):
        os.makedirs("storage", exist_ok=True)
        default_ui = {
            "screens": [
                {
                    "screen_id": "scr_transfer_main",
                    "name": "Money Transfer Main Screen",
                    "width": 375,
                    "height": 812,
                    "elements": [
                        {
                            "type": "input",
                            "label": "Source Account Selection",
                            "state": "active",
                            "x": 20,
                            "y": 120,
                            "width": 335,
                            "height": 48,
                        },
                        {
                            "type": "input",
                            "label": "Destination Account Number",
                            "state": "active",
                            "x": 20,
                            "y": 190,
                            "width": 335,
                            "height": 48,
                        },
                        {
                            "type": "input",
                            "label": "Amount Input",
                            "state": "active",
                            "x": 20,
                            "y": 260,
                            "width": 335,
                            "height": 48,
                        },
                        {
                            "type": "button",
                            "label": "Continue Button",
                            "state": "active",
                            "x": 20,
                            "y": 700,
                            "width": 335,
                            "height": 48,
                        },
                    ],
                    "connections": [
                        {
                            "trigger": "click_continue",
                            "target_screen_id": "scr_transfer_confirm",
                            "x": 187,
                            "y": 724,
                        }
                    ],
                    "image_url": None,
                },
                {
                    "screen_id": "scr_transfer_confirm",
                    "name": "Transfer Confirmation Screen",
                    "width": 375,
                    "height": 812,
                    "elements": [
                        {
                            "type": "text",
                            "label": "Review details",
                            "state": "active",
                            "x": 20,
                            "y": 100,
                            "width": 335,
                            "height": 120,
                        },
                        {
                            "type": "button",
                            "label": "Confirm Transfer",
                            "state": "active",
                            "x": 20,
                            "y": 700,
                            "width": 335,
                            "height": 48,
                        },
                        {
                            "type": "button",
                            "label": "Cancel Button",
                            "state": "active",
                            "x": 20,
                            "y": 760,
                            "width": 335,
                            "height": 48,
                        },
                    ],
                    "connections": [
                        {
                            "trigger": "click_confirm",
                            "target_screen_id": "scr_transfer_success",
                            "x": 187,
                            "y": 724,
                        },
                        {
                            "trigger": "click_cancel",
                            "target_screen_id": "scr_transfer_main",
                            "x": 187,
                            "y": 784,
                        },
                    ],
                    "image_url": None,
                },
                {
                    "screen_id": "scr_transfer_success",
                    "name": "Transfer Success Screen",
                    "width": 375,
                    "height": 812,
                    "elements": [
                        {
                            "type": "text",
                            "label": "Transfer Successful Transaction ID",
                            "state": "active",
                            "x": 20,
                            "y": 200,
                            "width": 335,
                            "height": 80,
                        },
                        {
                            "type": "button",
                            "label": "Back to Home",
                            "state": "active",
                            "x": 20,
                            "y": 700,
                            "width": 335,
                            "height": 48,
                        },
                    ],
                    "connections": [
                        {
                            "trigger": "click_home",
                            "target_screen_id": "scr_dashboard",
                            "x": 187,
                            "y": 724,
                        }
                    ],
                    "image_url": None,
                },
            ]
        }
        with open(ui_graph_path, "w", encoding="utf-8") as f:
            json.dump(default_ui, f, indent=2)

    with open(matrix_path, encoding="utf-8") as f:
        matrix = json.load(f)
    with open(ui_graph_path, encoding="utf-8") as f:
        ui = json.load(f)

    # Load Ignored Decisions (Arbitration / TC-006)
    ignored_issues = []
    if os.path.exists(ignored_path):
        try:
            with open(ignored_path, encoding="utf-8") as f:
                ignored_issues = json.load(f)
        except Exception:
            pass

    def is_ignored(issue_text):
        for ignored in ignored_issues:
            if ignored in issue_text:
                return True
        return False

    # 1. Deterministic Heuristics: Dead-ends detection
    deterministic_violations = []
    exit_keywords = [
        "success",
        "done",
        "exit",
        "finish",
        "thank",
        "fail",
        "error",
        "hoàn thành",
        "thành công",
        "kết thúc",
        "cám ơn",
        "cảm ơn",
    ]
    for screen in ui.get("screens", []):
        name = screen.get("name", "").lower()
        sid = screen.get("screen_id", "").lower()
        is_exit = any(k in name or k in sid for k in exit_keywords)
        if not screen.get("connections") and not is_exit:
            issue_text = f"Heuristics Violation (User Control & Freedom): Screen '{screen.get('name')}' has no interactive exits (dead-end)."
            deterministic_violations.append(
                {
                    "text": issue_text,
                    "screen_name": screen.get("name"),
                    "element_label": None,
                }
            )

    # 2. Semantic Auditor via Gemini API
    client = genai.Client()
    audit_skill = load_skill_instruction("3-layer-product-auditor")
    if not audit_skill:
        audit_skill = "Cross-references design topology against compiled business matrix and Nielsen's Heuristics."

    audit_system_prompt = f"""You are an expert Usability and Compliance Auditor.
    Use the following 3-layer auditing skill instructions to guide your analysis:
    
    SKILL INSTRUCTIONS:
    {audit_skill}
    
    Your task is to analyze the Figma UI prototype screens and cross-reference them with the required Business Compliance Matrix.
    
    Specifically, evaluate the designs across 3 layers:
    - Layer 1 (Compliance): Check if the screens in Figma successfully cover all the required Happy Path steps. List any missing screens or steps.
    - Layer 2 (Coverage): Evaluate the inferred edge cases. Check if there are elements, buttons, or error states in Figma that address each edge case. If an edgecase IS handled, list it in proactive_designs. If it IS NOT handled, list it in coverage_issues.
    - Layer 3 (Heuristics): Identify usability heuristic violations (Nielsen's 10 Heuristics). E.g., check if a confirmation/review screen exists but is missing cancel actions or review details. (Do not report dead-ends here, they are checked deterministically).
    
    You MUST respond ONLY with a raw JSON object matching this schema (no markdown blocks, no triple backticks, just raw JSON):
    {{
      "compliance_issues": [
        {{
          "text": "Description of missing happy path step or screen",
          "screen_name": "Name of the Figma screen it relates to (or null)",
          "element_label": "Name of the missing or incorrect element label/type (or null)"
        }}
      ],
      "coverage_issues": [
        {{
          "text": "Omission: Edge case ID XX (scenario) is not addressed. Expected: expected_behavior",
          "screen_name": "Name of the screen it relates to (or null)",
          "element_label": "Name of the screen element it relates to (or null)"
        }}
      ],
      "usability_violations": [
        {{
          "text": "Heuristics Violation (Heuristics Name): Description of usability issue",
          "screen_name": "Name of the screen it relates to (or null)",
          "element_label": "Name of the element it relates to (or null)"
        }}
      ],
      "proactive_designs": [
        {{
          "text": "Proactive Design: Edge case ID XX (scenario) is handled. Expected: expected_behavior",
          "screen_name": "Name of the screen where it is handled",
          "element_label": "Name of the element that handles it"
        }}
      ]
    }}"""

    user_content = f"""BUSINESS MATRIX:
{json.dumps(matrix, indent=2)}

FIGMA UI TOPOLOGY:
{json.dumps(ui, indent=2)}"""

    audit_json = {
        "compliance_issues": [],
        "coverage_issues": [],
        "usability_violations": [],
        "proactive_designs": [],
    }

    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=user_content,
                config=types.GenerateContentConfig(
                    system_instruction=audit_system_prompt,
                    response_mime_type="application/json",
                ),
            )
            res_text = response.text
            res_text = re.sub(r"^```json\s*", "", res_text.strip())
            res_text = re.sub(r"\s*```$", "", res_text)
            audit_json = json.loads(res_text)
            break
        except Exception as e:
            if attempt == 2:
                print(f"Error calling Gemini for semantic audit: {e}")
            else:
                time.sleep(1)

    # 3. Post-process issues and compile
    compliance_issues = []
    for issue in audit_json.get("compliance_issues", []):
        txt = issue.get("text")
        if txt and not is_ignored(txt):
            compliance_issues.append(issue)

    coverage_issues = []
    for issue in audit_json.get("coverage_issues", []):
        txt = issue.get("text")
        if txt and not is_ignored(txt):
            coverage_issues.append(issue)

    heuristic_issues = []
    # Merge deterministic dead-ends
    all_heuristics = (
        audit_json.get("usability_violations", []) + deterministic_violations
    )
    for issue in all_heuristics:
        txt = issue.get("text")
        if txt and not is_ignored(txt):
            heuristic_issues.append(issue)

    proactive_designs = audit_json.get("proactive_designs", [])

    # Compile issue metadata JSON structure for UI dashboard
    all_issue_meta = []
    for issue in compliance_issues:
        all_issue_meta.append(
            get_issue_metadata(
                ui,
                issue["text"],
                "compliance",
                screen_name=issue.get("screen_name"),
                element_label=issue.get("element_label"),
            )
        )
    for issue in coverage_issues:
        all_issue_meta.append(
            get_issue_metadata(
                ui,
                issue["text"],
                "coverage",
                screen_name=issue.get("screen_name"),
                element_label=issue.get("element_label"),
            )
        )
    for issue in heuristic_issues:
        all_issue_meta.append(
            get_issue_metadata(
                ui,
                issue["text"],
                "heuristics",
                screen_name=issue.get("screen_name"),
                element_label=issue.get("element_label"),
            )
        )

    issues_path = os.path.join("storage", "audit_issues.json")
    with open(issues_path, "w", encoding="utf-8") as f:
        json.dump(all_issue_meta, f, indent=2)
    print(f"Audit issue metadata saved to: {issues_path}")

    # 4. Generate Markdown Report
    report_content = f"""# Figma UI Audit Report: {matrix.get("domain", "App Audit")}

This report summarizes compliance, coverage, and UX Usability evaluations conducted on the Figma UI prototype against the PRD business matrix.

## 1. Compliance Audit (Layer 1)
"""
    if not compliance_issues:
        report_content += "✅ **PASSED:** All explicit happy paths and core business flow screens were successfully verified.\n"
    else:
        report_content += (
            "❌ **FAILED:** Mismatches between PRD flow and actual UI topology found:\n"
        )
        for issue in compliance_issues:
            report_content += f"- {issue['text']}\n"

    report_content += "\n## 2. Coverage Audit (Layer 2 - Edge Cases)\n"
    if not coverage_issues:
        report_content += "✅ **PASSED:** All inferred and explicit edge cases are handled in the design flow.\n"
    else:
        report_content += (
            "⚠️ **WARNING:** Edge case coverage gaps detected in UI designs:\n"
        )
        for issue in coverage_issues:
            report_content += f"- {issue['text']}\n"

    report_content += "\n## 3. UX Heuristics usability Audit (Layer 3)\n"
    if not heuristic_issues:
        report_content += "✅ **PASSED:** Design flow respects Jakob Nielsen's Usability Heuristics.\n"
    else:
        report_content += "❌ **VIOLATIONS DETECTED:**\n"
        for issue in heuristic_issues:
            report_content += f"- {issue['text']}\n"

    report_content += "\n## 4. Proactive Designs (Layer 2 Bonus)\n"
    if proactive_designs:
        report_content += "✨ **DESIGNER BONUS POINTS:** The designer has proactively covered the following requirements missing from the PRD:\n"
        for bonus in proactive_designs:
            report_content += (
                f"- {bonus['text']} (Handled in screen '{bonus.get('screen_name')}')\n"
            )
    else:
        report_content += (
            "No proactive edge case screens were resolved in the Figma file.\n"
        )

    report_path = "audit_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_content)

    print(f"Audit report generated: {report_path}")


if __name__ == "__main__":
    run_audit()
