import argparse
import os
import re

import docx
import openpyxl
import pypdf


def extract_text(file_path):
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".pdf":
        print("Extracting text from PDF...")
        reader = pypdf.PdfReader(file_path)
        text = ""
        for page in reader.pages:
            text += (page.extract_text() or "") + "\n"
        return text

    elif ext == ".docx":
        print("Extracting text from DOCX...")
        doc = docx.Document(file_path)
        text = "\n".join([p.text for p in doc.paragraphs])
        return text

    elif ext in [".xlsx", ".xls"]:
        print("Extracting text from Excel sheet...")
        wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
        text_lines = []
        for sheet in wb.sheetnames:
            ws = wb[sheet]
            text_lines.append(f"### Sheet: {sheet}\n")
            for row in ws.iter_rows(values_only=True):
                row_str = " | ".join(
                    [str(val) if val is not None else "" for val in row]
                )
                if row_str.replace("|", "").strip():
                    text_lines.append(row_str)
        return "\n".join(text_lines)

    else:
        # Fallback to plain text / markdown
        print("Extracting text from plain text/markdown file...")
        with open(file_path, encoding="utf-8", errors="ignore") as f:
            return f.read()


def sanitize(input_path):
    if not os.path.exists(input_path):
        print(f"Error: Input file {input_path} does not exist.")
        return

    content = extract_text(input_path)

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
