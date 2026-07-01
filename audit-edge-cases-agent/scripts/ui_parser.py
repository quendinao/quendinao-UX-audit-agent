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


def extract_node_id(figma_url):
    # Matches node-id query parameter in URL: node-id=561-140024
    match = re.search(r"[?&]node-id=([^&]+)", figma_url)
    if match:
        # Figma URL uses hyphen, Figma API expects colon
        return match.group(1).replace("-", ":")
    return None


def traverse_node_hierarchy(node, current_screen_id, node_to_screen):
    node_id = node.get("id")
    node_type = node.get("type", "")

    # If we enter a top-level screen frame, update the current active screen ID
    if node_type in ["FRAME", "COMPONENT", "COMPONENT_SET"]:
        current_screen_id = node_id

    if node_id and current_screen_id:
        node_to_screen[node_id] = current_screen_id

    for child in node.get("children") or []:
        traverse_node_hierarchy(child, current_screen_id, node_to_screen)


def collect_elements_and_transitions(node, screen_x, screen_y, elements, transitions):
    node_name = str(node.get("name") or "").lower()
    node_type = str(node.get("type") or "")
    node_id = node.get("id")

    box = node.get("absoluteBoundingBox")
    if not box or not isinstance(box, dict):
        box = node.get("absoluteRenderBounds")
    if not box or not isinstance(box, dict):
        box = {"x": 0, "y": 0, "width": 0, "height": 0}

    rel_x = box.get("x", 0) - screen_x
    rel_y = box.get("y", 0) - screen_y
    w = box.get("width", 0)
    h = box.get("height", 0)

    # Collect text content
    if node_type == "TEXT":
        chars = str(node.get("characters") or "").strip()
        if chars:
            elements.append(
                {
                    "type": "text",
                    "label": chars,
                    "state": "active",
                    "x": rel_x,
                    "y": rel_y,
                    "width": w,
                    "height": h,
                }
            )

    # Detect buttons and inputs by name or type
    elif "button" in node_name or "btn" in node_name:
        elements.append(
            {
                "type": "button",
                "label": str(node.get("name") or "Button"),
                "state": "active",
                "x": rel_x,
                "y": rel_y,
                "width": w,
                "height": h,
            }
        )
    elif "input" in node_name or "field" in node_name or "text-entry" in node_name:
        elements.append(
            {
                "type": "input",
                "label": str(node.get("name") or "Input Field"),
                "state": "active",
                "x": rel_x,
                "y": rel_y,
                "width": w,
                "height": h,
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
                "x": rel_x,
                "y": rel_y,
            }
        )

    # Recurse children safely
    for child in node.get("children") or []:
        collect_elements_and_transitions(
            child, screen_x, screen_y, elements, transitions
        )


def parse_screens_in_subtree(node, node_to_screen, screens_list):
    node_type = node.get("type", "")

    if node_type in ["FRAME", "COMPONENT", "COMPONENT_SET"]:
        screen_id = node.get("id")
        screen_name = node.get("name", "Unnamed Screen")

        screen_box = node.get("absoluteBoundingBox")
        if not screen_box or not isinstance(screen_box, dict):
            screen_box = node.get("absoluteRenderBounds")
        if not screen_box or not isinstance(screen_box, dict):
            screen_box = {"x": 0, "y": 0, "width": 375, "height": 812}

        screen_x = screen_box.get("x", 0)
        screen_y = screen_box.get("y", 0)
        screen_w = screen_box.get("width", 375)
        screen_h = screen_box.get("height", 812)

        elements = []
        raw_transitions = []

        collect_elements_and_transitions(
            node, screen_x, screen_y, elements, raw_transitions
        )

        screens_list.append(
            {
                "screen_id": screen_id,
                "name": screen_name,
                "x": screen_x,
                "y": screen_y,
                "width": screen_w,
                "height": screen_h,
                "elements": elements,
                "raw_transitions": raw_transitions,
                "connections": [],
                "image_url": None,
            }
        )
    else:
        # Recurse page/section group descendants to find screens
        for child in node.get("children") or []:
            parse_screens_in_subtree(child, node_to_screen, screens_list)


def parse_figma(figma_url, figma_token):
    file_key = extract_file_key(figma_url)
    if not file_key:
        print(f"Error: Invalid Figma URL format: {figma_url}")
        sys.exit(1)

    node_id = extract_node_id(figma_url)
    headers = {"X-Figma-Token": figma_token}
    screens_list = []
    node_to_screen = {}

    if node_id:
        # Optimization: Fetch only the specific target Node (Page, Section, or Frame) subtree
        print(
            f"Fetching target node ID {node_id} for file key {file_key} from Figma REST API..."
        )
        url = f"https://api.figma.com/v1/files/{file_key}/nodes?ids={node_id}"

        try:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            node_data = response.json()
        except Exception as e:
            print(f"Error calling Figma GET Nodes API: {e!s}")
            sys.exit(1)

        nodes_dict = node_data.get("nodes", {})
        target_node_wrapper = nodes_dict.get(node_id, {})
        target_node = target_node_wrapper.get("document")

        if not target_node:
            print(f"Error: Node ID {node_id} not found in Figma response.")
            sys.exit(1)

        # Map IDs to screen wrappers in target node
        traverse_node_hierarchy(target_node, None, node_to_screen)
        # Parse all screens in the target subtree
        parse_screens_in_subtree(target_node, node_to_screen, screens_list)

    else:
        # Fallback: Fetch the entire file document tree
        print(f"Fetching full file key {file_key} from Figma REST API...")
        url = f"https://api.figma.com/v1/files/{file_key}"

        try:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            file_data = response.json()
        except Exception as e:
            print(f"Error calling Figma API: {e!s}")
            sys.exit(1)

        document = file_data.get("document", {})
        pages = document.get("children") or []

        # Map node IDs to parent screens across the entire document
        for page in pages:
            traverse_node_hierarchy(page, None, node_to_screen)

        # Parse all screens in the document tree
        for page in pages:
            parse_screens_in_subtree(page, node_to_screen, screens_list)

    # Resolve transitions to target screens
    for screen in screens_list:
        raw_trans = screen.get("raw_transitions", [])
        if isinstance(raw_trans, list):
            for t in raw_trans:
                target_node_id = t["target_node_id"]
                target_screen_id = node_to_screen.get(target_node_id)
                if target_screen_id and target_screen_id != screen["screen_id"]:
                    screen["connections"].append(
                        {
                            "trigger": t["trigger"],
                            "target_screen_id": target_screen_id,
                            "x": t["x"],
                            "y": t["y"],
                        }
                    )
        if "raw_transitions" in screen:
            del screen["raw_transitions"]

    # Fetch screen images using Figma Image REST API
    screen_ids: list[str] = [str(s["screen_id"]) for s in screens_list]
    if screen_ids:
        print(
            f"Fetching PNG rendering URLs for {len(screen_ids)} screens from Figma Image API..."
        )
        images_map = {}
        try:
            ids_str = ",".join(screen_ids)
            img_url = (
                f"https://api.figma.com/v1/images/{file_key}?ids={ids_str}&format=png"
            )
            img_res = requests.get(img_url, headers=headers, timeout=30)
            if img_res.ok:
                images_map = img_res.json().get("images", {})
                print(f"Successfully retrieved {len(images_map)} screen image links.")
            else:
                print(f"Figma Image API returned non-OK status: {img_res.status_code}")
        except Exception as e:
            print(f"Warning: Could not fetch Figma design images: {e!s}")

        for screen in screens_list:
            sid = screen["screen_id"]
            screen["image_url"] = images_map.get(sid)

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
