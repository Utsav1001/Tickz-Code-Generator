import json
import time
import uuid
from typing import Any, Dict, Union
from fastapi import APIRouter, HTTPException, Query, Body
from ..config import settings
from ..schemas.structure import DiagramStructure, validate_diagram_for_save
from ..schemas.plot import PlotSpec
from ..services.storage_client import save_job_file
from ..services.template_editor import (
    build_faithful_tikz_from_structure,
    autolayout_diagram_structure,
)
from ..services.plot_generator import build_pgfplots_from_spec
from ..services.recompile_service import recompile_job_tex
from ..services.render_svg import generate_vector_svg_from_structure, generate_vector_svg_from_plot_spec

router = APIRouter(tags=["structure"])


def _get_job_dir(job_id: str):
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists() or not job_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")
    return job_dir


@router.post("/jobs/scratch")
def create_scratch_diagram():
    """
    Create a blank/starter diagram job so the user can open the Visual Editor directly
    without uploading a sketch first.
    """
    job_id = f"scratch-{uuid.uuid4().hex[:8]}"
    starter = {
        "diagram_type": "flowchart",
        "nodes": [
            {
                "id": "n1",
                "type": "terminal",
                "label": "Start",
                "approx_position": {"x": 500, "y": 250},
                "bbox": {"x": 0.5, "y": 0.25, "w": 0.16, "h": 0.08},
            },
            {
                "id": "n2",
                "type": "process",
                "label": "Process Step",
                "approx_position": {"x": 500, "y": 550},
                "bbox": {"x": 0.5, "y": 0.55, "w": 0.2, "h": 0.09},
            },
        ],
        "edges": [
            {
                "from_id": "n1",
                "to_id": "n2",
                "label": None,
                "bidirectional": False,
            }
        ],
    }
    serialized = json.dumps(starter, indent=2)
    save_job_file(job_id, "structure.json", serialized, content_type="application/json")
    save_job_file(job_id, "structure_original.json", serialized, content_type="application/json")
    return {"job_id": job_id, "structure": starter}


@router.get("/jobs/{job_id}/structure")
def get_job_structure(job_id: str):
    """
    Retrieve extracted DiagramStructure or PlotSpec JSON for a given job.
    """
    job_dir = _get_job_dir(job_id)
    structure_path = job_dir / "structure.json"
    if not structure_path.exists():
        raise HTTPException(status_code=404, detail=f"Structure JSON not found for job {job_id}.")

    try:
        return json.loads(structure_path.read_text(encoding="utf-8"))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read structure JSON: {str(e)}")


@router.put("/jobs/{job_id}/diagram")
def save_edited_diagram(job_id: str, payload: Dict[str, Any] = Body(...)):
    """
    Validate and save an edited DiagramStructure or PlotSpec JSON as the single source of truth.
    Preserves structure_original.json on first edit and stores versioned snapshots in Supabase/storage.
    """
    job_dir = _get_job_dir(job_id)
    structure_path = job_dir / "structure.json"
    original_path = job_dir / "structure_original.json"

    # Preserve original extraction on first visual edit so Reset works
    if structure_path.exists() and not original_path.exists():
        original_path.write_text(structure_path.read_text(encoding="utf-8"), encoding="utf-8")

    try:
        if payload.get("diagram_type") == "plot":
            validated: Union[DiagramStructure, PlotSpec] = PlotSpec.model_validate(payload)
        else:
            validated = DiagramStructure.model_validate(payload)
            validate_diagram_for_save(validated)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Invalid diagram payload: {str(e)}")

    serialized = json.dumps(validated.model_dump(), indent=2)
    save_job_file(job_id, "structure.json", serialized, content_type="application/json")

    version_name = f"versions/structure_{int(time.time() * 1000)}.json"
    version_url = save_job_file(job_id, version_name, serialized, content_type="application/json")

    return {
        "job_id": job_id,
        "status": "saved",
        "version_url": version_url,
        "structure": validated.model_dump(),
    }


@router.post("/jobs/{job_id}/diagram/reset")
def reset_diagram_to_original(job_id: str):
    """
    Restore structure.json from structure_original.json (if saved) and clear edited.tex.
    """
    job_dir = _get_job_dir(job_id)
    original_path = job_dir / "structure_original.json"
    structure_path = job_dir / "structure.json"

    if original_path.exists():
        content = original_path.read_text(encoding="utf-8")
        save_job_file(job_id, "structure.json", content, content_type="application/json")
    elif structure_path.exists():
        content = structure_path.read_text(encoding="utf-8")
    else:
        raise HTTPException(status_code=404, detail="No diagram structure found to reset.")

    edited_tex = job_dir / "edited.tex"
    if edited_tex.exists():
        edited_tex.unlink()

    return {
        "job_id": job_id,
        "status": "reset",
        "structure": json.loads(content),
    }


@router.delete("/jobs/{job_id}/edited-tex")
def discard_manual_code_edits(job_id: str):
    """
    Discard manual TikZ edits (edited.tex) so visual editing can resume cleanly from structure.json.
    """
    job_dir = _get_job_dir(job_id)
    edited_tex = job_dir / "edited.tex"
    if edited_tex.exists():
        edited_tex.unlink()
    return {"job_id": job_id, "status": "discarded"}


@router.post("/jobs/{job_id}/tikz")
def generate_faithful_tikz(
    job_id: str,
    compile: bool = Query(False, description="Also run sandboxed LaTeX compile and return SVG or parsed error"),
):
    """
    Generate TikZ from the saved structure.json in 'faithful' mode (preserving user coordinates).
    If ?compile=true, runs sandboxed compilation and returns SVG or parsed line/error.
    """
    job_dir = _get_job_dir(job_id)
    structure_path = job_dir / "structure.json"
    if not structure_path.exists():
        raise HTTPException(status_code=404, detail=f"structure.json not found for job {job_id}.")

    data = json.loads(structure_path.read_text(encoding="utf-8"))
    if data.get("diagram_type") == "plot":
        spec = PlotSpec.model_validate(data)
        tex = build_pgfplots_from_spec(spec)
        fallback_svg = generate_vector_svg_from_plot_spec(spec)
    else:
        struct = DiagramStructure.model_validate(data)
        tex = build_faithful_tikz_from_structure(struct)
        fallback_svg = generate_vector_svg_from_structure(struct)

    save_job_file(job_id, "generated.tex", tex, content_type="text/plain")
    edited_tex = job_dir / "edited.tex"
    if edited_tex.exists():
        edited_tex.unlink()
    svg_cache = job_dir / "output.svg"
    if svg_cache.exists():
        svg_cache.unlink()

    if not compile:
        return {
            "job_id": job_id,
            "tex_content": tex,
            "svg_content": fallback_svg,
            "compiled": False,
        }

    comp_res = recompile_job_tex(job_id, tex)
    # Keep edited.tex cleared since this was generated from structure.json
    if edited_tex.exists():
        edited_tex.unlink()

    svg_content = fallback_svg
    out_svg = job_dir / "output.svg"
    if comp_res.get("success") and out_svg.exists():
        svg_content = out_svg.read_text(encoding="utf-8")

    return {
        "job_id": job_id,
        "tex_content": tex,
        "compiled": bool(comp_res.get("success")),
        "svg_content": svg_content,
        "pdf_url": comp_res.get("pdf_url"),
        "error": comp_res.get("error"),
        "line": comp_res.get("line"),
        "log": comp_res.get("log"),
    }


@router.post("/jobs/{job_id}/autolayout")
def autolayout_job_diagram(job_id: str):
    """
    Re-run tidy layered autolayout on the current diagram structure.json and save + return it.
    """
    job_dir = _get_job_dir(job_id)
    structure_path = job_dir / "structure.json"
    if not structure_path.exists():
        raise HTTPException(status_code=404, detail=f"structure.json not found for job {job_id}.")

    data = json.loads(structure_path.read_text(encoding="utf-8"))
    if data.get("diagram_type") == "plot":
        return {"job_id": job_id, "structure": data}

    original_path = job_dir / "structure_original.json"
    if not original_path.exists():
        original_path.write_text(structure_path.read_text(encoding="utf-8"), encoding="utf-8")

    struct = DiagramStructure.model_validate(data)
    laid_out = autolayout_diagram_structure(struct)
    serialized = json.dumps(laid_out.model_dump(), indent=2)
    save_job_file(job_id, "structure.json", serialized, content_type="application/json")

    return {
        "job_id": job_id,
        "status": "autolayout_applied",
        "structure": laid_out.model_dump(),
    }
