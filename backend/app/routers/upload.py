import os
import uuid
import json
import cv2
import shutil
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Query, HTTPException
from ..config import settings
from ..processing.preprocess import clean_image
from ..services.vlm_extract import extract_structure
from ..services.storage_client import save_job_file

router = APIRouter(tags=["upload"])


@router.post("/upload")
async def upload_sketch(
    file: UploadFile = File(...),
    deruling: bool = Query(True, description="Enable notebook line removal"),
    enable_deruling: bool = Query(None, description="Alias for deruling flag"),
    extract: bool = Query(True, description="Run VLM structure extraction after preprocessing")
):
    """
    Upload a photo of a hand-drawn sketch, run preprocessing & deruling,
    run VLM structure extraction, and store results in backend/storage/{job_id}/.
    """
    use_deruling = enable_deruling if enable_deruling is not None else deruling
    
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided or missing filename.")
        
    job_id = str(uuid.uuid4())
    job_dir = settings.storage_dir / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    
    # Extract file extension
    ext = Path(file.filename).suffix.lower()
    if not ext or ext not in [".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"]:
        ext = ".png"
        
    original_path = job_dir / f"original{ext}"
    cleaned_path = job_dir / "cleaned.png"
    structure_path = job_dir / "structure.json"
    
    # 1. Save uploaded file
    try:
        contents = await file.read()
        with open(original_path, "wb") as f:
            f.write(contents)
        # Sync to Supabase Storage if configured
        save_job_file(job_id, f"original{ext}", contents, content_type=file.content_type or "image/png")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save uploaded file: {str(e)}")
        
    # 2. Preprocess image
    try:
        cleaned_img = clean_image(original_path, enable_deruling=use_deruling)
        is_success, buffer = cv2.imencode(".png", cleaned_img)
        if not is_success:
            raise ValueError("Failed to encode cleaned image as PNG.")
        cleaned_bytes = buffer.tobytes()
        with open(cleaned_path, "wb") as f:
            f.write(cleaned_bytes)
        # Sync cleaned image to Supabase Storage
        save_job_file(job_id, "cleaned.png", cleaned_bytes, content_type="image/png")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Image preprocessing failed: {str(e)}")

    # 3. Structure extraction via VLM
    structure_data = None
    extraction_retries = 0
    extraction_error = None
    
    if extract:
        try:
            diagram_struct, extraction_retries, note = extract_structure(cleaned_path)
            structure_data = diagram_struct.model_dump()
            with open(structure_path, "w", encoding="utf-8") as f:
                json.dump(structure_data, f, indent=2)
            if note:
                extraction_error = note
        except Exception as e:
            extraction_error = str(e)
            
    # 4. Save job metadata
    meta = {
        "job_id": job_id,
        "filename": file.filename,
        "original_file": f"original{ext}",
        "cleaned_file": "cleaned.png",
        "deruling_enabled": use_deruling,
        "cleaned_shape": list(cleaned_img.shape),
        "structure_extracted": structure_data is not None,
        "vlm_retries": extraction_retries,
        "vlm_error": extraction_error
    }
    with open(job_dir / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
        
    return {
        "job_id": job_id,
        "status": "processed",
        "filename": file.filename,
        "deruling": use_deruling,
        "structure_extracted": structure_data is not None,
        "structure": structure_data,
        "vlm_retries": extraction_retries,
        "vlm_error": extraction_error,
        "debug_url": f"/jobs/{job_id}/debug",
        "structure_url": f"/jobs/{job_id}/structure" if structure_data else None
    }
