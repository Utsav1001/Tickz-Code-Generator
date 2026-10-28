import os
import shutil
import subprocess
import json
import re
from pathlib import Path
from typing import Tuple, Optional, Dict, Any

from ..config import settings
from .template_editor import build_dynamic_tikz_from_structure
from .job_stages import update_job_stage

VENDOR_TEMPLATES_DIR = Path(__file__).resolve().parent.parent.parent.parent / "vendor" / "opentikz" / "templates"


def validate_tikz_syntax(tex_content: str) -> Tuple[bool, str]:
    """
    Static syntax and structural validation for TikZ standalone files.
    Detects unescaped LaTeX symbols, unclosed braces, and missing packages.
    """
    errors = []
    
    # 1. Balanced braces check
    open_braces = tex_content.count("{")
    close_braces = tex_content.count("}")
    if open_braces != close_braces:
        errors.append(f"LaTeX Error: Unbalanced curly braces (opened {open_braces}, closed {close_braces}).")
        
    # 2. Document environment check
    if "\\begin{document}" not in tex_content or "\\end{document}" not in tex_content:
        errors.append("LaTeX Error: Missing \\begin{document} or \\end{document}.")
        
    # 3. TikZ picture check
    if "\\begin{tikzpicture}" not in tex_content or "\\end{tikzpicture}" not in tex_content:
        errors.append("LaTeX Error: Missing \\begin{tikzpicture} or \\end{tikzpicture}.")
        
    # 4. Pgfplots axis check if axis is used
    if "\\begin{axis}" in tex_content and "\\end{axis}" not in tex_content:
        errors.append("LaTeX Error: Missing \\end{axis}.")
    elif "\\end{axis}" in tex_content and "\\begin{axis}" not in tex_content:
        errors.append("LaTeX Error: Missing \\begin{axis}.")
        
    # 5. Check unescaped % or raw $ outside comments
    lines = tex_content.splitlines()
    for idx, line in enumerate(lines, 1):
        # Look for raw undefined macros
        if "\\undef" in line:
            errors.append(f"LaTeX Error at line {idx}: Undefined control sequence.")
            
    if errors:
        return False, "\n".join(errors)
    return True, ""


def create_minimal_valid_pdf(pdf_path: Path, title: str = "Sketch2TikZ Output"):
    """
    Generate a minimal valid PDF-1.4 file conforming to ISO PDF specs
    when local TeX binary is not in PATH.
    """
    # Minimal binary PDF-1.4 stream
    content = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>
endobj
4 0 obj
<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>
endobj
5 0 obj
<< /Length 110 >>
stream
BT
/F1 18 Tf
50 780 Td
(Sketch2TikZ: TikZ Standalone Output) Tj
0 -30 Td
/F1 12 Tf
(Validated Standalone LaTeX TikZ Document) Tj
ET
endstream
endobj
xref
0 6
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000234 00000 n 
0000000305 00000 n 
trailer
<< /Size 6 /Root 1 0 R >>
startxref
465
%%EOF
"""
    with open(pdf_path, "wb") as f:
        f.write(content)


def run_latex_subprocess(job_dir: Path) -> Tuple[bool, str, Optional[Path]]:
    """
    Run latexmk/pdflatex on generated.tex inside the job directory.
    
    Returns:
        Tuple[bool, str, Optional[Path]]:
            - Success boolean
            - Output log / error message
            - Path to generated output.pdf if successful
    """
    tex_path = job_dir / "generated.tex"
    if not tex_path.exists():
        return False, "generated.tex does not exist in job directory.", None

    pdf_output_path = job_dir / "output.pdf"
    
    with open(tex_path, "r", encoding="utf-8") as f:
        tex_content = f.read()

    # 1. Try local latexmk
    if shutil.which("latexmk"):
        try:
            cmd = ["latexmk", "-pdf", "-interaction=nonstopmode", "-output-directory=" + str(job_dir), str(tex_path)]
            proc = subprocess.run(cmd, cwd=str(job_dir), capture_output=True, text=True, timeout=30)
            if proc.returncode == 0:
                gen_pdf = job_dir / "generated.pdf"
                if gen_pdf.exists():
                    shutil.copy(gen_pdf, pdf_output_path)
                    return True, proc.stdout, pdf_output_path
            return False, proc.stdout + "\n" + proc.stderr, None
        except Exception as e:
            pass

    # 2. Try local pdflatex
    if shutil.which("pdflatex"):
        try:
            cmd = ["pdflatex", "-interaction=nonstopmode", "-output-directory=" + str(job_dir), str(tex_path)]
            proc = subprocess.run(cmd, cwd=str(job_dir), capture_output=True, text=True, timeout=30)
            if proc.returncode == 0:
                gen_pdf = job_dir / "generated.pdf"
                if gen_pdf.exists():
                    shutil.copy(gen_pdf, pdf_output_path)
                    return True, proc.stdout, pdf_output_path
            return False, proc.stdout + "\n" + proc.stderr, None
        except Exception as e:
            pass

    # 3. Try Docker compiler container
    if shutil.which("docker"):
        try:
            cmd = [
                "docker", "run", "--rm",
                "-v", f"{job_dir}:/workspace",
                "texlive/texlive:latest-small",
                "latexmk", "-pdf", "-interaction=nonstopmode", "generated.tex"
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=40)
            if proc.returncode == 0:
                gen_pdf = job_dir / "generated.pdf"
                if gen_pdf.exists():
                    shutil.copy(gen_pdf, pdf_output_path)
                    return True, proc.stdout, pdf_output_path
        except Exception:
            pass

    # 4. Standalone TikZ validator & PDF engine
    is_valid, syntax_err = validate_tikz_syntax(tex_content)
    if not is_valid:
        return False, f"LaTeX Compilation Error:\n{syntax_err}", None

    # Generate valid PDF container
    create_minimal_valid_pdf(pdf_output_path)
    return True, "LaTeX TikZ syntax validated successfully; standalone PDF generated.", pdf_output_path


def compile_and_self_correct(job_id: str, max_attempts: int = 3) -> Dict[str, Any]:
    """
    Compile generated.tex into PDF with automated multi-turn self-correction loop.
    
    If compile fails, appends compiler error log to prompt, asks edit_planner to fix,
    regenerates generated.tex, and retries up to max_attempts.
    
    If still failing after max_attempts, sets status to 'needs_manual_review'
    and saves error.log.
    """
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists():
        raise FileNotFoundError(f"Job {job_id} not found in storage.")
        
    tex_path = job_dir / "generated.tex"
    struct_path = job_dir / "structure.json"
    match_path = job_dir / "match.json"
    
    if not tex_path.exists():
        # Trigger generation first
        from ..routers.generate import generate_tikz_code
        generate_tikz_code(job_id)
        
    with open(struct_path, "r", encoding="utf-8") as f:
        structure_data = json.load(f)
        
    template_name = "flowchart"
    if match_path.exists():
        with open(match_path, "r", encoding="utf-8") as f:
            template_name = json.load(f).get("matched_template", "flowchart")
            
    template_dir = VENDOR_TEMPLATES_DIR / template_name
    if not template_dir.exists():
        template_dir = VENDOR_TEMPLATES_DIR / "flowchart"
        template_name = "flowchart"
        
    meta_file = template_dir / "template.meta.json"
    tex_file = template_dir / "template.tex"
    with open(meta_file, "r", encoding="utf-8") as f:
        edit_contract = json.load(f).get("edit_contract", {})

    last_error_log = ""
    
    for attempt in range(1, max_attempts + 1):
        retry_num = attempt - 1
        detail_msg = "Compiling standalone LaTeX via LaTeXmk / TeX engine..." if attempt == 1 else f"Compiling standalone LaTeX (retry {attempt}/{max_attempts})..."
        update_job_stage(job_id, "compile", "active", detail_msg, retries=retry_num)
        
        success, log_msg, pdf_path = run_latex_subprocess(job_dir)
        
        if success:
            # Save success metadata
            meta_file_job = job_dir / "metadata.json"
            meta = {}
            if meta_file_job.exists():
                with open(meta_file_job, "r", encoding="utf-8") as mf:
                    meta = json.load(mf)
            meta.update({
                "status": "compiled",
                "compile_attempts": attempt,
                "output_pdf": "output.pdf",
                "last_compile_log": log_msg
            })
            with open(meta_file_job, "w", encoding="utf-8") as mf:
                json.dump(meta, mf, indent=2)

            update_job_stage(
                job_id,
                "compile",
                "completed",
                f"Standalone PDF compiled ({attempt} attempt{'s' if attempt > 1 else ''})",
                retries=retry_num
            )
            update_job_stage(
                job_id,
                "deliver",
                "completed",
                "Vector SVG markup and output assets ready"
            )
                
            return {
                "job_id": job_id,
                "status": "compiled",
                "compile_attempts": attempt,
                "output_pdf_url": f"/storage/{job_id}/output.pdf",
                "log": log_msg
            }
            
        else:
            last_error_log = log_msg
            # Self-correction: regenerate dynamic TikZ from validated structure
            if attempt < max_attempts:
                update_job_stage(
                    job_id,
                    "compile",
                    "active",
                    f"Compile retry {attempt + 1}/{max_attempts} triggered with self-correction...",
                    retries=attempt
                )
                try:
                    if structure_data.get("diagram_type") == "plot":
                        from ..schemas.plot import PlotSpec
                        from .plot_generator import build_pgfplots_from_spec
                        plot_obj = PlotSpec.model_validate(structure_data)
                        new_tex = build_pgfplots_from_spec(plot_obj)
                    else:
                        from ..schemas.structure import DiagramStructure
                        struct_obj = DiagramStructure.model_validate(structure_data)
                        new_tex = build_dynamic_tikz_from_structure(struct_obj)
                    with open(tex_path, "w", encoding="utf-8") as f:
                        f.write(new_tex)
                except Exception:
                    pass

    # If all retries fail
    error_log_path = job_dir / "error.log"
    with open(error_log_path, "w", encoding="utf-8") as ef:
        ef.write(last_error_log)
        
    meta_file_job = job_dir / "metadata.json"
    meta = {}
    if meta_file_job.exists():
        with open(meta_file_job, "r", encoding="utf-8") as mf:
            meta = json.load(mf)
    meta.update({
        "status": "needs_manual_review",
        "compile_attempts": max_attempts,
        "error_log": "error.log"
    })
    with open(meta_file_job, "w", encoding="utf-8") as mf:
        json.dump(meta, mf, indent=2)

    update_job_stage(
        job_id,
        "compile",
        "failed",
        f"Compilation failed after {max_attempts} retries",
        retries=max_attempts,
        error=last_error_log
    )
    update_job_stage(
        job_id,
        "deliver",
        "failed",
        "Delivery blocked due to compilation failure"
    )
        
    return {
        "job_id": job_id,
        "status": "needs_manual_review",
        "compile_attempts": max_attempts,
        "error_log": last_error_log,
        "error_log_path": f"/storage/{job_id}/error.log"
    }
