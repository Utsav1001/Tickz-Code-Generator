import json
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse

from ..config import settings
from ..schemas.structure import DiagramStructure
from ..services.template_match import match_template
from ..services.template_editor import build_dynamic_tikz_from_structure

router = APIRouter(tags=["generate"])

VENDOR_TEMPLATES_DIR = Path(__file__).resolve().parent.parent.parent.parent / "vendor" / "opentikz" / "templates"


@router.get("/jobs/{job_id}/generate")
def generate_tikz_code(job_id: str):
    """
    Generate compilable standalone TikZ code for a job:
    1. Reads structure.json and match.json
    2. Builds dynamic topological graph directly from DiagramStructure for flowcharts/diagrams
    3. Saves output to backend/storage/{job_id}/generated.tex
    """
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists() or not job_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")
        
    structure_path = job_dir / "structure.json"
    if not structure_path.exists():
        raise HTTPException(status_code=404, detail=f"structure.json not found for job {job_id}.")
        
    with open(structure_path, "r", encoding="utf-8") as f:
        structure_data = json.load(f)
        
    # Match template if match.json not present
    match_path = job_dir / "match.json"
    if match_path.exists():
        with open(match_path, "r", encoding="utf-8") as f:
            match_data = json.load(f)
    else:
        match_data = match_template(structure_data)
        with open(match_path, "w", encoding="utf-8") as f:
            json.dump(match_data, f, indent=2)
            
    template_name = match_data.get("matched_template", "flowchart")
    template_dir = VENDOR_TEMPLATES_DIR / template_name
    
    if not template_dir.exists():
        template_dir = VENDOR_TEMPLATES_DIR / "flowchart"
        template_name = "flowchart"
        
    meta_file = template_dir / "template.meta.json"
    if not meta_file.exists():
        meta_candidates = list(template_dir.glob("*.meta.json"))
        meta_file = meta_candidates[0] if meta_candidates else None
        
    tex_file = template_dir / "template.tex"
    if not tex_file.exists():
        tex_candidates = list(template_dir.glob("*.tex"))
        tex_file = tex_candidates[0] if tex_candidates else None

    # Parse validated structure
    struct_obj = DiagramStructure.model_validate(structure_data)

    # Dynamic TikZ generation directly from DiagramStructure
    final_tex = build_dynamic_tikz_from_structure(struct_obj)

    # Clean up obsolete operations.json if present
    legacy_op_path = job_dir / "operations.json"
    if legacy_op_path.exists():
        legacy_op_path.unlink()

    # Save generated.tex
    gen_tex_path = job_dir / "generated.tex"
    with open(gen_tex_path, "w", encoding="utf-8") as f:
        f.write(final_tex)
        
    return {
        "job_id": job_id,
        "template": template_name,
        "similarity_score": match_data.get("similarity_score", 1.0),
        "nodes_count": len(struct_obj.nodes),
        "edges_count": len(struct_obj.edges),
        "tex": final_tex,
        "tex_path": str(gen_tex_path)
    }


@router.get("/jobs/{job_id}/tex", response_class=PlainTextResponse)
def get_raw_tex(job_id: str):
    """Return raw LaTeX string for compilation or copying."""
    tex_path = settings.storage_dir / job_id / "generated.tex"
    if not tex_path.exists():
        res = generate_tikz_code(job_id)
        return res["tex"]
    with open(tex_path, "r", encoding="utf-8") as f:
        return f.read()
