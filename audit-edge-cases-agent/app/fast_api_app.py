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

import datetime
import json
import logging
import os
import re
import subprocess
import sys
import uuid

import google.auth
import google.auth.exceptions
import requests
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from google.adk.cli.fast_api import get_fast_api_app
from google.cloud import logging as google_cloud_logging

from app.app_utils.telemetry import setup_telemetry
from app.app_utils.typing import Feedback

load_dotenv()

try:
    setup_telemetry()
    _, project_id = google.auth.default()
    logging_client = google_cloud_logging.Client()
    logger = logging_client.logger(__name__)
except google.auth.exceptions.DefaultCredentialsError:
    logger = logging.getLogger(__name__)
    if not hasattr(logger, "log_struct"):

        def log_struct(info, severity="INFO"):
            logger.info(f"[{severity}] {info}")

        logger.log_struct = log_struct

allow_origins = (
    os.getenv("ALLOW_ORIGINS", "").split(",") if os.getenv("ALLOW_ORIGINS") else None
)

# Artifact bucket for ADK (created by Terraform, passed via env var)
logs_bucket_name = os.environ.get("LOGS_BUCKET_NAME")

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# In-memory session configuration - no persistent storage
session_service_uri = None

artifact_service_uri = f"gs://{logs_bucket_name}" if logs_bucket_name else None

# Check if GCP credentials are valid for Cloud telemetry
otel_to_cloud = True
try:
    google.auth.default()
except google.auth.exceptions.DefaultCredentialsError:
    otel_to_cloud = False

app: FastAPI = get_fast_api_app(
    agents_dir=AGENT_DIR,
    web=True,
    artifact_service_uri=artifact_service_uri,
    allow_origins=allow_origins,
    session_service_uri=session_service_uri,
    otel_to_cloud=otel_to_cloud,
)

app.title = "audit-edge-cases-agent"
app.description = "API for interacting with the Agent audit-edge-cases-agent"


# LLM call helper function for multiple model providers
def call_llm(
    model: str,
    api_key: str,
    system_instruction: str,
    user_prompt: str,
    custom_base_url: str | None = None,
) -> str:
    if custom_base_url:
        url = f"{custom_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_prompt},
            ],
        }
        res = requests.post(url, headers=headers, json=payload, timeout=30)
        try:
            res.raise_for_status()
        except requests.exceptions.HTTPError as he:
            raise Exception(
                f"HTTP Error {res.status_code} from proxy: {res.text}"
            ) from he

        try:
            res_json = res.json()
        except Exception as je:
            raise Exception(
                f"Failed to parse JSON response from proxy. Status: {res.status_code}. Raw response: {res.text[:500]}"
            ) from je

        try:
            return res_json["choices"][0]["message"]["content"]
        except Exception as ke:
            raise Exception(
                f"Unexpected response structure from proxy. Status: {res.status_code}. Response: {res_json}"
            ) from ke

    if "gemini" in model.lower():
        model_name = "gemini-2.5-flash" if "2.5" in model else "gemini-1.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": user_prompt}]}],
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "generationConfig": {"responseMimeType": "application/json"},
        }
        res = requests.post(url, json=payload, timeout=30)
        res.raise_for_status()
        res_json = res.json()
        return res_json["candidates"][0]["content"]["parts"][0]["text"]

    elif "gpt" in model.lower() or "o1" in model.lower() or "o3" in model.lower():
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_prompt},
            ],
        }
        res = requests.post(url, headers=headers, json=payload, timeout=30)
        res.raise_for_status()
        res_json = res.json()
        return res_json["choices"][0]["message"]["content"]

    elif "claude" in model.lower():
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "max_tokens": 4000,
            "system": system_instruction,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        res = requests.post(url, headers=headers, json=payload, timeout=30)
        res.raise_for_status()
        res_json = res.json()
        return res_json["content"][0]["text"]

    else:
        raise ValueError(f"Unsupported model: {model}")


# System prompt for PRD parser
EXTRACT_SYSTEM_PROMPT = """You are an expert Business Analyst. Your task is to analyze the user's PRD/User Story requirements and structure it into a comprehensive business compliance matrix in JSON format.

Specifically:
1. Identify the explicit happy path flow stages.
2. Identify all explicit business rules and system constraints.
3. Perform Gap Detection: Think critically and infer potential edge cases (e.g. frozen status, daily limits, offline, invalid permissions) that are NOT explicitly mentioned in the PRD, but are standard requirements for this kind of application.

You MUST respond ONLY with a raw JSON object matching this schema (no markdown blocks, no triple backticks, just raw JSON):
{
  "domain": "A concise name for the flow",
  "happy_paths": [
    "Step 1 -> Step 2 -> Step 3"
  ],
  "explicit_business_rules": [
    "Rule 1 description",
    "Rule 2 description"
  ],
  "inferred_edge_cases": [
    {
      "id": "EC-001",
      "scenario": "Short description of the edge case",
      "expected_behavior": "Expected system response or error handling"
    }
  ]
}"""


# Figma Accounts Management Endpoints
@app.get("/api/figma-accounts")
def get_figma_accounts():
    path = "storage/figma_accounts.json"
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@app.post("/api/figma-accounts")
async def save_figma_account(request: Request):
    data = await request.json()
    path = "storage/figma_accounts.json"
    accounts = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            accounts = json.load(f)

    account_id = data.get("id") or str(uuid.uuid4())
    account = {
        "id": account_id,
        "label": data.get("label", "Unnamed Account"),
        "token": data.get("token", ""),
    }

    accounts = [a for a in accounts if a["id"] != account_id]
    accounts.append(account)

    os.makedirs("storage", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(accounts, f, indent=2)
    return {"status": "success", "account": account}


@app.delete("/api/figma-accounts/{account_id}")
def delete_figma_account(account_id: str):
    path = "storage/figma_accounts.json"
    if not os.path.exists(path):
        return {"status": "success"}
    with open(path, encoding="utf-8") as f:
        accounts = json.load(f)
    accounts = [a for a in accounts if a["id"] != account_id]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(accounts, f, indent=2)
    return {"status": "success"}


# Audit History Endpoints
@app.get("/api/history")
def get_history():
    path = "storage/audit_history.json"
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        history = json.load(f)
        return [
            {
                "id": h["id"],
                "timestamp": h["timestamp"],
                "domain": h["domain"],
                "figma_url": h["figma_url"],
            }
            for h in history
        ]


@app.get("/api/history/{session_id}")
def get_history_detail(session_id: str):
    path = "storage/audit_history.json"
    if not os.path.exists(path):
        return JSONResponse(status_code=404, content={"error": "Session not found"})
    with open(path, encoding="utf-8") as f:
        history = json.load(f)
    for h in history:
        if h["id"] == session_id:
            return h
    return JSONResponse(status_code=404, content={"error": "Session not found"})


@app.delete("/api/history/{session_id}")
def delete_history_session(session_id: str):
    path = "storage/audit_history.json"
    if not os.path.exists(path):
        return {"status": "success"}
    with open(path, encoding="utf-8") as f:
        history = json.load(f)
    history = [h for h in history if h["id"] != session_id]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)
    return {"status": "success"}


# Split Endpoint Stage 1: Document Extract Rules Matrix
@app.post("/api/audit/extract-matrix")
async def extract_matrix_endpoint(
    file: UploadFile = File(None),
    prd_text: str = Form(None),
    model_name: str = Form("gemini-1.5-flash"),
    api_key: str = Form(""),
    custom_base_url: str = Form(None),
):
    os.makedirs("storage", exist_ok=True)
    raw_prd_path = None

    if file:
        filename = file.filename or "raw_prd.txt"
        ext = os.path.splitext(filename)[1].lower()
        raw_prd_path = f"storage/raw_prd{ext}"
        with open(raw_prd_path, "wb") as f:
            f.write(await file.read())
    elif prd_text:
        # User pasted markdown text directly
        raw_prd_path = "storage/raw_prd.md"
        with open(raw_prd_path, "w", encoding="utf-8") as f:
            f.write(prd_text)
    else:
        return JSONResponse(
            status_code=400,
            content={"error": "Either requirement file or text must be provided"},
        )

    # Run sanitizer
    try:
        subprocess.run(
            [sys.executable, "scripts/sanitizer.py", "--input", raw_prd_path],
            check=True,
        )
    except Exception as e:
        return JSONResponse(
            status_code=500, content={"error": f"PII/Secret sanitization failed: {e!s}"}
        )

    sanitized_prd_path = "storage/sanitized_prd.txt"
    with open(sanitized_prd_path, encoding="utf-8") as f:
        sanitized_content = f.read()

    # Call LLM to extract Happy Paths, Business Rules, and Edge Cases
    try:
        matrix_str = call_llm(
            model=model_name,
            api_key=api_key,
            system_instruction=EXTRACT_SYSTEM_PROMPT,
            user_prompt=sanitized_content,
            custom_base_url=custom_base_url,
        )
        matrix_str = re.sub(r"^```json\s*", "", matrix_str.strip())
        matrix_str = re.sub(r"\s*```$", "", matrix_str)
        matrix_json = json.loads(matrix_str)
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"AI PRD Matrix extraction failed: {e!s}"},
        )

    # Save required_business_matrix.json
    matrix_path = "storage/required_business_matrix.json"
    with open(matrix_path, "w", encoding="utf-8") as f:
        json.dump(matrix_json, f, indent=2)

    return matrix_json


# Split Endpoint Stage 2: Audit Figma and Produce Report
@app.post("/api/audit/run-figma-audit")
async def run_figma_audit_endpoint(request: Request):
    data = await request.json()
    matrix = data.get("matrix", {})
    figma_url = data.get("figma_url", "").strip()
    figma_token = data.get("figma_token", "").strip()

    if not matrix or not figma_url or not figma_token:
        return JSONResponse(
            status_code=400,
            content={"error": "Missing figma_url, figma_token or matrix"},
        )

    # Save the user-modified matrix
    matrix_path = "storage/required_business_matrix.json"
    with open(matrix_path, "w", encoding="utf-8") as f:
        json.dump(matrix, f, indent=2)

    # Run Figma UI Graph Parser
    try:
        os.environ["FIGMA_ACCESS_TOKEN"] = figma_token
        subprocess.run(
            [
                sys.executable,
                "scripts/ui_parser.py",
                "--url",
                figma_url,
                "--token",
                figma_token,
            ],
            check=True,
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Figma REST API extraction failed: {e!s}"},
        )

    # Run 3-Layer Auditor Logic
    try:
        subprocess.run([sys.executable, "scripts/auditor_logic.py"], check=True)
    except Exception as e:
        return JSONResponse(
            status_code=500, content={"error": f"Usability Auditor check failed: {e!s}"}
        )

    # Read outputs
    with open("storage/actual_ui_graph.json", encoding="utf-8") as f:
        ui_graph = json.load(f)
    with open("audit_report.md", encoding="utf-8") as f:
        report = f.read()

    issues = []
    if os.path.exists("storage/audit_issues.json"):
        try:
            with open("storage/audit_issues.json", encoding="utf-8") as f:
                issues = json.load(f)
        except Exception:
            issues = []

    # Save to history
    history_path = "storage/audit_history.json"
    history = []
    if os.path.exists(history_path):
        try:
            with open(history_path, encoding="utf-8") as f:
                history = json.load(f)
        except Exception:
            history = []

    session_id = str(uuid.uuid4())
    session = {
        "id": session_id,
        "timestamp": datetime.datetime.now().isoformat(),
        "domain": matrix.get("domain", "App Audit"),
        "figma_url": figma_url,
        "matrix": matrix,
        "ui_graph": ui_graph,
        "report": report,
        "issues": issues,
    }
    history.append(session)
    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)

    return session


# Ignore Issue / Arbitration Endpoint (TC-006)
@app.post("/api/audit/ignore-issue")
async def ignore_issue_endpoint(request: Request):
    data = await request.json()
    issue_text = data.get("issue_text", "").strip()
    if not issue_text:
        return JSONResponse(status_code=400, content={"error": "Missing issue_text"})

    ignored_path = "storage/ignored_decisions.json"
    ignored = []
    if os.path.exists(ignored_path):
        try:
            with open(ignored_path, encoding="utf-8") as f:
                ignored = json.load(f)
        except Exception:
            ignored = []

    if issue_text not in ignored:
        ignored.append(issue_text)
        with open(ignored_path, "w", encoding="utf-8") as f:
            json.dump(ignored, f, indent=2)

    # Re-run auditor logic to regenerate markdown report with the ignored issue omitted
    try:
        subprocess.run([sys.executable, "scripts/auditor_logic.py"], check=True)
    except Exception:
        pass

    return {"status": "success", "ignored": ignored}


@app.post("/feedback")
def collect_feedback(feedback: Feedback) -> dict[str, str]:
    """Collect and log feedback."""
    logger.log_struct(feedback.model_dump(), severity="INFO")
    return {"status": "success"}


# Serve static dashboard app
os.makedirs("app/static", exist_ok=True)
app.mount("/dashboard", StaticFiles(directory="app/static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
