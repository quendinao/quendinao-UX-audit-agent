import json
import os
import subprocess


def run_sanitizer(input_path: str) -> str:
    """Runs the local sanitizer.py script to redact sensitive data from the input document.

    Args:
        input_path: The file path of the input requirements document.

    Returns:
        A success message with the path of the sanitized output file.
    """
    try:
        result = subprocess.run(
            ["python", "scripts/sanitizer.py", "--input", input_path],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()
    except Exception as e:
        return f"Error running sanitizer: {e!s}"


def save_business_matrix(matrix_json_str: str) -> str:
    """Saves the extracted business rules and edge cases matrix to local storage.

    Args:
        matrix_json_str: A JSON string containing the extracted domains, happy paths,
                         business rules, and inferred edge cases.

    Returns:
        A confirmation message.
    """
    try:
        matrix = json.loads(matrix_json_str)
        os.makedirs("storage", exist_ok=True)
        out_path = os.path.join("storage", "required_business_matrix.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(matrix, f, indent=2)
        return f"Successfully saved business matrix to {out_path}"
    except Exception as e:
        return f"Error saving business matrix: {e!s}"


def run_ui_topology_analyzer(figma_url: str) -> str:
    """Triggers figma-topology-analyzer script to connect to Figma REST API, trace prototype connections, and construct the actual UI Graph.

    Args:
        figma_url: The URL or ID of the Figma design file.

    Returns:
        A success message with the path of the actual UI Graph JSON.
    """
    try:
        token = os.environ.get("FIGMA_ACCESS_TOKEN", "mock_token")
        result = subprocess.run(
            ["python", "scripts/ui_parser.py", "--url", figma_url, "--token", token],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()
    except Exception as e:
        return f"Error running UI parser: {e!s}"


def run_3_layer_audit() -> str:
    """Executes the local auditor_logic.py script to compare required_business_matrix.json against actual_ui_graph.json across 3 layers (Compliance, Coverage, Heuristics).

    Returns:
        The text output of the audit logic indicating success or details.
    """
    try:
        result = subprocess.run(
            ["python", "scripts/auditor_logic.py"],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()
    except Exception as e:
        return f"Error running auditor logic: {e!s}"


def request_user_input(prompt: str) -> str:
    """Requests user confirmation or guidance at specific checkpoints (Vibe Audit Dashboard mock).

    Args:
        prompt: The checkpoint question or choice presented to the user.

    Returns:
        The user's decision or input.
    """
    print(f"\n[HITL Checkpoint Required]: {prompt}")
    user_input = input("Enter your decision/input: ")
    return user_input
