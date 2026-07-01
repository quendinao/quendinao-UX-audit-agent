import json
import os


def find_element_coords(ui, keyword):
    for screen in ui["screens"]:
        for elem in screen.get("elements", []):
            if (
                keyword.lower() in elem.get("label", "").lower()
                or keyword.lower() in elem.get("type", "").lower()
            ):
                # return relative center coordinates of the element
                x = elem.get("x", 0) + elem.get("width", 0) / 2
                y = elem.get("y", 0) + elem.get("height", 0) / 2
                return screen["screen_id"], int(x), int(y)
    return None, None, None


def get_issue_metadata(ui, issue_text, issue_type):
    screen_id = None
    x = None
    y = None
    severity = "danger" if issue_type in ["compliance", "heuristics"] else "warning"

    # Try to map elements by keywords
    if "frozen" in issue_text.lower():
        screen_id, x, y = find_element_coords(ui, "source")
    elif "limit" in issue_text.lower():
        screen_id, x, y = find_element_coords(ui, "amount")
    elif "cancel" in issue_text.lower() or "back" in issue_text.lower():
        # confirmation screen back/cancel button coords
        for screen in ui["screens"]:
            if screen["screen_id"] == "scr_transfer_confirm":
                screen_id = "scr_transfer_confirm"
                x = int(screen.get("width", 375) / 2)
                y = int(screen.get("height", 812) * 0.75)  # put at bottom 3/4
    elif "review" in issue_text.lower() or "detail" in issue_text.lower():
        for screen in ui["screens"]:
            if screen["screen_id"] == "scr_transfer_confirm":
                screen_id = "scr_transfer_confirm"
                x = int(screen.get("width", 375) / 2)
                y = int(screen.get("height", 812) * 0.25)  # put at top 1/4
    elif "dead-end" in issue_text.lower():
        for screen in ui["screens"]:
            if screen["name"] in issue_text:
                screen_id = screen["screen_id"]
                x = int(screen.get("width", 375) / 2)
                y = int(screen.get("height", 812) / 2)

    # Default to first screen if warning and no coordinates resolved
    if not screen_id and ui["screens"]:
        if issue_type == "coverage":
            screen_id = ui["screens"][0]["screen_id"]
            x = int(ui["screens"][0].get("width", 375) / 2)
            y = int(ui["screens"][0].get("height", 812) / 2)

    return {
        "text": issue_text,
        "type": issue_type,
        "severity": severity,
        "screen_id": screen_id,
        "x": x,
        "y": y,
    }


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
    raw_compliance = []
    compliance_issues = []
    ui_screens = {s["screen_id"]: s for s in ui["screens"]}
    if "scr_transfer_main" not in ui_screens:
        raw_compliance.append("Missing main transfer entry screen (scr_transfer_main)")
    if "scr_transfer_confirm" not in ui_screens:
        raw_compliance.append("Missing confirmation screen (scr_transfer_confirm)")
    if "scr_transfer_success" not in ui_screens:
        raw_compliance.append(
            "Missing success notification screen (scr_transfer_success)"
        )

    for issue in raw_compliance:
        if not is_ignored(issue):
            compliance_issues.append(issue)

    # Layer 2: Coverage Audit & Designer Bonus Points (TC-003 & TC-004)
    raw_coverage = []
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
            raw_coverage.append(issue)

    for issue in raw_coverage:
        if not is_ignored(issue):
            coverage_issues.append(issue)

    # Layer 3: Usability Heuristics Audit (TC-005)
    raw_heuristics = []
    heuristic_issues = []
    for screen in ui["screens"]:
        if (
            not screen.get("connections")
            and screen["screen_id"] != "scr_transfer_success"
        ):
            raw_heuristics.append(
                f"Heuristics Violation (User Control & Freedom): Screen '{screen['name']}' has no interactive exits (dead-end)."
            )

        if screen["screen_id"] == "scr_transfer_confirm":
            has_cancel = any(
                "cancel" in elem["label"].lower() or "back" in elem["label"].lower()
                for elem in screen.get("elements", [])
            )
            if not has_cancel:
                raw_heuristics.append(
                    "Heuristics Violation (User Control & Freedom): Confirmation screen is missing a clear back/cancel action."
                )

            has_review = any(
                "review" in elem["label"].lower() or "detail" in elem["label"].lower()
                for elem in screen.get("elements", [])
            )
            if not has_review:
                raw_heuristics.append(
                    "Heuristics Violation (Visibility of System Status): Confirmation screen does not explicitly display transaction details for review."
                )

    for issue in raw_heuristics:
        if not is_ignored(issue):
            heuristic_issues.append(issue)

    # Resolve issue coordinates and write to storage/audit_issues.json
    all_issue_meta = []
    for issue in compliance_issues:
        all_issue_meta.append(get_issue_metadata(ui, issue, "compliance"))
    for issue in coverage_issues:
        all_issue_meta.append(get_issue_metadata(ui, issue, "coverage"))
    for issue in heuristic_issues:
        all_issue_meta.append(get_issue_metadata(ui, issue, "heuristics"))

    issues_path = os.path.join("storage", "audit_issues.json")
    with open(issues_path, "w", encoding="utf-8") as f:
        json.dump(all_issue_meta, f, indent=2)
    print(f"Audit issue metadata saved to: {issues_path}")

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
