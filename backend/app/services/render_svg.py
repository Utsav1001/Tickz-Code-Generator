import os
import shutil
import subprocess
import json
import re
import html
from pathlib import Path
from typing import Optional, Dict

from ..config import settings
from ..schemas.structure import DiagramStructure


def generate_vector_svg_from_structure(
    struct: DiagramStructure,
    width: int = 600,
    min_height: int = 650
) -> str:
    """
    Generate a high-fidelity vector SVG programmatically from ANY DiagramStructure.
    Matches exact Okabe-Ito colors:
      - otblue (#0072B2, fill #e6f1f8)
      - otorange (#E69F00, fill #fdf5e6)
      - otteal (#009E73, fill #e8f6f2)
      - otpurple (#CC79A7, fill #f8edf4)
      - otgray (#5A5A5A)
    """
    if not struct.nodes:
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 200"><text x="20" y="40">Empty diagram</text></svg>'

    nodes_by_id = {str(n.id): n for n in struct.nodes}
    adj_out = {str(n.id): [] for n in struct.nodes}
    adj_in = {str(n.id): [] for n in struct.nodes}
    edge_map = {}

    for e in struct.edges:
        src = str(e.from_id)
        tgt = str(e.to_id)
        if src in nodes_by_id and tgt in nodes_by_id:
            adj_out[src].append(tgt)
            adj_in[tgt].append(src)
            edge_map[(src, tgt)] = e.label

    # 1. Topological Spine vs Side Column Classification
    positions = [n.approx_position for n in struct.nodes if n.approx_position]
    x_base = positions[0].x if positions else 300.0

    spine_candidates = []
    side_candidates = []

    for n in struct.nodes:
        nid = str(n.id)
        if n.approx_position and (n.approx_position.x - x_base > 100):
            side_candidates.append(nid)
        else:
            spine_candidates.append(nid)

    # Sort spine nodes along vertical flow by Y coordinate
    spine = sorted(
        spine_candidates,
        key=lambda nid: (nodes_by_id[nid].approx_position.y if nodes_by_id[nid].approx_position else 0.0)
    )

    # Sort side nodes by Y coordinate
    side_nodes = sorted(
        side_candidates,
        key=lambda nid: (nodes_by_id[nid].approx_position.y if nodes_by_id[nid].approx_position else 0.0)
    )

    # 2. Layout coordinates calculation
    cx = 240
    bw = 180
    bh = 50
    v_gap = 105

    coords = {}
    for i, nid in enumerate(spine):
        coords[nid] = (cx, 60 + i * v_gap)

    x_side = 470
    placed_side_parents = {}
    for nid in side_nodes:
        parents = adj_in.get(nid, [])
        parent_id = parents[0] if parents else spine[-1]
        if parent_id in placed_side_parents:
            prev_y = coords[placed_side_parents[parent_id]][1]
            coords[nid] = (x_side, prev_y + v_gap)
        else:
            parent_y = coords.get(parent_id, (cx, 60))[1]
            coords[nid] = (x_side, parent_y)
        placed_side_parents[parent_id] = nid

    total_height = max(min_height, max((y for _, y in coords.values()), default=400) + 90)

    # 3. Build SVG Elements
    # Defs: arrow markers & shadow
    svg_defs = """  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#5A5A5A" />
    </marker>
    <marker id="loop-arrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#CC79A7" />
    </marker>
    <filter id="shadow" x="-5%" y="-5%" width="110%" height="115%" filterUnits="userSpaceOnUse">
      <feDropShadow dx="0" dy="2" stdDeviation="2" flood-color="#0f172a" flood-opacity="0.06"/>
    </filter>
  </defs>"""

    # Draw edges first so they are behind nodes
    spine_index = {nid: i for i, nid in enumerate(spine)}
    edge_elements = []

    for e in struct.edges:
        src = str(e.from_id)
        tgt = str(e.to_id)
        if src not in coords or tgt not in coords:
            continue

        sx, sy = coords[src]
        tx, ty = coords[tgt]
        lbl = html.escape(e.label or "")

        if src in spine_index and tgt in spine_index:
            s_idx = spine_index[src]
            t_idx = spine_index[tgt]
            
            if t_idx == s_idx + 1:
                # Direct sequential downward flow
                edge_elements.append(f'  <line x1="{sx}" y1="{sy + bh//2}" x2="{tx}" y2="{ty - bh//2}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />')
                if lbl:
                    edge_elements.append(f'  <text x="{sx + 14}" y="{(sy + ty)//2}" font-size="12" fill="#5A5A5A" font-weight="600">{lbl}</text>')
            elif t_idx > s_idx + 1:
                # Forward bypass jumping past intermediate nodes (route around right side)
                bx = sx + bw//2 + 55
                path_d = f"M {sx + bw//2} {sy} L {bx} {sy} L {bx} {ty} L {tx + bw//2} {ty}"
                edge_elements.append(f'  <path d="{path_d}" fill="none" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />')
                if lbl:
                    edge_elements.append(f'  <text x="{sx + bw//2 + 15}" y="{sy - 8}" font-size="12" fill="#5A5A5A" font-weight="600">{lbl}</text>')
            else:
                # Feedback loop / self-loop jumping upward (route around left side)
                lx = sx - bw//2 - 45
                path_d = f"M {sx - bw//2} {sy} L {lx} {sy} L {lx} {ty} L {tx - bw//2} {ty}"
                edge_elements.append(f'  <path d="{path_d}" fill="none" stroke="#CC79A7" stroke-width="2" marker-end="url(#loop-arrow)" />')
                if lbl:
                    edge_elements.append(f'  <text x="{lx + 6}" y="{ty - 8}" font-size="12" fill="#7a2a5e" font-weight="600">{lbl}</text>')

        elif src in spine and tgt in side_nodes:
            # Lateral branch to side node
            edge_elements.append(f'  <line x1="{sx + bw//2}" y1="{sy}" x2="{tx - bw//2}" y2="{ty}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />')
            if lbl:
                edge_elements.append(f'  <text x="{sx + bw//2 + 18}" y="{sy - 8}" font-size="12" fill="#5A5A5A" font-weight="600">{lbl}</text>')

        elif src in side_nodes and tgt in spine_index:
            # Side node connecting back to spine
            s_parent = adj_in.get(src, [spine[-1]])[0]
            p_idx = spine_index.get(s_parent, len(spine))
            t_idx = spine_index[tgt]
            if t_idx <= p_idx:
                path_d = f"M {sx} {sy - bh//2} L {sx} {ty} L {tx + bw//2} {ty}"
                edge_elements.append(f'  <path d="{path_d}" fill="none" stroke="#CC79A7" stroke-width="2" marker-end="url(#loop-arrow)" />')
            else:
                path_d = f"M {sx} {sy + bh//2} L {sx} {ty} L {tx + bw//2} {ty}"
                edge_elements.append(f'  <path d="{path_d}" fill="none" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />')
            if lbl:
                edge_elements.append(f'  <text x="{sx - 35}" y="{ty - 8}" font-size="12" fill="#7a2a5e" font-weight="600">{lbl}</text>')

        else:
            edge_elements.append(f'  <line x1="{sx}" y1="{sy + bh//2}" x2="{tx}" y2="{ty - bh//2}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />')
            if lbl:
                edge_elements.append(f'  <text x="{sx + 14}" y="{(sy + ty)//2}" font-size="12" fill="#5A5A5A" font-weight="600">{lbl}</text>')

    # Draw nodes
    node_elements = []
    for nid, (x, y) in coords.items():
        n = nodes_by_id[nid]
        ntype = (n.type or "process").lower()

        lines = [html.escape(l.strip()) for l in (n.label or "").splitlines() if l.strip()]
        if not lines:
            lines = [""]
        if len(lines) == 1:
            text_svg = f'<text x="{x}" y="{y + 5}" text-anchor="middle" font-size="13" font-weight="500">{lines[0]}</text>'
        else:
            start_y = y - (len(lines) - 1) * 8
            tspans = "\n".join(f'    <tspan x="{x}" dy="{16 if i > 0 else 0}">{line}</tspan>' for i, line in enumerate(lines))
            text_svg = f'<text x="{x}" y="{start_y}" text-anchor="middle" font-size="12" font-weight="500">\n{tspans}\n  </text>'

        if ntype in ["start", "end", "terminal"]:
            node_elements.append(
                f'  <rect x="{x - bw//2}" y="{y - bh//2}" width="{bw}" height="{bh}" rx="23" ry="23" fill="#e8f6f2" stroke="#009E73" stroke-width="1.8" filter="url(#shadow)"/>\n'
                f'  {text_svg}'
            )
        elif ntype in ["decision", "condition", "diamond", "rhombus"]:
            dw, dh = 72, 38
            pts = f"{x},{y - dh} {x + dw},{y} {x},{y + dh} {x - dw},{y}"
            node_elements.append(
                f'  <polygon points="{pts}" fill="#fdf5e6" stroke="#E69F00" stroke-width="2" filter="url(#shadow)"/>\n'
                f'  {text_svg}'
            )
        elif ntype in ["io", "input", "output", "parallelogram"]:
            slant = 14
            pts = f"{x - bw//2 + slant},{y - bh//2} {x + bw//2 + slant},{y - bh//2} {x + bw//2 - slant},{y + bh//2} {x - bw//2 - slant},{y + bh//2}"
            node_elements.append(
                f'  <polygon points="{pts}" fill="#e6f1f8" stroke="#0072B2" stroke-width="1.8" filter="url(#shadow)"/>\n'
                f'  {text_svg}'
            )
        else:  # default process
            node_elements.append(
                f'  <rect x="{x - bw//2}" y="{y - bh//2}" width="{bw}" height="{bh}" rx="6" ry="6" fill="#e6f1f8" stroke="#0072B2" stroke-width="1.8" filter="url(#shadow)"/>\n'
                f'  {text_svg}'
            )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {total_height}" width="100%" height="100%" style="background:#ffffff; font-family:-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
{svg_defs}

  <!-- Edge Connections -->
{chr(10).join(edge_elements)}

  <!-- Graph Nodes -->
{chr(10).join(node_elements)}
</svg>"""
    return svg


def generate_flowchart_vector_svg(tex_content: str, width: int = 560, height: int = 680) -> str:
    """Legacy helper for fallback templates."""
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

    cx = 240
    bw = 180
    bh = 46
    y_start, y_read, y_check, y_proc, y_end = 50, 140, 250, 380, 480
    x_error, y_error, ew, eh = 440, 250, 130, 46

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="100%" height="100%" style="background:#ffffff; font-family:-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#5A5A5A" />
    </marker>
    <marker id="loop-arrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#CC79A7" />
    </marker>
    <filter id="shadow" x="-5%" y="-5%" width="110%" height="115%" filterUnits="userSpaceOnUse">
      <feDropShadow dx="0" dy="2" stdDeviation="2" flood-color="#0f172a" flood-opacity="0.06"/>
    </filter>
  </defs>

  <line x1="{cx}" y1="{y_start + bh//2}" x2="{cx}" y2="{y_read - bh//2}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />
  <line x1="{cx}" y1="{y_read + bh//2}" x2="{cx}" y2="{y_check - 42}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />
  <line x1="{cx}" y1="{y_check + 42}" x2="{cx}" y2="{y_proc - bh//2}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />
  <text x="{cx + 12}" y="{y_check + 65}" font-size="12" fill="#5A5A5A" font-weight="500">{yes_lbl}</text>
  <line x1="{cx}" y1="{y_proc + bh//2}" x2="{cx}" y2="{y_end - bh//2}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />
  <line x1="{cx + 68}" y1="{y_check}" x2="{x_error - ew//2}" y2="{y_error}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />
  <text x="{cx + 80}" y="{y_check - 8}" font-size="12" fill="#5A5A5A" font-weight="500">{no_lbl}</text>
  <path d="M {x_error} {y_error - eh//2} L {x_error} {y_read} L {cx + bw//2} {y_read}" fill="none" stroke="#CC79A7" stroke-width="2" marker-end="url(#loop-arrow)" />
  <text x="{x_error - 45}" y="{y_read - 8}" font-size="12" fill="#7a2a5e" font-weight="600">{loop_lbl}</text>

  <rect x="{cx - bw//2}" y="{y_start - bh//2}" width="{bw}" height="{bh}" rx="23" ry="23" fill="#e8f6f2" stroke="#009E73" stroke-width="1.8" filter="url(#shadow)"/>
  <text x="{cx}" y="{y_start + 5}" text-anchor="middle" font-size="14" font-weight="600" fill="#004d38">{start_lbl}</text>
  <rect x="{cx - bw//2}" y="{y_read - bh//2}" width="{bw}" height="{bh}" rx="6" ry="6" fill="#e6f1f8" stroke="#0072B2" stroke-width="1.8" filter="url(#shadow)"/>
  <text x="{cx}" y="{y_read + 5}" text-anchor="middle" font-size="13.5" font-weight="500" fill="#00395a">{read_lbl}</text>
  <polygon points="{cx},{y_check - 42} {cx + 68},{y_check} {cx},{y_check + 42} {cx - 68},{y_check}" fill="#fdf5e6" stroke="#E69F00" stroke-width="2" filter="url(#shadow)"/>
  <text x="{cx}" y="{y_check + 5}" text-anchor="middle" font-size="13.5" font-weight="600" fill="#7a4e00">{check_lbl}</text>
  <rect x="{cx - bw//2}" y="{y_proc - bh//2}" width="{bw}" height="{bh}" rx="6" ry="6" fill="#e6f1f8" stroke="#0072B2" stroke-width="1.8" filter="url(#shadow)"/>
  <text x="{cx}" y="{y_proc + 5}" text-anchor="middle" font-size="13.5" font-weight="500" fill="#00395a">{proc_lbl}</text>
  <rect x="{cx - bw//2}" y="{y_end - bh//2}" width="{bw}" height="{bh}" rx="23" ry="23" fill="#e8f6f2" stroke="#009E73" stroke-width="1.8" filter="url(#shadow)"/>
  <text x="{cx}" y="{y_end + 5}" text-anchor="middle" font-size="14" font-weight="600" fill="#004d38">{end_lbl}</text>
  <rect x="{x_error - ew//2}" y="{y_error - eh//2}" width="{ew}" height="{eh}" rx="6" ry="6" fill="#e6f1f8" stroke="#0072B2" stroke-width="1.8" filter="url(#shadow)"/>
  <text x="{x_error}" y="{y_error + 5}" text-anchor="middle" font-size="13" font-weight="500" fill="#00395a">{error_lbl}</text>
</svg>"""
    return svg


def pdf_to_svg(job_id: str) -> Optional[Path]:
    """
    Render output.pdf into scalable vector output.svg in backend/storage/{job_id}/.
    Uses dvisvgm/pdf2svg if present, or dynamic DiagramStructure vector SVG generator.
    """
    job_dir = settings.storage_dir / job_id
    if not job_dir.exists():
        raise FileNotFoundError(f"Job directory {job_id} not found.")

    pdf_path = job_dir / "output.pdf"
    svg_path = job_dir / "output.svg"
    structure_path = job_dir / "structure.json"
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

    # 3. Dynamic Vector SVG generator from structure.json
    if structure_path.exists():
        try:
            with open(structure_path, "r", encoding="utf-8") as f:
                struct_data = json.load(f)
            struct_obj = DiagramStructure.model_validate(struct_data)
            vector_svg = generate_vector_svg_from_structure(struct_obj)
            with open(svg_path, "w", encoding="utf-8") as sf:
                sf.write(vector_svg)
            try:
                svg_to_png(job_id)
            except Exception:
                pass
            return svg_path
        except Exception:
            pass

    # 4. Fallback from generated.tex
    tex_content = ""
    if tex_path.exists():
        with open(tex_path, "r", encoding="utf-8") as f:
            tex_content = f.read()

    vector_svg = generate_flowchart_vector_svg(tex_content)
    with open(svg_path, "w", encoding="utf-8") as sf:
        sf.write(vector_svg)
    try:
        svg_to_png(job_id)
    except Exception:
        pass

    return svg_path


def svg_to_png(job_id: str) -> Optional[Path]:
    """
    Render output.svg into raster output.png using headless browser if available.
    """
    job_dir = settings.storage_dir / job_id
    svg_path = job_dir / "output.svg"
    png_path = job_dir / "output.png"
    if not svg_path.exists():
        return None
    if png_path.exists():
        return png_path

    chrome_candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("google-chrome"),
        shutil.which("chrome"),
        shutil.which("chromium"),
        shutil.which("msedge"),
    ]
    browser_bin = next((c for c in chrome_candidates if c and Path(c).exists()), None)
    if browser_bin:
        try:
            html_path = job_dir / "_render_tmp.html"
            svg_content = svg_path.read_text(encoding="utf-8")
            html_path.write_text(
                f"<!DOCTYPE html><html><body style='margin:0;padding:20px;background:#ffffff;display:flex;justify-content:center;'>{svg_content}</body></html>",
                encoding="utf-8"
            )
            cmd = [
                str(browser_bin),
                "--headless=new",
                "--disable-gpu",
                f"--screenshot={str(png_path)}",
                "--window-size=680,900",
                html_path.resolve().as_uri()
            ]
            subprocess.run(cmd, capture_output=True, timeout=12)
            if html_path.exists():
                html_path.unlink()
            if png_path.exists():
                return png_path
        except Exception:
            pass
    return None
