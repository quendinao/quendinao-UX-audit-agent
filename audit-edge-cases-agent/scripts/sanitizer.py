import argparse
import os
import re


def sanitize(input_path):
    if not os.path.exists(input_path):
        print(f"Error: Input file {input_path} does not exist.")
        return

    with open(input_path, encoding="utf-8", errors="ignore") as f:
        content = f.read()

    # Redact potential API keys (simple pattern)
    content = re.sub(
        r'(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*["\']?[a-zA-Z0-9_\-\.\~]{16,}["\']?',
        r"\1: [REDACTED]",
        content,
    )

    # Redact email addresses
    content = re.sub(r"[\w\.-]+@[\w\.-]+\.\w+", "[EMAIL_REDACTED]", content)

    os.makedirs("storage", exist_ok=True)
    out_path = os.path.join("storage", "sanitized_prd.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"Sanitization complete. Cleaned document saved to: {out_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input", required=True, help="Input requirement document path"
    )
    args = parser.parse_args()
    sanitize(args.input)
