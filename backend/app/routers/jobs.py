import json
from pathlib import Path
from fastapi import APIRouter, HTTPException
from ..config import settings
from ..services.render_svg import pdf_to_svg
from ..services.storage_client import get_job_file_url

router = APIRouter(tags=["jobs"])


@router.get("/jobs/{job_id}")
def get_job_details(job_id: str):
    """
    Retrieve full job status and static resource URLs (original, cleaned, generated.tex, output.pdf, output.svg).
    """
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists() or not job_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")
        
    # Read metadata.json if available
    meta_path = job_dir / "metadata.json"
    metadata = {}
    if meta_path.exists():
        try:
            with open(meta_path, "r", encoding="utf-8") as mf:
                metadata = json.load(mf)
        except Exception:
            pass
            
    # Read match.json if available
    match_path = job_dir / "match.json"
    match_data = {}
    if match_path.exists():
        try:
            with open(match_path, "r", encoding="utf-8") as mf:
                match_data = json.load(mf)
        except Exception:
            pass

    # Find original image
    original_candidates = list(job_dir.glob("original.*"))
    original_filename = original_candidates[0].name if original_candidates else "original.png"
    has_original = len(original_candidates) > 0
    
    cleaned_path = job_dir / "cleaned.png"
    has_cleaned = cleaned_path.exists()
    
    tex_path = job_dir / "generated.tex"
    has_tex = tex_path.exists()
    
    pdf_path = job_dir / "output.pdf"
    has_pdf = pdf_path.exists()
    
    svg_path = job_dir / "output.svg"
    if has_pdf and not svg_path.exists():
        try:
            pdf_to_svg(job_id)
        except Exception:
            pass
            
    has_svg = svg_path.exists()
    
    # Read content previews
    tex_content = ""
    if has_tex:
        try:
            with open(tex_path, "r", encoding="utf-8") as f:
                tex_content = f.read()
        except Exception:
            pass
            
    svg_content = ""
    if has_svg:
        try:
            with open(svg_path, "r", encoding="utf-8") as f:
                svg_content = f.read()
        except Exception:
            pass

    # Derive high-level status: 'done', 'processing', 'needs_manual_review'
    raw_status = metadata.get("status", "processing")
    if raw_status in ["compiled", "done"] or (has_pdf and has_svg):
        status = "done"
    elif raw_status == "needs_manual_review":
        status = "needs_manual_review"
    else:
        status = "processing"

    return {
        "job_id": job_id,
        "status": status,
        "filename": metadata.get("filename", original_filename),
        "matched_template": match_data.get("matched_template", "flowchart"),
        "similarity_score": match_data.get("similarity_score", 1.0),
        "original_url": get_job_file_url(job_id, original_filename) if has_original else None,
        "cleaned_url": get_job_file_url(job_id, "cleaned.png") if has_cleaned else None,
        "tex_url": get_job_file_url(job_id, "generated.tex") if has_tex else None,
        "pdf_url": get_job_file_url(job_id, "output.pdf") if has_pdf else None,
        "svg_url": get_job_file_url(job_id, "output.svg") if has_svg else None,
        "tex_content": tex_content,
        "svg_content": svg_content,
        "error_log": metadata.get("error_log"),
        "metadata": metadata
    }


@router.get("/jobs")
def list_jobs(limit: int = 20):
    """List recent conversion jobs."""
    results = []
    if settings.storage_dir.exists():
        job_dirs = sorted([d for d in settings.storage_dir.iterdir() if d.is_dir() and (d / "metadata.json").exists()],
                          key=lambda p: p.stat().st_mtime, reverse=True)
        for jd in job_dirs[:limit]:
            try:
                results.append(get_job_details(jd.name))
            except Exception:
                pass
    return results
