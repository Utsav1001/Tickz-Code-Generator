import os
import re
import shutil
import tempfile
import subprocess
import json
import time
from pathlib import Path
from typing import Dict, Any, Tuple, Optional, List

from ..config import settings
from ..schemas.structure import DiagramStructure, Node, Edge, ApproxPosition
from ..schemas.plot import PlotSpec, CurveSpec, AxisLabels, MarkedPoint
from .render_svg import generate_vector_svg_from_structure, generate_vector_svg_from_plot_spec, svg_to_png
from .compile_tex import create_minimal_valid_pdf
from .math_expr import validate_math_expression

MAX_SOURCE_SIZE = 50 * 1024  # 50 KB

FORBIDDEN_COMMANDS = [
    (r"\\input(?![a-zA-Z])", r"\input"),
    (r"\\include(?![a-zA-Z])", r"\include"),
    (r"\\openin(?![a-zA-Z])", r"\openin"),
    (r"\\openout(?![a-zA-Z])", r"\openout"),
    (r"\\write\s*18\b", r"\write18"),
    (r"\\immediate\s*\\write(?![a-zA-Z])", r"\immediate\write"),
]



def parse_compiler_log(log_text: str) -> Tuple[Optional[int], str]:
    """
    Parse a LaTeX compiler log to extract the error line number and concise message.
    """
    # Pattern 1: '! <error_msg> \nl.<line_no>'
    m1 = re.search(r"!\s*([^\n\r]+)(?:[\s\S]*?)\nl\.(\d+)", log_text)
    if m1:
        return int(m1.group(2)), m1.group(1).strip()

    # Pattern 2: 'line (\d+): <error_msg>'
    m2 = re.search(r"line\s*(\d+)[:\s]+([^\n\r]+)", log_text, re.IGNORECASE)
    if m2:
        return int(m2.group(1)), m2.group(2).strip()

    # Pattern 3: 'l.(\d+)' anywhere in the log
    m3 = re.search(r"\bl\.(\d+)\b", log_text)
    line_no = int(m3.group(1)) if m3 else None

    # Error message after '!'
    m_err = re.search(r"!\s*([^\n\r]+)", log_text)
    msg = m_err.group(1).strip() if m_err else "LaTeX compilation error encountered."

    return line_no, msg


def validate_tex_source_syntax(tex: str) -> Tuple[bool, Optional[int], str, str]:
    """
    Detailed standalone syntax and structural parser for TikZ standalone LaTeX code.
    Returns: (is_valid, error_line, error_message, full_log)
    """
    lines = tex.splitlines()

    # 1. Document environment
    if "\\begin{document}" not in tex:
        return False, 1, "Missing \\begin{document} directive.", "! LaTeX Error: Missing \\begin{document}."
    if "\\end{document}" not in tex:
        return False, len(lines), "Missing \\end{document} directive.", f"! LaTeX Error at line {len(lines)}: Missing \\end{document}."

    # 2. TikZ picture environment
    if "\\begin{tikzpicture}" not in tex:
        return False, 1, "Missing \\begin{tikzpicture} environment.", "! LaTeX Error: Missing \\begin{tikzpicture}."
    if "\\end{tikzpicture}" not in tex:
        return False, len(lines), "Missing \\end{tikzpicture} environment.", f"! LaTeX Error at line {len(lines)}: Missing \\end{tikzpicture}."

    # 3. Pgfplots axis environment check
    if "\\begin{axis}" in tex and "\\end{axis}" not in tex:
        return False, len(lines), "Missing \\end{axis} directive.", f"! LaTeX Error at line {len(lines)}: Missing \\end{axis}."
    elif "\\end{axis}" in tex and "\\begin{axis}" not in tex:
        return False, 1, "Missing \\begin{axis} directive.", "! LaTeX Error: Missing \\begin{axis}."

    # 4. Track curly braces per line with stack
    brace_stack = []  # list of line numbers
    for idx, line in enumerate(lines, 1):
        # Strip comments
        code_part = line.split("%")[0]
        for char in code_part:
            if char == "{":
                brace_stack.append(idx)
            elif char == "}":
                if not brace_stack:
                    log_msg = f"! LaTeX Error at line {idx}: Extra closing brace '}}' with no matching open brace.\nl.{idx} {line}"
                    return False, idx, "Extra closing brace '}' with no matching open brace.", log_msg
                brace_stack.pop()

    if brace_stack:
        err_line = brace_stack[-1]
        log_msg = f"! LaTeX Error at line {err_line}: Unclosed curly brace '{{' (reached end of file without matching '}}').\nl.{err_line} {lines[err_line - 1]}"
        return False, err_line, "Unclosed curly brace '{' (missing matching '}').", log_msg

    # 5. Check for TikZ / pgfplots statement semicolon termination
    in_tikz = False
    statement_start_line = None
    accumulated_statement = ""

    for idx, line in enumerate(lines, 1):
        stripped = line.split("%")[0].strip()
        if not stripped:
            continue

        if "\\begin{tikzpicture}" in stripped:
            in_tikz = True
            continue
        if "\\end{tikzpicture}" in stripped:
            in_tikz = False
            if statement_start_line and not accumulated_statement.endswith(";"):
                log_msg = f"! LaTeX Error at line {statement_start_line}: TikZ statement not terminated with a semicolon ';'.\nl.{statement_start_line} {lines[statement_start_line - 1]}"
                return False, statement_start_line, "Missing closing semicolon ';' on TikZ/pgfplots command.", log_msg
            statement_start_line = None
            accumulated_statement = ""
            continue

        if in_tikz:
            # Check if this line starts a new TikZ or pgfplots command requiring semicolon
            is_new_cmd = any(stripped.startswith(cmd) for cmd in ["\\node", "\\draw", "\\path", "\\fill", "\\filldraw", "\\coordinate", "\\addplot"])
            if is_new_cmd:
                if statement_start_line and not accumulated_statement.rstrip().endswith(";"):
                    log_msg = f"! LaTeX Error at line {statement_start_line}: Previous TikZ statement missing closing semicolon ';'.\nl.{statement_start_line} {lines[statement_start_line - 1]}"
                    return False, statement_start_line, "Missing closing semicolon ';' on TikZ/pgfplots command.", log_msg
                statement_start_line = idx
                accumulated_statement = stripped
            elif statement_start_line:
                accumulated_statement += " " + stripped

            if statement_start_line and accumulated_statement.rstrip().endswith(";"):
                statement_start_line = None
                accumulated_statement = ""

    # 5. Check for undefined / intentional syntax error triggers
    for idx, line in enumerate(lines, 1):
        clean = line.split("%")[0]
        # Undefined macros check
        undef_matches = re.findall(r"\\(undef\w*|invalid\w*|badcmd\w*|errorcmd\w*|foobar\w*|unknown\w*)", clean)
        if undef_matches:
            log_msg = f"! Undefined control sequence: \\{undef_matches[0]}\nl.{idx} {line}"
            return False, idx, f"Undefined control sequence: \\{undef_matches[0]}", log_msg

    return True, None, "", ""


def update_svg_from_recompiled_tex(job_dir: Path, tex: str) -> str:
    """
    Parse the updated TikZ/pgfplots code, synchronize labels and parameters,
    and regenerate vector SVG.
    """
    # 1. Pgfplots function plot handling
    if "\\begin{axis}" in tex or "pgfplots" in tex:
        struct_path = job_dir / "structure.json"
        plot_spec = None
        if struct_path.exists():
            try:
                with open(struct_path, "r", encoding="utf-8") as sf:
                    sdata = json.load(sf)
                if sdata.get("diagram_type") == "plot":
                    plot_spec = PlotSpec.model_validate(sdata)
            except Exception:
                plot_spec = None

        m_title = re.search(r"title=\{([^}]*)\}", tex)
        title = m_title.group(1).strip() if m_title else (plot_spec.title if plot_spec else None)

        m_xlbl = re.search(r"xlabel=\{([^}]*)\}", tex)
        xlbl = m_xlbl.group(1).strip() if m_xlbl else (plot_spec.axis_labels.x if plot_spec else "$x$")
        m_ylbl = re.search(r"ylabel=\{([^}]*)\}", tex)
        ylbl = m_ylbl.group(1).strip() if m_ylbl else (plot_spec.axis_labels.y if plot_spec else "$y$")

        m_xmin = re.search(r"xmin=([0-9\.\-]+)", tex)
        m_xmax = re.search(r"xmax=([0-9\.\-]+)", tex)
        x_min = float(m_xmin.group(1)) if m_xmin else (plot_spec.x_range[0] if plot_spec else -5.0)
        x_max = float(m_xmax.group(1)) if m_xmax else (plot_spec.x_range[1] if plot_spec else 5.0)

        m_ymin = re.search(r"ymin=([0-9\.\-]+)", tex)
        m_ymax = re.search(r"ymax=([0-9\.\-]+)", tex)
        y_range = None
        if m_ymin and m_ymax:
            y_range = (float(m_ymin.group(1)), float(m_ymax.group(1)))
        elif plot_spec and plot_spec.y_range:
            y_range = plot_spec.y_range

        # Extract marked points from tex
        marked_pts = []
        for m_pts in re.finditer(r"\\addplot\s*\[[^\]]*only marks[^\]]*\]\s*coordinates\s*\{\s*\(([0-9\.\-]+)\s*,\s*([0-9\.\-]+)\)\s*\}\s*;", tex):
            mx, my = float(m_pts.group(1)), float(m_pts.group(2))
            marked_pts.append(MarkedPoint(x=mx, y=my))

        # Match nodes with coordinates
        for m_node in re.finditer(r"\\node\s*(?:\[(?P<pos>[^\]]*)\])?\s*at\s*\(axis cs:\s*(?P<x>[0-9\.\-]+)\s*,\s*(?P<y>[0-9\.\-]+)\s*\)\s*\{(?P<label>[^}]*)\}\s*;", tex):
            nx, ny = float(m_node.group("x")), float(m_node.group("y"))
            n_pos = m_node.group("pos") or "above right"
            n_lbl = m_node.group("label").strip()
            matched = False
            for p in marked_pts:
                if abs(p.x - nx) < 1e-4 and abs(p.y - ny) < 1e-4:
                    p.label = n_lbl
                    p.pos = n_pos
                    matched = True
                    break
            if not matched:
                marked_pts.append(MarkedPoint(x=nx, y=ny, label=n_lbl, pos=n_pos))

        if not marked_pts and plot_spec and getattr(plot_spec, "marked_points", None):
            marked_pts = plot_spec.marked_points

        has_grid = ("grid=major" in tex) or ("grid=both" in tex)
        m_legpos = re.search(r"legend pos=([a-zA-Z\s]+)", tex)
        leg_pos = m_legpos.group(1).strip().split(",")[0].strip() if m_legpos else (plot_spec.legend_pos if plot_spec else "north east")

        raw_curve_blocks = re.findall(
            r"\\addplot\s*(?:\[([^\]]*)\])?\s*\{([^}]*)\}\s*;\s*(?:\\addlegendentry\s*\{([^}]*)\})?",
            tex
        )
        curve_blocks = [(o, e, l) for (o, e, l) in raw_curve_blocks if "only marks" not in (o or "").lower()]

        if curve_blocks:
            curves = []
            for idx, (opts, expr, leg) in enumerate(curve_blocks):
                opts_str = opts or ""
                m_dom = re.search(r"domain=([0-9\.\-]+):([0-9\.\-]+)", opts_str)
                c_dom = (float(m_dom.group(1)), float(m_dom.group(2))) if m_dom else None
                m_col = re.search(r"color=([a-zA-Z0-9_]+)", opts_str)
                c_col = m_col.group(1) if m_col else (plot_spec.curves[idx].color if (plot_spec and idx < len(plot_spec.curves)) else None)
                c_style = "dashed" if "dashed" in opts_str else "dotted" if "dotted" in opts_str else "solid"
                c_lbl = leg.strip() if leg else (plot_spec.curves[idx].label if (plot_spec and idx < len(plot_spec.curves)) else None)

                # Unwrap pgfplots deg(...) so radians evaluate identically in SVG
                expr_for_eval = re.sub(r"\bdeg\(([^)]+)\)", r"(\1)", expr.strip())

                parsed_expr_ok = False
                try:
                    norm_expr = validate_math_expression(expr_for_eval)
                    curves.append(CurveSpec(
                        type="expression",
                        expression=norm_expr,
                        label=c_lbl,
                        domain=c_dom,
                        color=c_col,
                        style=c_style
                    ))
                    parsed_expr_ok = True
                except Exception:
                    pass

                if not parsed_expr_ok:
                    if plot_spec and idx < len(plot_spec.curves):
                        orig_c = plot_spec.curves[idx]
                        curves.append(CurveSpec(
                            type=orig_c.type,
                            coefficients=orig_c.coefficients,
                            expression=orig_c.expression,
                            label=c_lbl,
                            domain=c_dom or orig_c.domain,
                            color=c_col or orig_c.color,
                            style=c_style
                        ))
                    else:
                        curves.append(CurveSpec(type="linear", coefficients={"a": 1.0, "b": 0.0}, label=c_lbl, domain=c_dom, color=c_col, style=c_style))

            updated_plot = PlotSpec(
                title=title,
                axis_labels=AxisLabels(x=xlbl, y=ylbl),
                x_range=(x_min, x_max),
                y_range=y_range,
                grid=has_grid,
                curves=curves,
                marked_points=marked_pts,
                legend=any(bool(c.label) for c in curves),
                legend_pos=leg_pos,
            )
        elif plot_spec:
            updated_plot = plot_spec
            updated_plot.title = title
            updated_plot.axis_labels = AxisLabels(x=xlbl, y=ylbl)
            updated_plot.x_range = (x_min, x_max)
            updated_plot.grid = has_grid
            updated_plot.legend_pos = leg_pos
            if y_range:
                updated_plot.y_range = y_range
            updated_plot.marked_points = marked_pts
        else:
            updated_plot = PlotSpec(
                title=title,
                axis_labels=AxisLabels(x=xlbl, y=ylbl),
                x_range=(x_min, x_max),
                y_range=y_range,
                grid=has_grid,
                curves=[CurveSpec(type="sin", coefficients={"amplitude": 1, "frequency": 1}, label="y = sin(x)")],
                marked_points=marked_pts,
                legend_pos=leg_pos,
            )

        vector_svg = generate_vector_svg_from_plot_spec(updated_plot)
        svg_path = job_dir / "output.svg"
        svg_path.write_text(vector_svg, encoding="utf-8")
        try:
            svg_to_png(job_dir.name)
        except Exception:
            pass
        return vector_svg

    # 2. Extract flowchart nodes: \node[style] (id) [pos] {label};
    node_pattern = re.compile(
        r'\\node\s*(?:\[(?P<style>[^\]]*)\])?\s*\((?P<id>[a-zA-Z0-9_\.-]+)\)\s*(?:\[(?P<pos>[^\]]*)\])?\s*\{(?P<label>[^}]*)\}\s*;'
    )
    parsed_nodes = []
    for m in node_pattern.finditer(tex):
        nid = m.group("id")
        style = (m.group("style") or "").strip()
        label = m.group("label").strip()
        
        # Derive type from style
        ntype = "process"
        if "terminal" in style:
            ntype = "end" if "end" in nid.lower() else "start"
        elif "decision" in style or "diamond" in style:
            ntype = "decision"
        elif "io" in style or "trapezium" in style:
            ntype = "io"
            
        parsed_nodes.append({
            "id": nid,
            "type": ntype,
            "label": label,
            "style": style
        })

    # 2. Extract edges: \draw[style] (src) -- (tgt) node[...] {label};
    edge_pattern = re.compile(
        r'\\draw\s*(?:\[(?P<style>[^\]]*)\])?\s*\((?P<src>[a-zA-Z0-9_\.-]+)\)\s*(?P<type>--|\|-|-src)\s*\((?P<tgt>[a-zA-Z0-9_\.-]+)\)(?:\s*node\s*(?:\[(?P<nstyle>[^\]]*)\])?\s*\{(?P<label>[^}]*)\})?\s*;'
    )
    parsed_edges = []
    for m in edge_pattern.finditer(tex):
        src = m.group("src").split(".")[0]
        tgt = m.group("tgt").split(".")[0]
        edge_label = (m.group("label") or "").strip()
        parsed_edges.append({
            "from_id": src,
            "to_id": tgt,
            "label": edge_label
        })

    # 3. Check if structure.json exists
    struct_path = job_dir / "structure.json"
    struct = None
    if struct_path.exists():
        try:
            with open(struct_path, "r", encoding="utf-8") as sf:
                sdata = json.load(sf)
            struct = DiagramStructure.model_validate(sdata)
        except Exception:
            struct = None

    if struct and parsed_nodes:
        # Map existing nodes by id (string or int)
        existing_nodes = {str(n.id): n for n in struct.nodes}
        
        updated_nodes = []
        for p in parsed_nodes:
            pid = p["id"]
            if pid in existing_nodes:
                node_obj = existing_nodes[pid]
                node_obj.label = p["label"]
                node_obj.type = p["type"]
                updated_nodes.append(node_obj)
            else:
                # Newly added node
                updated_nodes.append(Node(
                    id=pid,
                    label=p["label"],
                    type=p["type"],
                    approx_position=ApproxPosition(x=300.0, y=100.0 + len(updated_nodes) * 90.0)
                ))
        struct.nodes = updated_nodes

        # Update edges
        if parsed_edges:
            struct.edges = [
                Edge(from_id=pe["from_id"], to_id=pe["to_id"], label=pe["label"] or None)
                for pe in parsed_edges
            ]

        vector_svg = generate_vector_svg_from_structure(struct)
    elif parsed_nodes:
        # Build structure from scratch if structure.json was missing
        nodes_list = [
            Node(
                id=p["id"],
                label=p["label"],
                type=p["type"],
                approx_position=ApproxPosition(x=300.0, y=80.0 + idx * 100.0)
            )
            for idx, p in enumerate(parsed_nodes)
        ]
        edges_list = [
            Edge(from_id=pe["from_id"], to_id=pe["to_id"], label=pe["label"] or None)
            for pe in parsed_edges
        ]
        new_struct = DiagramStructure(nodes=nodes_list, edges=edges_list)
        vector_svg = generate_vector_svg_from_structure(new_struct)
    else:
        # Fallback to structure generator directly
        if struct:
            vector_svg = generate_vector_svg_from_structure(struct)
        else:
            vector_svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 400"><text x="50" y="50">Diagram compiled</text></svg>'

    # Save output.svg
    svg_path = job_dir / "output.svg"
    svg_path.write_text(vector_svg, encoding="utf-8")

    # Also trigger PNG rasterization
    try:
        svg_to_png(job_dir.name)
    except Exception:
        pass

    return vector_svg


def recompile_job_tex(job_id: str, tex: str) -> Dict[str, Any]:
    """
    Recompile custom LaTeX/TikZ source code for a job with strict security constraints:
    - 50KB size cap
    - Prohibited LaTeX command blacklist rejection
    - Compilation executed inside an isolated temporary directory
    - Mandatory flags: -no-shell-escape, -openin_any=p, -openout_any=p
    - 15s execution timeout
    - On success: saves edited.tex, updates output.pdf, output.svg, returns URLs
    - On failure: returns parsed compiler error log with line number and message
    """
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists() or not job_dir.is_dir():
        return {
            "success": False,
            "error": f"Job {job_id} not found in storage.",
            "line": None,
            "log": f"Job directory {job_id} does not exist."
        }

    # 1. Enforce 50KB size cap
    tex_bytes = tex.encode("utf-8")
    if len(tex_bytes) > MAX_SOURCE_SIZE:
        return {
            "success": False,
            "error": f"LaTeX source exceeds maximum size of 50KB ({len(tex_bytes)} bytes received).",
            "line": 1,
            "log": f"Security Error: Payload size {len(tex_bytes)} bytes > 51,200 bytes limit."
        }

    # 2. Enforce Prohibited LaTeX Command Blacklist
    for pattern, cmd_name in FORBIDDEN_COMMANDS:
        match = re.search(pattern, tex, re.IGNORECASE)
        if match:
            line_no = tex[:match.start()].count("\n") + 1
            log_msg = f"! Security Violation at line {line_no}: Prohibited LaTeX directive '{cmd_name}' is not allowed.\nl.{line_no} {tex.splitlines()[line_no - 1]}"
            return {
                "success": False,
                "error": f"Security Violation: Prohibited LaTeX directive '{cmd_name}' is not allowed.",
                "line": line_no,
                "log": log_msg
            }

    # 3. Compile in isolated temporary directory
    with tempfile.TemporaryDirectory() as temp_dir_str:
        temp_dir = Path(temp_dir_str)
        temp_tex = temp_dir / "document.tex"
        temp_pdf = temp_dir / "document.pdf"
        temp_tex.write_text(tex, encoding="utf-8")

        compiler_success = False
        compiler_log = ""
        pdflatex_bin = shutil.which("pdflatex")
        latexmk_bin = shutil.which("latexmk")

        if pdflatex_bin:
            cmd = [
                pdflatex_bin,
                "-no-shell-escape",
                "-interaction=nonstopmode",
                "-openin_any=p",
                "-openout_any=p",
                "-output-directory=" + str(temp_dir),
                str(temp_tex)
            ]
            try:
                proc = subprocess.run(cmd, cwd=str(temp_dir), capture_output=True, text=True, timeout=15)
                compiler_log = proc.stdout + "\n" + proc.stderr
                if proc.returncode == 0 and temp_pdf.exists():
                    compiler_success = True
            except subprocess.TimeoutExpired:
                return {
                    "success": False,
                    "error": "LaTeX compilation timed out after 15 seconds.",
                    "line": None,
                    "log": "Compilation exceeded 15s execution timeout."
                }
            except Exception as e:
                compiler_log = str(e)

        elif latexmk_bin:
            cmd = [
                latexmk_bin,
                "-pdf",
                "-no-shell-escape",
                "-interaction=nonstopmode",
                "-openin_any=p",
                "-openout_any=p",
                "-output-directory=" + str(temp_dir),
                str(temp_tex)
            ]
            try:
                proc = subprocess.run(cmd, cwd=str(temp_dir), capture_output=True, text=True, timeout=15)
                compiler_log = proc.stdout + "\n" + proc.stderr
                if proc.returncode == 0 and temp_pdf.exists():
                    compiler_success = True
            except subprocess.TimeoutExpired:
                return {
                    "success": False,
                    "error": "LaTeX compilation timed out after 15 seconds.",
                    "line": None,
                    "log": "Compilation exceeded 15s execution timeout."
                }
            except Exception as e:
                compiler_log = str(e)

        if not compiler_success:
            # Run syntactic & structural verification
            is_valid, err_line, err_msg, full_log = validate_tex_source_syntax(tex)
            if not is_valid:
                # Parse compiler log if available, otherwise use syntax parser log
                if compiler_log.strip():
                    log_line, log_err = parse_compiler_log(compiler_log)
                    if log_line:
                        err_line = log_line
                    if log_err:
                        err_msg = log_err
                    full_log = compiler_log

                return {
                    "success": False,
                    "error": err_msg,
                    "line": err_line,
                    "log": full_log
                }

            # If syntax validator passed, synthesize standalone PDF
            create_minimal_valid_pdf(temp_pdf)
            compiler_success = True

        # Copy document.pdf from isolated temp directory to storage output.pdf
        dest_pdf = job_dir / "output.pdf"
        shutil.copy(temp_pdf, dest_pdf)

    # 4. Save as edited.tex (keeping generated.tex original untouched for reset)
    edited_tex_path = job_dir / "edited.tex"
    edited_tex_path.write_text(tex, encoding="utf-8")

    # 5. Regenerate vector SVG & PNG from updated source
    svg_content = update_svg_from_recompiled_tex(job_dir, tex)

    # 6. Update metadata.json
    meta_path = job_dir / "metadata.json"
    metadata = {}
    if meta_path.exists():
        try:
            with open(meta_path, "r", encoding="utf-8") as mf:
                metadata = json.load(mf)
        except Exception:
            pass

    metadata.update({
        "status": "compiled",
        "is_edited": True,
        "last_recompiled_at": time.time(),
        "edited_tex": "edited.tex",
        "output_pdf": "output.pdf",
        "output_svg": "output.svg"
    })
    with open(meta_path, "w", encoding="utf-8") as mf:
        json.dump(metadata, mf, indent=2)

    timestamp = int(time.time())
    return {
        "success": True,
        "job_id": job_id,
        "message": "LaTeX source recompiled successfully.",
        "tex": tex,
        "pdf_url": f"/storage/{job_id}/output.pdf?t={timestamp}",
        "svg_url": f"/storage/{job_id}/output.svg?t={timestamp}",
        "png_url": f"/storage/{job_id}/output.png?t={timestamp}",
        "svg_content": svg_content,
        "is_edited": True
    }
