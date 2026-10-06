import json
from pathlib import Path
from typing import Dict, Any, Union, List
import numpy as np

from ..config import settings
from .embeddings import embed_text
from ..schemas.structure import DiagramStructure


def serialize_structure_to_query(structure: Union[dict, DiagramStructure]) -> str:
    """
    Serialize a DiagramStructure into a rich semantic text description
    capturing node types, decision points, loop structures, and labels.
    """
    if isinstance(structure, DiagramStructure):
        data = structure.model_dump()
    elif isinstance(structure, dict):
        data = structure
    else:
        raise ValueError("Invalid structure format. Expected dict or DiagramStructure.")
        
    nodes = data.get("nodes", [])
    edges = data.get("edges", [])
    
    # 1. Count node types
    type_counts = {}
    labels = []
    has_decision = False
    has_io = False
    
    for n in nodes:
        t = n.get("type", "process")
        type_counts[t] = type_counts.get(t, 0) + 1
        lbl = n.get("label", "").strip()
        if lbl:
            labels.append(lbl)
        if t == "decision":
            has_decision = True
        elif t == "io":
            has_io = True
            
    # 2. Analyze edges for branches and loops
    branch_labels = []
    has_loop = False
    node_id_map = {n.get("id"): n for n in nodes}
    
    for e in edges:
        lbl = e.get("label")
        if lbl:
            branch_labels.append(lbl)
            if "retry" in lbl.lower() or "loop" in lbl.lower() or "repeat" in lbl.lower():
                has_loop = True
                
    # 3. Construct descriptive representation
    type_summary = ", ".join([f"{count} {ntype}" for ntype, count in type_counts.items()])
    
    parts = []
    if has_decision and ("start" in type_counts or "process" in type_counts):
        parts.append("Flowchart diagram with control flow, algorithm steps, decision diamonds, and branch routing.")
    else:
        parts.append("System architecture and block diagram with connected components and processes.")
        
    parts.append(f"Components: {type_summary}.")
    if labels:
        parts.append(f"Labels: {', '.join(labels[:12])}.")
    if branch_labels:
        parts.append(f"Decision branches: {', '.join(branch_labels)}.")
    if has_loop:
        parts.append("Contains feedback loop and retry transitions.")
        
    return " ".join(parts)


def match_template(
    structure_json: Union[dict, DiagramStructure, str, Path],
    top_k: int = 3
) -> Dict[str, Any]:
    """
    Match a diagram structure against all indexed OpenTikZ templates using
    dense embedding cosine similarity.
    
    Args:
        structure_json: DiagramStructure object, dict, or path to structure.json
        top_k: Number of top candidate templates to return
        
    Returns:
        Dict with matched_template, similarity_score, candidate_matches, and query_summary.
    """
    if isinstance(structure_json, (str, Path)):
        with open(structure_json, "r", encoding="utf-8") as f:
            structure_data = json.load(f)
    elif isinstance(structure_json, DiagramStructure):
        structure_data = structure_json.model_dump()
    else:
        structure_data = structure_json
        
    query_text = serialize_structure_to_query(structure_data)
    query_vector = np.array(embed_text(query_text), dtype=np.float32)
    
    # Load indexed templates (from local cache or database)
    cache_path = settings.storage_dir / "indexed_templates.json"
    if not cache_path.exists():
        # Run indexing if cache doesn't exist yet
        from ..scripts.index_templates import index_all_templates
        index_all_templates()
        
    with open(cache_path, "r", encoding="utf-8") as f:
        indexed_templates = json.load(f)
        
    # Calculate cosine similarity against all templates
    scored_candidates = []
    for tpl in indexed_templates:
        tpl_vec = np.array(tpl["embedding"], dtype=np.float32)
        
        # Dot product for normalized vectors
        norm_q = np.linalg.norm(query_vector)
        norm_t = np.linalg.norm(tpl_vec)
        if norm_q > 0 and norm_t > 0:
            sim = float(np.dot(query_vector, tpl_vec) / (norm_q * norm_t))
        else:
            sim = 0.0
            
        scored_candidates.append({
            "template_name": tpl["template_name"],
            "display_name": tpl.get("display_name", tpl["template_name"]),
            "score": round(sim, 4),
            "tags": tpl.get("tags", [])
        })
        
    scored_candidates.sort(key=lambda x: x["score"], reverse=True)
    best = scored_candidates[0] if scored_candidates else {"template_name": "flowchart", "score": 1.0}
    
    return {
        "matched_template": best["template_name"],
        "display_name": best.get("display_name", best["template_name"]),
        "similarity_score": best["score"],
        "candidate_matches": scored_candidates[:top_k],
        "query_summary": query_text
    }
