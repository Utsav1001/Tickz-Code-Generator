import base64
import json
import mimetypes
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse, HTMLResponse
from ..config import settings

router = APIRouter(tags=["debug"])


def encode_image_to_base64(file_path: Path) -> str:
    """Read an image file and encode it as a base64 Data URL."""
    mime_type, _ = mimetypes.guess_type(str(file_path))
    if not mime_type:
        mime_type = "image/png"
        
    with open(file_path, "rb") as f:
        encoded = base64.b64encode(f.read()).decode("utf-8")
        
    return f"data:{mime_type};base64,{encoded}"


@router.get("/jobs/{job_id}/debug")
def get_job_debug_info(job_id: str):
    """
    Retrieve side-by-side debug comparison for original and cleaned images.
    Returns static URLs, full base64 data URIs, and processing metadata.
    """
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists() or not job_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found in storage.")
        
    # Find original image file
    original_candidates = list(job_dir.glob("original.*"))
    if not original_candidates:
        raise HTTPException(status_code=404, detail=f"Original image for job {job_id} not found.")
    original_path = original_candidates[0]
    
    cleaned_path = job_dir / "cleaned.png"
    if not cleaned_path.exists():
        raise HTTPException(status_code=404, detail=f"Cleaned image for job {job_id} not found.")
        
    # Load metadata if exists
    meta_path = job_dir / "metadata.json"
    metadata = {}
    if meta_path.exists():
        try:
            with open(meta_path, "r") as f:
                metadata = json.load(f)
        except Exception:
            pass
            
    # Base64 encodings
    original_b64 = encode_image_to_base64(original_path)
    cleaned_b64 = encode_image_to_base64(cleaned_path)
    
    return {
        "job_id": job_id,
        "original_url": f"/storage/{job_id}/{original_path.name}",
        "cleaned_url": f"/storage/{job_id}/cleaned.png",
        "original_base64": original_b64,
        "cleaned_base64": cleaned_b64,
        "metadata": metadata
    }


@router.get("/jobs/{job_id}/debug/view", response_class=HTMLResponse)
def view_job_debug_html(job_id: str):
    """
    HTML visual viewer for side-by-side comparison of original and cleaned sketch.
    """
    info = get_job_debug_info(job_id)
    
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Sketch2TikZ Debug - Job {job_id}</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #0f172a;
      color: #f8fafc;
      margin: 0;
      padding: 24px;
    }}
    .header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid #334155;
      padding-bottom: 16px;
      margin-bottom: 24px;
    }}
    .title {{ font-size: 20px; font-weight: 700; color: #38bdf8; }}
    .job-id {{ font-family: monospace; font-size: 14px; color: #94a3b8; }}
    .grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 24px;
    }}
    .card {{
      background: #1e293b;
      border-radius: 12px;
      padding: 16px;
      border: 1px solid #334155;
      display: flex;
      flex-direction: column;
    }}
    .card-title {{
      font-weight: 600;
      font-size: 16px;
      margin-bottom: 12px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}
    .tag {{
      font-size: 12px;
      padding: 4px 8px;
      border-radius: 6px;
      background: #334155;
      color: #e2e8f0;
    }}
    .img-wrapper {{
      background: #090d16;
      border-radius: 8px;
      overflow: hidden;
      display: flex;
      align-items: center;
      justify-content: center;
      min-height: 420px;
      border: 1px dashed #475569;
    }}
    img {{
      max-width: 100%;
      max-height: 600px;
      object-fit: contain;
    }}
  </style>
</head>
<body>
  <div class="header">
    <div class="title">Sketch2TikZ Preprocessing & Deruling Inspector</div>
    <div class="job-id">Job ID: {job_id}</div>
  </div>
  <div class="grid">
    <div class="card">
      <div class="card-title">
        <span>Original Photo</span>
        <span class="tag">Raw Input</span>
      </div>
      <div class="img-wrapper">
        <img src="{info['original_base64']}" alt="Original Sketch" />
      </div>
    </div>
    <div class="card">
      <div class="card-title">
        <span>Cleaned Image</span>
        <span class="tag" style="background:#0284c7;color:#fff;">Deskewed + Deruled + CLAHE</span>
      </div>
      <div class="img-wrapper">
        <img src="{info['cleaned_base64']}" alt="Cleaned Sketch" />
      </div>
    </div>
  </div>
</body>
</html>
"""
    return HTMLResponse(content=html)
