import json
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from ..config import settings
from ..services.render_svg import pdf_to_svg, svg_to_png
from ..services.storage_client import get_job_file_url
from ..services.job_stages import resolve_job_stages

router = APIRouter(tags=["jobs"])


@router.get("/jobs/{job_id}")
def get_job_details(job_id: str):
    """
    Retrieve full job status and static resource URLs (original, cleaned, generated.tex, output.pdf, output.svg, output.png).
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
    
    edited_tex_path = job_dir / "edited.tex"
    has_edited = edited_tex_path.exists()
    
    generated_tex_path = job_dir / "generated.tex"
    has_generated = generated_tex_path.exists()

    tex_path = edited_tex_path if has_edited else generated_tex_path
    has_tex = has_edited or has_generated
    
    pdf_path = job_dir / "output.pdf"
    has_pdf = pdf_path.exists()
    
    svg_path = job_dir / "output.svg"
    if has_pdf and not svg_path.exists():
        try:
            pdf_to_svg(job_id)
        except Exception:
            pass
            
    has_svg = svg_path.exists()

    png_path = job_dir / "output.png"
    if not png_path.exists() and has_svg:
        try:
            svg_to_png(job_id)
        except Exception:
            pass
    has_png = png_path.exists()
    
    # Read content previews
    tex_content = ""
    if has_tex:
        try:
            with open(tex_path, "r", encoding="utf-8") as f:
                tex_content = f.read()
        except Exception:
            pass

    original_tex = ""
    if has_generated:
        try:
            with open(generated_tex_path, "r", encoding="utf-8") as f:
                original_tex = f.read()
        except Exception:
            pass
            
    svg_content = ""
    if has_svg:
        try:
            with open(svg_path, "r", encoding="utf-8") as f:
                svg_content = f.read()
        except Exception:
            pass

    # Derive high-level status: 'done', 'processing', 'needs_manual_review', 'failed'
    raw_status = metadata.get("status", "processing")
    if raw_status in ["compiled", "done"] or (has_pdf and has_svg):
        status = "done"
    elif raw_status == "needs_manual_review":
        status = "needs_manual_review"
    elif raw_status == "failed" or metadata.get("stages", {}).get("vlm_extract", {}).get("status") == "failed":
        status = "failed"
    else:
        status = "processing"

    # Resolve granular per-stage tracking
    stages = resolve_job_stages(job_id, metadata, job_dir)

    # Read structure.json if available
    structure_data = None
    struct_file = job_dir / "structure.json"
    if struct_file.exists():
        try:
            with open(struct_file, "r", encoding="utf-8") as sf:
                structure_data = json.load(sf)
        except Exception:
            pass

    diagram_type = metadata.get("diagram_type") or (structure_data.get("diagram_type") if structure_data else "flowchart")

    return {
        "job_id": job_id,
        "status": status,
        "current_stage": metadata.get("current_stage"),
        "stages": stages,
        "diagram_type": diagram_type,
        "filename": metadata.get("filename", original_filename),
        "matched_template": match_data.get("matched_template", "pgfplots" if diagram_type == "plot" else "flowchart"),
        "similarity_score": match_data.get("similarity_score", 1.0),
        "original_url": get_job_file_url(job_id, original_filename) if has_original else None,
        "cleaned_url": get_job_file_url(job_id, "cleaned.png") if has_cleaned else None,
        "tex_url": get_job_file_url(job_id, "edited.tex" if has_edited else "generated.tex") if has_tex else None,
        "pdf_url": get_job_file_url(job_id, "output.pdf") if has_pdf else None,
        "svg_url": get_job_file_url(job_id, "output.svg") if has_svg else None,
        "png_url": get_job_file_url(job_id, "output.png") if has_png else None,
        "tex_content": tex_content,
        "original_tex": original_tex or tex_content,
        "is_edited": has_edited,
        "svg_content": svg_content,
        "plot_spec": structure_data if diagram_type == "plot" else metadata.get("plot_spec"),
        "structure": structure_data if diagram_type != "plot" else metadata.get("structure"),
        "error_log": metadata.get("error_log"),
        "metadata": metadata
    }


@router.get("/jobs/{job_id}/download/{file_type}")
def download_job_file(job_id: str, file_type: str):
    """
    Direct file download endpoint returning proper Content-Disposition: attachment header.
    file_type can be: 'svg', 'png', 'tex', 'pdf', 'cleaned', 'original'
    """
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists() or not job_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")

    file_type = file_type.lower().strip(".")
    target_path = None
    media_type = "application/octet-stream"
    download_filename = f"{job_id}.{file_type}"

    if file_type == "tex":
        target_path = job_dir / "edited.tex" if (job_dir / "edited.tex").exists() else (job_dir / "generated.tex")
        media_type = "text/plain; charset=utf-8"
        download_filename = f"diagram_{job_id[:8]}.tex"
    elif file_type == "pdf":
        target_path = job_dir / "output.pdf"
        media_type = "application/pdf"
        download_filename = f"diagram_{job_id[:8]}.pdf"
    elif file_type == "svg":
        target_path = job_dir / "output.svg"
        if not target_path.exists():
            try:
                pdf_to_svg(job_id)
            except Exception:
                pass
        media_type = "image/svg+xml"
        download_filename = f"diagram_{job_id[:8]}.svg"
    elif file_type == "png":
        target_path = job_dir / "output.png"
        if not target_path.exists():
            try:
                svg_to_png(job_id)
            except Exception:
                pass
        media_type = "image/png"
        download_filename = f"diagram_{job_id[:8]}.png"
    elif file_type in ["cleaned", "clean"]:
        target_path = job_dir / "cleaned.png"
        media_type = "image/png"
        download_filename = f"sketch_cleaned_{job_id[:8]}.png"
    elif file_type in ["original", "raw"]:
        candidates = list(job_dir.glob("original.*"))
        if candidates:
            target_path = candidates[0]
            ext = target_path.suffix.lstrip(".") or "png"
            media_type = f"image/{ext}"
            download_filename = f"sketch_original_{job_id[:8]}.{ext}"
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {file_type}")

    if not target_path or not target_path.exists():
        raise HTTPException(status_code=404, detail=f"File {file_type} not found for job {job_id}")

    return FileResponse(
        path=str(target_path),
        media_type=media_type,
        filename=download_filename,
        content_disposition_type="attachment"
    )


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
