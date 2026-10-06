from pathlib import Path
from fastapi import APIRouter, HTTPException
from ..config import settings
from ..services.compile_tex import compile_and_self_correct

router = APIRouter(tags=["compile"])


@router.post("/jobs/{job_id}/compile")
@router.get("/jobs/{job_id}/compile")
def compile_job_tex(job_id: str):
    """
    Trigger compilation of generated.tex into PDF with automated 3-attempt self-correction loop.
    Returns compile status ('compiled' or 'needs_manual_review'), attempts, and output PDF URL or error log.
    """
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists() or not job_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")
        
    try:
        result = compile_and_self_correct(job_id, max_attempts=3)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Compilation pipeline failed: {str(e)}")
