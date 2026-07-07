---
name: figma-topology-analyzer
description: Extracts the structural, operational, and visual map of an active design workspace on Figma, converting visual connections into a machine-readable UI Graph.
---
# Skill: Figma Topology Analyzer

## Description
Extracts the structural, operational, and visual map of an active design workspace on Figma, converting visual connections into a machine-readable UI Graph.

## Triggers & Prerequisites
- Triggered automatically after Checkpoint 1 confirmation.
- Requires an authenticated session via the Figma MCP Server using a valid `Figma Access Token`.

## Tools & MCP Functions Used
- `figma_mcp_server.get_document_tree`
- `figma_mcp_server.get_prototype_graph`
- Multimodal Vision LLM Processing.

## Execution Steps
1. Call the Figma MCP server to traverse the target design node frames and layout trees.
2. Trace all `prototypeConnections` to record user interaction paths (e.g., clicking Button X routes to Screen Y).
3. Process visual frame screenshots via Vision LLM to read micro-copy, confirm visual component structure, and detect active/disabled button states.
4. Abstract this system metadata away from raw design files into a synchronized application layout model.

## Output Format
Saves the state directly to `storage/actual_ui_graph.json`:
```json
{
  "screens": [
    {
      "screen_id": "string",
      "name": "string",
      "elements": [
        { "type": "button", "label": "string", "state": "active/disabled" }
      ],
      "connections": [
        { "trigger": "click", "target_screen_id": "string" }
      ]
    }
  ]
}
```
