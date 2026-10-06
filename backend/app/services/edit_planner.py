import os
import json
import re
from typing import Dict, Any, Union, Tuple, Optional
from pathlib import Path
from groq import Groq
from pydantic import ValidationError

from ..config import settings
from ..schemas.structure import DiagramStructure
from ..schemas.operations import OperationList, SetLabel, SetParameter, ChangeShape, AddProcessStep, AddDecision


def clean_json_response(raw_text: str) -> str:
    """Extract clean JSON substring from LLM response."""
    text = raw_text.strip()
    if text.startswith("```"):
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if match:
            return match.group(1).strip()
    return text


def deterministic_fallback_planner(structure: dict, edit_contract: dict) -> OperationList:
    """
    Deterministic rule-based alignment between diagram graph nodes and template macros.
    Guarantees valid compilation even in offline mode without LLM calls.
    """
    nodes = structure.get("nodes", [])
    edges = structure.get("edges", [])
    
    operations = []
    
    # Classify nodes by type & position
    start_nodes = [n for n in nodes if n.get("type") == "start"]
    end_nodes = [n for n in nodes if n.get("type") == "end"]
    decision_nodes = [n for n in nodes if n.get("type") == "decision"]
    process_nodes = [n for n in nodes if n.get("type") in ["process", "io"]]
    
    # 1. Start label
    if start_nodes:
        operations.append(SetLabel(op="set_label", macro=r"\startlabel", value=start_nodes[0].get("label", "Start")))
        
    # 2. End label
    if end_nodes:
        operations.append(SetLabel(op="set_label", macro=r"\endlabel", value=end_nodes[0].get("label", "End")))
        
    # 3. Decision label
    if decision_nodes:
        operations.append(SetLabel(op="set_label", macro=r"\checklabel", value=decision_nodes[0].get("label", "Valid?")))
        
    # 4. Process labels
    if process_nodes:
        # Sort process nodes vertically by approx_position y
        sorted_procs = sorted(process_nodes, key=lambda n: n.get("approx_position", {}).get("y", 0) if isinstance(n.get("approx_position"), dict) else (n.get("approx_position")[1] if isinstance(n.get("approx_position"), (list, tuple)) else 0))
        
        if len(sorted_procs) >= 1:
            operations.append(SetLabel(op="set_label", macro=r"\readlabel", value=sorted_procs[0].get("label", "Read input")))
        if len(sorted_procs) >= 2:
            operations.append(SetLabel(op="set_label", macro=r"\proclabel", value=sorted_procs[1].get("label", "Process data")))
        if len(sorted_procs) >= 3:
            operations.append(SetLabel(op="set_label", macro=r"\errorlabel", value=sorted_procs[2].get("label", "Report error")))
            
    # 5. Edge branch labels
    for e in edges:
        lbl = e.get("label")
        if lbl:
            low = lbl.lower()
            if "yes" in low or "true" in low or "ok" in low:
                operations.append(SetLabel(op="set_label", macro=r"\yeslabel", value=lbl))
            elif "no" in low or "false" in low or "err" in low:
                operations.append(SetLabel(op="set_label", macro=r"\nolabel", value=lbl))
            elif "retry" in low or "loop" in low:
                operations.append(SetLabel(op="set_label", macro=r"\looplabel", value=lbl))
                
    return OperationList(template_name="flowchart", operations=operations)


SYSTEM_PROMPT = r"""You are an expert LaTeX and TikZ compiler assistant.
Your task is to plan the exact parametric edit operations needed to transform a base OpenTikZ template into the user's target diagram structure.

Input:
1. "diagram_structure": The graph structure extracted from a hand-drawn diagram (nodes, types, labels, edges).
2. "edit_contract": The template's formal contract (parameters, macros, styles, and allowed operations).

Output Requirement:
You must output ONLY valid JSON adhering strictly to this schema:
{
  "template_name": "flowchart",
  "operations": [
    {"op": "set_label", "macro": "\\startlabel", "value": "USER LOGIN"},
    {"op": "set_label", "macro": "\\readlabel", "value": "Enter Credentials"},
    {"op": "set_label", "macro": "\\checklabel", "value": "Auth OK?"},
    {"op": "set_label", "macro": "\\proclabel", "value": "Grant Token"},
    {"op": "set_label", "macro": "\\endlabel", "value": "DASHBOARD"},
    {"op": "set_label", "macro": "\\errorlabel", "value": "Lock Account"},
    {"op": "set_label", "macro": "\\yeslabel", "value": "Yes"},
    {"op": "set_label", "macro": "\\nolabel", "value": "No"}
  ]
}

Rules:
1. Map every user node label to its semantic role in the template (\startlabel, \readlabel, \checklabel, \proclabel, \endlabel, \errorlabel).
2. Map edge branch labels to \yeslabel, \nolabel, \looplabel.
3. Keep all macros prefixed with double backslash (e.g. "\\startlabel").
4. Return ONLY JSON with no conversational text or markdown explanation.
"""


def plan_edits(
    structure_json: Union[dict, DiagramStructure, str, Path],
    edit_contract: Union[dict, Any],
    model: str = "openai/gpt-oss-120b",
    max_retries: int = 3
) -> OperationList:
    """
    Plan the exact sequence of edit operations to adapt an OpenTikZ template
    to the extracted DiagramStructure using Groq LLM with Pydantic validation & retry logic.
    """
    if isinstance(structure_json, (str, Path)):
        with open(structure_json, "r", encoding="utf-8") as f:
            struct_data = json.load(f)
    elif isinstance(structure_json, DiagramStructure):
        struct_data = structure_json.model_dump()
    else:
        struct_data = structure_json
        
    api_key = settings.groq_api_key or os.getenv("GROQ_API_KEY")
    if not api_key:
        return deterministic_fallback_planner(struct_data, edit_contract)
        
    client = Groq(api_key=api_key)
    
    user_prompt = f"""Plan the edit operations for this diagram:

Diagram Structure:
{json.dumps(struct_data, indent=2)}

Template Edit Contract:
{json.dumps(edit_contract, indent=2)}
"""

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt}
    ]

    candidate_models = [model, "openai/gpt-oss-120b", "qwen/qwen3.8-27b", "groq/compound", "llama-3.3-70b-versatile"]
    selected_model = model

    last_error = ""
    for attempt in range(max_retries + 1):
        try:
            current_model = candidate_models[min(attempt, len(candidate_models) - 1)]
            response = client.chat.completions.create(
                model=current_model,
                messages=messages,
                temperature=0.1,
                max_tokens=2048,
                response_format={"type": "json_object"}
            )
            
            raw_content = response.choices[0].message.content or ""
            clean_content = clean_json_response(raw_content)
            parsed_data = json.loads(clean_content)
            
            # Validate with Pydantic
            op_list = OperationList.model_validate(parsed_data)
            return op_list

        except (json.JSONDecodeError, ValidationError, Exception) as e:
            last_error = str(e)
            if attempt < max_retries:
                messages.append({"role": "assistant", "content": raw_content if 'raw_content' in locals() else ""})
                messages.append({
                    "role": "user",
                    "content": f"Schema validation error:\n{last_error}\nPlease fix and return valid OperationList JSON."
                })
            else:
                # If API fails after retries, use deterministic fallback
                return deterministic_fallback_planner(struct_data, edit_contract)

    return deterministic_fallback_planner(struct_data, edit_contract)
