import json
from pathlib import Path
from fastapi import APIRouter, HTTPException
from ..config import settings
from ..services.template_match import match_template
from ..services.job_stages import update_job_stage

router = APIRouter(tags=["match"])


@router.post("/jobs/{job_id}/match")
@router.get("/jobs/{job_id}/match")
def match_job_template(job_id: str):
    """
    Match the extracted diagram structure of a job against OpenTikZ templates
    using vector embeddings and cosine similarity.
    Saves and returns the matched template name and similarity score.
    Tracks live stage: rag_match.
    """
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists() or not job_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")
        
    structure_path = job_dir / "structure.json"
    if not structure_path.exists():
        raise HTTPException(status_code=404, detail=f"Structure JSON not found for job {job_id}. Run upload/extraction first.")
        
    match_path = job_dir / "match.json"
    
    update_job_stage(
        job_id,
        "rag_match",
        "active",
        "Querying pgvector and cosine embeddings against OpenTikZ templates..."
    )
    
    try:
        with open(structure_path, "r", encoding="utf-8") as f:
            struct_data = json.load(f)

        if struct_data.get("diagram_type") == "plot":
            match_result = {
                "matched_template": "pgfplots",
                "similarity_score": 1.0,
                "diagram_type": "plot",
                "reasoning": "Mathematical Cartesian function plot identified."
            }
            with open(match_path, "w", encoding="utf-8") as f:
                json.dump(match_result, f, indent=2)

            update_job_stage(
                job_id,
                "rag_match",
                "completed",
                "Selected 'pgfplots' function-plot engine"
            )
            return match_result

        match_result = match_template(structure_path)
        
        # Save to backend/storage/{job_id}/match.json
        with open(match_path, "w", encoding="utf-8") as f:
            json.dump(match_result, f, indent=2)
            
        tmpl_name = match_result.get("matched_template", match_result.get("template_name", "flowchart"))
        score = match_result.get("similarity_score", match_result.get("score", 1.0))
        score_pct = round(score * 100, 1)
        update_job_stage(
            job_id,
            "rag_match",
            "completed",
            f"Matched '{tmpl_name}' template ({score_pct}% cosine similarity)"
        )
        return match_result
        
    except Exception as e:
        update_job_stage(job_id, "rag_match", "failed", "Template matching failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Template matching failed: {str(e)}")
