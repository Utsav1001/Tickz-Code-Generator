import os
import uuid
import json
import cv2
import shutil
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Query, HTTPException
from ..config import settings
from ..processing.preprocess import clean_image, prepare_vlm_image
from ..services.vlm_extract import extract_structure
from ..services.storage_client import save_job_file
from ..services.job_stages import create_initial_stages, update_job_stage

router = APIRouter(tags=["upload"])


@router.post("/upload")
async def upload_sketch(
    file: UploadFile = File(...),
    deruling: bool = Query(True, description="Enable notebook line removal"),
    enable_deruling: bool = Query(None, description="Alias for deruling flag"),
    deruling_mode: str = Query("auto", description="Ruling removal mode: auto, on, or off"),
    extract: bool = Query(True, description="Run VLM structure extraction after preprocessing"),
    job_id: Optional[str] = Query(None, description="Optional client-assigned job ID for tracking")
):
    """
    Upload a photo of a hand-drawn sketch, run preprocessing & deruling,
    run VLM structure extraction, and store results in backend/storage/{job_id}/.
    Tracks live stages: upload -> preprocess -> vlm_extract.
    """
    use_deruling = enable_deruling if enable_deruling is not None else deruling
    
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided or missing filename.")
        
    job_id = job_id or str(uuid.uuid4())
    job_dir = settings.storage_dir / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # Initialize granular stage tracking
    stages = create_initial_stages()
    stages["upload"]["status"] = "active"
    stages["upload"]["detail"] = "Receiving and persisting uploaded sketch..."
    update_job_stage(job_id, "upload", "active", stages["upload"]["detail"])
    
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
        stages["upload"]["status"] = "completed"
        stages["upload"]["detail"] = f"Raw sketch photo persisted ({len(contents) // 1024} KB)"
        update_job_stage(job_id, "upload", "completed", stages["upload"]["detail"])
    except Exception as e:
        stages["upload"]["status"] = "failed"
        stages["upload"]["error"] = str(e)
        update_job_stage(job_id, "upload", "failed", "Failed to save file", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to save uploaded file: {str(e)}")
        
    # 2. Preprocess image
    stages["preprocess"]["status"] = "active"
    stages["preprocess"]["detail"] = "Running OpenCV deskewing and line removal..."
    update_job_stage(job_id, "preprocess", "active", stages["preprocess"]["detail"])
    try:
        normalized_mode = deruling_mode.lower() if deruling_mode else "auto"
        if normalized_mode not in ("auto", "on", "off"):
            normalized_mode = "auto"
        if not use_deruling:
            normalized_mode = "off"

        cleaned_img = clean_image(original_path, enable_deruling=use_deruling, deruling_mode=normalized_mode)
        is_success, buffer = cv2.imencode(".png", cleaned_img)
        if not is_success:
            raise ValueError("Failed to encode cleaned image as PNG.")
        cleaned_bytes = buffer.tobytes()
        with open(cleaned_path, "wb") as f:
            f.write(cleaned_bytes)
        # Sync cleaned image to Supabase Storage
        save_job_file(job_id, "cleaned.png", cleaned_bytes, content_type="image/png")

        vlm_input_path = cleaned_path.parent / "vlm_input.png"
        vlm_img = prepare_vlm_image(original_path)
        ok_vlm, vlm_buf = cv2.imencode(".png", vlm_img)
        if ok_vlm:
            with open(vlm_input_path, "wb") as f:
                f.write(vlm_buf.tobytes())
        else:
            vlm_input_path = cleaned_path

        stages["preprocess"]["status"] = "completed"
        stages["preprocess"]["detail"] = f"OpenCV deruling ({normalized_mode}) applied ({cleaned_img.shape[1]}x{cleaned_img.shape[0]}px)"
        update_job_stage(job_id, "preprocess", "completed", stages["preprocess"]["detail"])
    except Exception as e:
        stages["preprocess"]["status"] = "failed"
        stages["preprocess"]["error"] = str(e)
        update_job_stage(job_id, "preprocess", "failed", "Preprocessing failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Image preprocessing failed: {str(e)}")

    # 3. Structure extraction via VLM
    structure_data = None
    extraction_retries = 0
    extraction_error = None
    
    if extract:
        stages["vlm_extract"]["status"] = "active"
        stages["vlm_extract"]["detail"] = "Extracting diagram graph via Groq Qwen 3.8-27b VLM..."
        update_job_stage(job_id, "vlm_extract", "active", stages["vlm_extract"]["detail"])
        try:
            diagram_struct, extraction_retries, note = extract_structure(
                vlm_input_path,
                original_filename=file.filename,
                contour_image_path=cleaned_path,
            )
            structure_data = diagram_struct.model_dump()
            with open(structure_path, "w", encoding="utf-8") as f:
                json.dump(structure_data, f, indent=2)
            if note:
                extraction_error = note
            stages["vlm_extract"]["status"] = "completed"
            stages["vlm_extract"]["retries"] = extraction_retries
            dtype = structure_data.get("diagram_type", "flowchart")
            if dtype == "plot":
                curves_cnt = len(structure_data.get("curves", []))
                stages["vlm_extract"]["detail"] = f"Function plot extracted ({curves_cnt} curve{'s' if curves_cnt != 1 else ''})"
            else:
                stages["vlm_extract"]["detail"] = f"Topological graph extracted ({len(structure_data.get('nodes', []))} nodes, {len(structure_data.get('edges', []))} edges)"
            update_job_stage(job_id, "vlm_extract", "completed", stages["vlm_extract"]["detail"], retries=extraction_retries)
        except Exception as e:
            extraction_error = str(e)
            stages["vlm_extract"]["status"] = "failed"
            stages["vlm_extract"]["error"] = extraction_error
            update_job_stage(job_id, "vlm_extract", "failed", "VLM graph extraction failed", error=extraction_error)
            
    # 4. Save job metadata
    diagram_type = structure_data.get("diagram_type", "flowchart") if structure_data else "flowchart"
    meta = {
        "job_id": job_id,
        "filename": file.filename,
        "original_file": f"original{ext}",
        "cleaned_file": "cleaned.png",
        "deruling_enabled": use_deruling,
        "cleaned_shape": list(cleaned_img.shape),
        "diagram_type": diagram_type,
        "structure_extracted": structure_data is not None,
        "vlm_retries": extraction_retries,
        "vlm_error": extraction_error,
        "stages": stages,
        "status": "processing" if structure_data is not None else "failed"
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
        "stages": stages,
        "debug_url": f"/jobs/{job_id}/debug",
        "structure_url": f"/jobs/{job_id}/structure" if structure_data else None
    }
