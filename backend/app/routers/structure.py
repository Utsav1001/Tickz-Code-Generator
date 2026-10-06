import json
from pathlib import Path
from fastapi import APIRouter, HTTPException
from ..config import settings

router = APIRouter(tags=["structure"])


@router.get("/jobs/{job_id}/structure")
def get_job_structure(job_id: str):
    """
    Retrieve extracted DiagramStructure JSON for a given job.
    """
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists() or not job_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")
        
    structure_path = job_dir / "structure.json"
    if not structure_path.exists():
        raise HTTPException(status_code=404, detail=f"Structure JSON not found for job {job_id}.")
        
    try:
        with open(structure_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read structure JSON: {str(e)}")
