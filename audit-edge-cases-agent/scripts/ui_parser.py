import argparse
import json
import os
import re
import sys

import requests


def extract_file_key(figma_url):
    # Matches: figma.com/file/KEY/... or figma.com/design/KEY/...
    match = re.search(r"/(?:file|design)/([^/]+)", figma_url)
    if match:
        return match.group(1)
    return None


def traverse_node(node, screen_id, node_to_screen):
    node_id = node.get("id")
    if node_id:
        node_to_screen[node_id] = screen_id

    # Recurse children
    for child in node.get("children", []):
        traverse_node(child, screen_id, node_to_screen)


def collect_elements_and_transitions(node, elements, transitions):
    node_name = node.get("name", "").lower()
    node_type = node.get("type", "")
    node_id = node.get("id")

    # Collect text content
    if node_type == "TEXT":
        chars = node.get("characters", "").strip()
        if chars:
            elements.append({"type": "text", "label": chars, "state": "active"})

    # Detect buttons and inputs by name or type
    elif "button" in node_name or "btn" in node_name:
        elements.append(
            {"type": "button", "label": node.get("name", "Button"), "state": "active"}
        )
    elif "input" in node_name or "field" in node_name or "text-entry" in node_name:
        elements.append(
            {
                "type": "input",
                "label": node.get("name", "Input Field"),
                "state": "active",
            }
        )

    # Check for prototype transition
    transition_id = node.get("transitionNodeID")
    if transition_id:
        transitions.append(
            {
                "trigger": "click",
                "target_node_id": transition_id,
                "source_node_id": node_id,
            }
        )

    # Recurse
    for child in node.get("children", []):
        collect_elements_and_transitions(child, elements, transitions)


def parse_figma(figma_url, figma_token):
    file_key = extract_file_key(figma_url)
    if not file_key:
        print(f"Error: Invalid Figma URL format: {figma_url}")
        sys.exit(1)

    print(f"Fetching file key {file_key} from Figma REST API...")
    url = f"https://api.figma.com/v1/files/{file_key}"
    headers = {"X-Figma-Token": figma_token}

    try:
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        file_data = response.json()
    except Exception as e:
        print(f"Error calling Figma API: {e!s}")
        sys.exit(1)

    document = file_data.get("document", {})

    # Find all top-level frames (Screens) on pages
    screens_list = []
    node_to_screen = {}

    # Pages are direct children of document
    pages = document.get("children", [])

    # For prototype building, let's map every descendant node to its parent screen
    for page in pages:
        # Top level nodes in page can be Frames (screens)
        for child in page.get("children", []):
            if child.get("type") in ["FRAME", "COMPONENT", "COMPONENT_SET"]:
                screen_id = child.get("id")
                # Map all descendant nodes to this screen
                traverse_node(child, screen_id, node_to_screen)

    # Now parse screens
    for page in pages:
        for child in page.get("children", []):
            if child.get("type") in ["FRAME", "COMPONENT", "COMPONENT_SET"]:
                screen_id = child.get("id")
                screen_name = child.get("name", "Unnamed Screen")

                elements = []
                raw_transitions = []

                # Extract elements & prototype transitions
                collect_elements_and_transitions(child, elements, raw_transitions)

                screens_list.append(
                    {
                        "screen_id": screen_id,
                        "name": screen_name,
                        "elements": elements,
                        "raw_transitions": raw_transitions,
                        "connections": [],
                    }
                )

    # Resolve transitions to target screens
    for screen in screens_list:
        for t in screen["raw_transitions"]:
            target_node_id = t["target_node_id"]
            target_screen_id = node_to_screen.get(target_node_id)
            if target_screen_id and target_screen_id != screen["screen_id"]:
                screen["connections"].append(
                    {"trigger": t["trigger"], "target_screen_id": target_screen_id}
                )
        # Remove raw transitions from output
        del screen["raw_transitions"]

    # Save the output UI graph
    os.makedirs("storage", exist_ok=True)
    out_graph = {"screens": screens_list}
    out_path = os.path.join("storage", "actual_ui_graph.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out_graph, f, indent=2)

    print(f"Successfully processed Figma UI Graph. Total Screens: {len(screens_list)}")
    print(f"Output saved to: {out_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True, help="Figma design file URL")
    parser.add_argument("--token", required=True, help="Figma access token")
    args = parser.parse_args()
    parse_figma(args.url, args.token)
