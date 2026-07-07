---
name: prd-logic-extractor
description: Processes multi-source requirement documents (PRD, User Stories, Epic briefs) to build a unified business matrix, while proactively uncovering hidden or unaddressed logical edge cases.
---
# Skill: PRD Logic Extractor & Gap Detector

## Description
Processes multi-source requirement documents (PRD, User Stories, Epic briefs) to build a unified business matrix, while proactively uncovering hidden or unaddressed logical edge cases.

## Triggers & Input
- Ingestion of a new product requirement text string or PDF file.
- Requires execution of the local `sanitizer.py` script prior to processing.

## Tools & Scripts Used
- Local Sandbox Command: `python3 scripts/sanitizer.py --input <file_path>`

## Execution Steps
1. Parse the sanitized input requirement document.
2. Structure the data into domains containing explicit Happy Paths, Error handling scenarios, and explicit System Constraints.
3. Apply analytical reasoning to run "PRD Gap Detection": Look for unstated assumptions (e.g., missing connectivity failure states, boundary limits, user status/permission restrictions).
4. Merge explicit rules and inferred edge cases into a unified schema.

## Output Format
Saves the state directly to `storage/required_business_matrix.json` with the following structure:
```json
{
  "domain": "string",
  "happy_paths": [],
  "explicit_business_rules": [],
  "inferred_edge_cases": [
    { "id": "EC-001", "scenario": "string", "expected_behavior": "string" }
  ]
}
```
