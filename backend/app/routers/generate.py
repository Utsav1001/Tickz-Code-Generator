import json
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse

from ..config import settings
from ..schemas.structure import DiagramStructure
from ..schemas.plot import PlotSpec
from ..services.template_match import match_template
from ..services.template_editor import build_dynamic_tikz_from_structure
from ..services.plot_generator import build_pgfplots_from_spec
from ..services.job_stages import update_job_stage

router = APIRouter(tags=["generate"])

VENDOR_TEMPLATES_DIR = Path(__file__).resolve().parent.parent.parent.parent / "vendor" / "opentikz" / "templates"


@router.post("/jobs/{job_id}/generate")
@router.get("/jobs/{job_id}/generate")
def generate_tikz_code(job_id: str):
    """
    Generate compilable standalone TikZ/pgfplots code for a job:
    1. Reads structure.json and match.json
    2. Builds dynamic topological graph for flowcharts or pgfplots for function plots
    3. Saves output to backend/storage/{job_id}/generated.tex
    Tracks live stage: generate.
    """
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists() or not job_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")
        
    structure_path = job_dir / "structure.json"
    if not structure_path.exists():
        raise HTTPException(status_code=404, detail=f"structure.json not found for job {job_id}.")

    update_job_stage(
        job_id,
        "generate",
        "active",
        "Synthesizing Okabe-Ito standalone LaTeX syntax and layout..."
    )
        
    try:
        with open(structure_path, "r", encoding="utf-8") as f:
            structure_data = json.load(f)

        gen_tex_path = job_dir / "generated.tex"

        # Check diagram type
        if structure_data.get("diagram_type") == "plot":
            plot_spec = PlotSpec.model_validate(structure_data)
            final_tex = build_pgfplots_from_spec(plot_spec)

            with open(gen_tex_path, "w", encoding="utf-8") as f:
                f.write(final_tex)

            curves_cnt = len(plot_spec.curves)
            update_job_stage(
                job_id,
                "generate",
                "completed",
                f"Synthesized pgfplots standalone LaTeX ({curves_cnt} curve{'s' if curves_cnt != 1 else ''})"
            )

            return {
                "job_id": job_id,
                "template": "pgfplots",
                "diagram_type": "plot",
                "curves_count": curves_cnt,
                "similarity_score": 1.0,
                "tex": final_tex,
                "tex_path": str(gen_tex_path)
            }
            
        # Flowchart / Block Diagram path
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

        # Parse validated structure
        struct_obj = DiagramStructure.model_validate(structure_data)

        # Dynamic TikZ generation directly from DiagramStructure
        final_tex = build_dynamic_tikz_from_structure(struct_obj)

        # Clean up obsolete operations.json if present
        legacy_op_path = job_dir / "operations.json"
        if legacy_op_path.exists():
            legacy_op_path.unlink()

        # Save generated.tex
        with open(gen_tex_path, "w", encoding="utf-8") as f:
            f.write(final_tex)

        update_job_stage(
            job_id,
            "generate",
            "completed",
            f"Synthesized Okabe-Ito standalone TikZ ({len(struct_obj.nodes)} nodes, {len(struct_obj.edges)} edges)"
        )
            
        return {
            "job_id": job_id,
            "template": template_name,
            "similarity_score": match_data.get("similarity_score", 1.0),
            "nodes_count": len(struct_obj.nodes),
            "edges_count": len(struct_obj.edges),
            "tex": final_tex,
            "tex_path": str(gen_tex_path)
        }
    except Exception as e:
        update_job_stage(job_id, "generate", "failed", "TikZ generation failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")


@router.get("/jobs/{job_id}/tex", response_class=PlainTextResponse)
def get_raw_tex(job_id: str):
    """Return raw LaTeX string for compilation or copying."""
    tex_path = settings.storage_dir / job_id / "generated.tex"
    if not tex_path.exists():
        res = generate_tikz_code(job_id)
        return res["tex"]
    with open(tex_path, "r", encoding="utf-8") as f:
        return f.read()
