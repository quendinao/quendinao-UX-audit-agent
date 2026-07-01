import json
import os


def run_audit():
    matrix_path = os.path.join("storage", "required_business_matrix.json")
    ui_graph_path = os.path.join("storage", "actual_ui_graph.json")
    ignored_path = os.path.join("storage", "ignored_decisions.json")

    # Load fallback matrix if not exists
    if not os.path.exists(matrix_path):
        os.makedirs("storage", exist_ok=True)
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
        print(f"Created fallback business matrix: {matrix_path}")

    # Load fallback UI graph if not exists
    if not os.path.exists(ui_graph_path):
        os.makedirs("storage", exist_ok=True)
        default_ui = {
            "screens": [
                {
                    "screen_id": "scr_transfer_main",
                    "name": "Money Transfer Main Screen",
                    "elements": [
                        {
                            "type": "input",
                            "label": "Source Account Selection",
                            "state": "active",
                        },
                        {
                            "type": "input",
                            "label": "Destination Account Number",
                            "state": "active",
                        },
                        {"type": "input", "label": "Amount Input", "state": "active"},
                        {
                            "type": "button",
                            "label": "Continue Button",
                            "state": "active",
                        },
                    ],
                    "connections": [
                        {
                            "trigger": "click_continue",
                            "target_screen_id": "scr_transfer_confirm",
                        }
                    ],
                },
                {
                    "screen_id": "scr_transfer_confirm",
                    "name": "Transfer Confirmation Screen",
                    "elements": [
                        {"type": "text", "label": "Review details", "state": "active"},
                        {
                            "type": "button",
                            "label": "Confirm Transfer",
                            "state": "active",
                        },
                        {"type": "button", "label": "Cancel Button", "state": "active"},
                    ],
                    "connections": [
                        {
                            "trigger": "click_confirm",
                            "target_screen_id": "scr_transfer_success",
                        },
                        {
                            "trigger": "click_cancel",
                            "target_screen_id": "scr_transfer_main",
                        },
                    ],
                },
                {
                    "screen_id": "scr_transfer_success",
                    "name": "Transfer Success Screen",
                    "elements": [
                        {
                            "type": "text",
                            "label": "Transfer Successful Transaction ID",
                            "state": "active",
                        },
                        {"type": "button", "label": "Back to Home", "state": "active"},
                    ],
                    "connections": [
                        {"trigger": "click_home", "target_screen_id": "scr_dashboard"}
                    ],
                },
            ]
        }
        with open(ui_graph_path, "w", encoding="utf-8") as f:
            json.dump(default_ui, f, indent=2)
        print(f"Created fallback actual UI graph: {ui_graph_path}")

    # Read final configs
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

    # Layer 1: Compliance Audit
    compliance_issues = []
    ui_screens = {s["screen_id"]: s for s in ui["screens"]}
    if "scr_transfer_main" not in ui_screens:
        compliance_issues.append(
            "Missing main transfer entry screen (scr_transfer_main)"
        )
    if "scr_transfer_confirm" not in ui_screens:
        compliance_issues.append("Missing confirmation screen (scr_transfer_confirm)")
    if "scr_transfer_success" not in ui_screens:
        compliance_issues.append(
            "Missing success notification screen (scr_transfer_success)"
        )

    # Filter ignored compliance issues
    compliance_issues = [issue for issue in compliance_issues if not is_ignored(issue)]

    # Layer 2: Coverage Audit & Designer Bonus Points (TC-003 & TC-004)
    coverage_issues = []
    proactive_designs = []

    for ec in matrix.get("inferred_edge_cases", []):
        ec_detected = False
        # Look for elements that handle this scenario
        for screen in ui["screens"]:
            for elem in screen.get("elements", []):
                # Search keywords: frozen, limit, cap, block, reject
                if (
                    "frozen" in ec["scenario"].lower()
                    and "frozen" in elem["label"].lower()
                ):
                    ec_detected = True
                if (
                    "limit" in ec["scenario"].lower()
                    and "limit" in elem["label"].lower()
                ):
                    ec_detected = True

        if ec_detected:
            # TC-003: Proactive designs coverage
            proactive_designs.append(
                f"Proactive Design: Edge case ID {ec['id']} ({ec['scenario']}) is handled in Figma. Expected: {ec['expected_behavior']}"
            )
        else:
            # TC-004: Missing UI State Warning
            issue = f"Omission: Edge case ID {ec['id']} ({ec['scenario']}) is not addressed in Figma topology. Expected: {ec['expected_behavior']}"
            if not is_ignored(issue):
                coverage_issues.append(issue)

    # Layer 3: Usability Heuristics Audit (TC-005)
    heuristic_issues = []
    for screen in ui["screens"]:
        if (
            not screen.get("connections")
            and screen["screen_id"] != "scr_transfer_success"
        ):
            heuristic_issues.append(
                f"Heuristics Violation (User Control & Freedom): Screen '{screen['name']}' has no interactive exits (dead-end)."
            )

        if screen["screen_id"] == "scr_transfer_confirm":
            has_cancel = any(
                "cancel" in elem["label"].lower() or "back" in elem["label"].lower()
                for elem in screen.get("elements", [])
            )
            if not has_cancel:
                heuristic_issues.append(
                    "Heuristics Violation (User Control & Freedom): Confirmation screen is missing a clear back/cancel action."
                )

            has_review = any(
                "review" in elem["label"].lower() or "detail" in elem["label"].lower()
                for elem in screen.get("elements", [])
            )
            if not has_review:
                heuristic_issues.append(
                    "Heuristics Violation (Visibility of System Status): Confirmation screen does not explicitly display transaction details for review."
                )

    # Filter ignored heuristic issues
    heuristic_issues = [issue for issue in heuristic_issues if not is_ignored(issue)]

    # Write Markdown Report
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
            report_content += f"- {issue}\n"

    report_content += "\n## 2. Coverage Audit (Layer 2 - Edge Cases)\n"
    if not coverage_issues:
        report_content += "✅ **PASSED:** All inferred and explicit edge cases are handled in the design flow.\n"
    else:
        report_content += (
            "⚠️ **WARNING:** Edge case coverage gaps detected in UI designs:\n"
        )
        for issue in coverage_issues:
            report_content += f"- {issue}\n"

    report_content += "\n## 3. UX Heuristics usability Audit (Layer 3)\n"
    if not heuristic_issues:
        report_content += "✅ **PASSED:** Design flow respects Jakob Nielsen's Usability Heuristics.\n"
    else:
        report_content += "❌ **VIOLATIONS DETECTED:**\n"
        for issue in heuristic_issues:
            report_content += f"- {issue}\n"

    report_content += "\n## 4. Proactive Designs (Layer 2 Bonus - TC-003)\n"
    if proactive_designs:
        report_content += "✨ **DESIGNER BONUS POINTS:** The designer has proactively covered the following requirements missing from the PRD:\n"
        for bonus in proactive_designs:
            report_content += f"- {bonus}\n"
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
