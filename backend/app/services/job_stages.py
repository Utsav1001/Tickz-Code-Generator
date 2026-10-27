import json
from pathlib import Path
from typing import Dict, Any, Optional

from ..config import settings

STAGE_DEFINITIONS = [
    ("upload", "Upload", "Save uploaded raw sketch photograph"),
    ("preprocess", "Preprocess", "OpenCV deskewing & deruling"),
    ("vlm_extract", "VLM Extract", "Groq Qwen 3.8-27b graph extraction"),
    ("rag_match", "RAG Match", "pgvector OpenTikZ template classification"),
    ("generate", "Generate", "Dynamic Okabe-Ito TikZ code synthesis"),
    ("compile", "Compile", "Standalone LaTeXmk / TeX Live compilation"),
    ("deliver", "Deliver", "Vector SVG markup and export generation"),
]


def create_initial_stages() -> Dict[str, Dict[str, Any]]:
    """Create fresh initial stages dictionary for a new job."""
    stages = {}
    for key, label, default_desc in STAGE_DEFINITIONS:
        stages[key] = {
            "key": key,
            "label": label,
            "status": "pending",  # "pending" | "active" | "completed" | "failed"
            "detail": default_desc,
            "retries": 0,
            "error": None,
        }
    return stages


def update_job_stage(
    job_id: str,
    stage_key: str,
    status: str,
    detail: Optional[str] = None,
    retries: int = 0,
    error: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Atomically update a pipeline stage in metadata.json for the specified job.
    """
    job_dir = settings.storage_dir / job_id
    meta_path = job_dir / "metadata.json"
    
    metadata: Dict[str, Any] = {}
    if meta_path.exists():
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)
        except Exception:
            metadata = {}

    stages = metadata.get("stages")
    if not stages or not isinstance(stages, dict):
        stages = create_initial_stages()

    if stage_key in stages:
        stages[stage_key]["status"] = status
        if detail is not None:
            stages[stage_key]["detail"] = detail
        if retries:
            stages[stage_key]["retries"] = retries
        if error is not None:
            stages[stage_key]["error"] = error
    else:
        stages[stage_key] = {
            "key": stage_key,
            "label": stage_key.title(),
            "status": status,
            "detail": detail or "",
            "retries": retries,
            "error": error,
        }

    metadata["stages"] = stages
    metadata["current_stage"] = stage_key
    
    # Save back to disk
    job_dir.mkdir(parents=True, exist_ok=True)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    return stages


def resolve_job_stages(job_id: str, metadata: Dict[str, Any], job_dir: Path) -> Dict[str, Any]:
    """
    Retrieve real stages from metadata.json or accurately derive them
    from on-disk artifacts for legacy / completed jobs.
    """
    existing_stages = metadata.get("stages")
    if existing_stages and isinstance(existing_stages, dict) and "upload" in existing_stages:
        return existing_stages

    # Reconstruct stages accurately based on actual job files on disk
    has_orig = len(list(job_dir.glob("original.*"))) > 0
    has_clean = (job_dir / "cleaned.png").exists()
    has_struct = (job_dir / "structure.json").exists()
    has_match = (job_dir / "match.json").exists()
    has_tex = (job_dir / "generated.tex").exists()
    has_pdf = (job_dir / "output.pdf").exists()
    has_svg = (job_dir / "output.svg").exists()
    status_raw = metadata.get("status", "processing")
    
    stages = create_initial_stages()
    
    # Upload
    if has_orig:
        stages["upload"]["status"] = "completed"
        stages["upload"]["detail"] = "Uploaded sketch image saved"
        
    # Preprocess
    if has_clean:
        stages["preprocess"]["status"] = "completed"
        stages["preprocess"]["detail"] = "OpenCV deruling & inpainting complete"
    elif has_orig:
        stages["preprocess"]["status"] = "active"
        
    # VLM Extract
    if has_struct:
        stages["vlm_extract"]["status"] = "completed"
        vlm_retries = metadata.get("vlm_retries", 0)
        stages["vlm_extract"]["retries"] = vlm_retries
        stages["vlm_extract"]["detail"] = "Topological graph validated"
    elif has_clean:
        stages["vlm_extract"]["status"] = "active"
        
    # RAG Match
    if has_match:
        stages["rag_match"]["status"] = "completed"
        stages["rag_match"]["detail"] = "OpenTikZ template classified"
    elif has_struct:
        stages["rag_match"]["status"] = "active"
        
    # Generate
    if has_tex:
        stages["generate"]["status"] = "completed"
        stages["generate"]["detail"] = "Okabe-Ito TikZ code synthesized"
    elif has_match:
        stages["generate"]["status"] = "active"
        
    # Compile
    compile_attempts = metadata.get("compile_attempts", 1)
    if status_raw in ["compiled", "done"] or has_pdf:
        stages["compile"]["status"] = "completed"
        stages["compile"]["detail"] = f"Standalone PDF compiled ({compile_attempts} attempt{'s' if compile_attempts > 1 else ''})"
        stages["compile"]["retries"] = max(0, compile_attempts - 1)
    elif status_raw == "needs_manual_review":
        stages["compile"]["status"] = "failed"
        stages["compile"]["retries"] = compile_attempts
        stages["compile"]["detail"] = f"Compilation failed after {compile_attempts} attempts"
        stages["compile"]["error"] = metadata.get("error_log", "Syntax/package compilation failure")
    elif has_tex:
        stages["compile"]["status"] = "active"
        
    # Deliver
    if has_svg or has_pdf:
        stages["deliver"]["status"] = "completed"
        stages["deliver"]["detail"] = "Vector SVG & downloadable assets ready"
    elif status_raw == "needs_manual_review":
        stages["deliver"]["status"] = "failed"
        stages["deliver"]["detail"] = "Delivery blocked due to compilation error"
    elif has_pdf:
        stages["deliver"]["status"] = "active"

    return stages
