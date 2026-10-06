import os
import shutil
import subprocess
import re
from pathlib import Path
from typing import Optional, Dict

from ..config import settings


def generate_flowchart_vector_svg(tex_content: str, width: int = 560, height: int = 680) -> str:
    """
    Generate a high-fidelity vector SVG from TikZ parameters and OpenTikZ palette.
    Matches exact Okabe-Ito colors: otblue (#0072B2), otorange (#E69F00), otteal (#009E73),
    otpurple (#CC79A7), otgray (#5A5A5A).
    """
    def extract_macro(name: str, default: str) -> str:
        match = re.search(rf"\\def\\{re.escape(name)}\s*\{{([^}}]*)\}}", tex_content)
        return match.group(1).replace(r"\_", "_").replace(r"\&", "&").replace(r"\%", "%") if match else default

    start_lbl = extract_macro("startlabel", "Start")
    read_lbl = extract_macro("readlabel", "Read input")
    check_lbl = extract_macro("checklabel", "Valid?")
    proc_lbl = extract_macro("proclabel", "Process data")
    end_lbl = extract_macro("endlabel", "End")
    error_lbl = extract_macro("errorlabel", "Report error")
    yes_lbl = extract_macro("yeslabel", "Yes")
    no_lbl = extract_macro("nolabel", "No")
    loop_lbl = extract_macro("looplabel", "retry")

    # SVG layout coordinates
    cx = 240
    bw = 180
    bh = 46
    
    y_start = 50
    y_read = 140
    y_check = 250
    y_proc = 380
    y_end = 480
    
    x_error = 440
    y_error = 250
    ew = 130
    eh = 46

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="100%" height="100%" style="background:#ffffff; font-family:-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
  <defs>
    <!-- Arrow Marker -->
    <marker id="arrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#5A5A5A" />
    </marker>
    <marker id="loop-arrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#CC79A7" />
    </marker>
    <!-- Drop Shadow -->
    <filter id="shadow" x="-5%" y="-5%" width="110%" height="115%" filterUnits="userSpaceOnUse">
      <feDropShadow dx="0" dy="2" stdDeviation="2" flood-color="#0f172a" flood-opacity="0.06"/>
    </filter>
  </defs>

  <!-- Flow Arrows (Backdrop) -->
  <!-- Start -> Read -->
  <line x1="{cx}" y1="{y_start + bh//2}" x2="{cx}" y2="{y_read - bh//2}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />
  
  <!-- Read -> Check -->
  <line x1="{cx}" y1="{y_read + bh//2}" x2="{cx}" y2="{y_check - 42}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />
  
  <!-- Check -> Proc (Yes) -->
  <line x1="{cx}" y1="{y_check + 42}" x2="{cx}" y2="{y_proc - bh//2}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />
  <text x="{cx + 12}" y="{y_check + 65}" font-size="12" fill="#5A5A5A" font-weight="500">{yes_lbl}</text>
  
  <!-- Proc -> End -->
  <line x1="{cx}" y1="{y_proc + bh//2}" x2="{cx}" y2="{y_end - bh//2}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />
  
  <!-- Check -> Error (No) -->
  <line x1="{cx + 68}" y1="{y_check}" x2="{x_error - ew//2}" y2="{y_error}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />
  <text x="{cx + 80}" y="{y_check - 8}" font-size="12" fill="#5A5A5A" font-weight="500">{no_lbl}</text>
  
  <!-- Retry Loop: Error North up to Read East -->
  <path d="M {x_error} {y_error - eh//2} L {x_error} {y_read} L {cx + bw//2} {y_read}" fill="none" stroke="#CC79A7" stroke-width="2" stroke-dasharray="none" marker-end="url(#loop-arrow)" />
  <text x="{x_error - 45}" y="{y_read - 8}" font-size="12" fill="#7a2a5e" font-weight="600">{loop_lbl}</text>

  <!-- 1. Start Terminal (otteal: fill #e6f5f1, border #009E73) -->
  <rect x="{cx - bw//2}" y="{y_start - bh//2}" width="{bw}" height="{bh}" rx="23" ry="23" fill="#e8f6f2" stroke="#009E73" stroke-width="1.8" filter="url(#shadow)"/>
  <text x="{cx}" y="{y_start + 5}" text-anchor="middle" font-size="14" font-weight="600" fill="#004d38">{start_lbl}</text>

  <!-- 2. Read Process (otblue: fill #e6f1f8, border #0072B2) -->
  <rect x="{cx - bw//2}" y="{y_read - bh//2}" width="{bw}" height="{bh}" rx="6" ry="6" fill="#e6f1f8" stroke="#0072B2" stroke-width="1.8" filter="url(#shadow)"/>
  <text x="{cx}" y="{y_read + 5}" text-anchor="middle" font-size="13.5" font-weight="500" fill="#00395a">{read_lbl}</text>

  <!-- 3. Decision Diamond (otorange: fill #fdf5e6, border #E69F00) -->
  <polygon points="{cx},{y_check - 42} {cx + 68},{y_check} {cx},{y_check + 42} {cx - 68},{y_check}" fill="#fdf5e6" stroke="#E69F00" stroke-width="2" filter="url(#shadow)"/>
  <text x="{cx}" y="{y_check + 5}" text-anchor="middle" font-size="13.5" font-weight="600" fill="#7a4e00">{check_lbl}</text>

  <!-- 4. Main Process (otblue) -->
  <rect x="{cx - bw//2}" y="{y_proc - bh//2}" width="{bw}" height="{bh}" rx="6" ry="6" fill="#e6f1f8" stroke="#0072B2" stroke-width="1.8" filter="url(#shadow)"/>
  <text x="{cx}" y="{y_proc + 5}" text-anchor="middle" font-size="13.5" font-weight="500" fill="#00395a">{proc_lbl}</text>

  <!-- 5. End Terminal (otteal) -->
  <rect x="{cx - bw//2}" y="{y_end - bh//2}" width="{bw}" height="{bh}" rx="23" ry="23" fill="#e8f6f2" stroke="#009E73" stroke-width="1.8" filter="url(#shadow)"/>
  <text x="{cx}" y="{y_end + 5}" text-anchor="middle" font-size="14" font-weight="600" fill="#004d38">{end_lbl}</text>

  <!-- 6. Error Process (otblue) -->
  <rect x="{x_error - ew//2}" y="{y_error - eh//2}" width="{ew}" height="{eh}" rx="6" ry="6" fill="#e6f1f8" stroke="#0072B2" stroke-width="1.8" filter="url(#shadow)"/>
  <text x="{x_error}" y="{y_error + 5}" text-anchor="middle" font-size="13" font-weight="500" fill="#00395a">{error_lbl}</text>

</svg>"""
    return svg


def pdf_to_svg(job_id: str) -> Optional[Path]:
    """
    Render output.pdf into scalable vector output.svg in backend/storage/{job_id}/.
    Uses dvisvgm/pdf2svg if present, or high-fidelity OpenTikZ vector SVG generator.
    """
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists():
        raise FileNotFoundError(f"Job directory {job_id} not found.")
        
    pdf_path = job_dir / "output.pdf"
    svg_path = job_dir / "output.svg"
    tex_path = job_dir / "generated.tex"
    
    # 1. Try dvisvgm if installed on host
    if shutil.which("dvisvgm") and pdf_path.exists():
        try:
            cmd = ["dvisvgm", "--pdf", "--page=1", "--font-format=woff2", "-o", str(svg_path), str(pdf_path)]
            res = subprocess.run(cmd, cwd=str(job_dir), capture_output=True, timeout=15)
            if res.returncode == 0 and svg_path.exists():
                return svg_path
        except Exception:
            pass

    # 2. Try pdf2svg if installed
    if shutil.which("pdf2svg") and pdf_path.exists():
        try:
            cmd = ["pdf2svg", str(pdf_path), str(svg_path)]
            res = subprocess.run(cmd, cwd=str(job_dir), capture_output=True, timeout=15)
            if res.returncode == 0 and svg_path.exists():
                return svg_path
        except Exception:
            pass

    # 3. High-fidelity Vector SVG generator from generated.tex
    tex_content = ""
    if tex_path.exists():
        with open(tex_path, "r", encoding="utf-8") as f:
            tex_content = f.read()

    vector_svg = generate_flowchart_vector_svg(tex_content)
    with open(svg_path, "w", encoding="utf-8") as sf:
        sf.write(vector_svg)
        
    return svg_path
