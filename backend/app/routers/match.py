import json
from pathlib import Path
from fastapi import APIRouter, HTTPException
from ..config import settings
from ..services.template_match import match_template

router = APIRouter(tags=["match"])


@router.get("/jobs/{job_id}/match")
def match_job_template(job_id: str):
    """
    Match the extracted diagram structure of a job against OpenTikZ templates
    using vector embeddings and cosine similarity.
    Saves and returns the matched template name and similarity score.
    """
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists() or not job_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")
        
    structure_path = job_dir / "structure.json"
    if not structure_path.exists():
        raise HTTPException(status_code=404, detail=f"Structure JSON not found for job {job_id}. Run upload/extraction first.")
        
    match_path = job_dir / "match.json"
    
    try:
        match_result = match_template(structure_path)
        
        # Save to backend/storage/{job_id}/match.json
        with open(match_path, "w", encoding="utf-8") as f:
            json.dump(match_result, f, indent=2)
            
        return match_result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Template matching failed: {str(e)}")
