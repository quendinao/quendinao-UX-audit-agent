import argparse
import json
import os


def parse_ui(figma_file_path=None):
    os.makedirs("storage", exist_ok=True)

    # Standard Mock UI Topology matching standard design flows
    actual_ui = {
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
                    {"type": "button", "label": "Continue Button", "state": "active"},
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
                    {"type": "button", "label": "Confirm Transfer", "state": "active"},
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

    out_path = os.path.join("storage", "actual_ui_graph.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(actual_ui, f, indent=2)
    print(f"UI Topology parsed and saved to: {out_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--figma-file", required=False, help="Optional local figma tree copy"
    )
    args = parser.parse_args()
    parse_ui(args.figma_file)
