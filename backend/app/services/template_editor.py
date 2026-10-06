import re
from pathlib import Path
from typing import Union, List, Dict, Any, Optional

from ..schemas.structure import DiagramStructure, Node, Edge
from ..schemas.operations import OperationList


def escape_latex_text(text: str) -> str:
    """
    Escape special LaTeX characters in user labels to prevent compilation errors,
    while preserving math mode if user writes $...$.
    """
    if not text:
        return ""
    if text.startswith("$") and text.endswith("$"):
        return text
        
    replacements = [
        ("&", r"\&"),
        ("%", r"\%"),
        ("#", r"\#"),
        ("_", r"\_"),
    ]
    escaped = text
    for char, rep in replacements:
        pattern = r"(?<!\\)" + re.escape(char)
        escaped = re.sub(pattern, rep, escaped)

    # Format multi-line labels with LaTeX linebreaks for centered text
    if "\n" in escaped:
        escaped = " \\\\ ".join(line.strip() for line in escaped.splitlines() if line.strip())

    return escaped


def get_shape_style(node_type: str) -> str:
    """Map generic diagram node type to TikZ style."""
    ntype = (node_type or "process").lower()
    if ntype in ["start", "end", "terminal"]:
        return "terminal"
    elif ntype in ["decision", "condition", "rhombus", "diamond"]:
        return "decision"
    elif ntype in ["io", "input", "output", "parallelogram", "data"]:
        return "io"
    else:
        return "process"


def build_dynamic_tikz_from_structure(
    struct: DiagramStructure,
    vertical_sep: float = 0.95,
    horizontal_sep: float = 1.8
) -> str:
    """
    Programmatically compile ANY DiagramStructure (arbitrary nodes, shapes, and edge topologies)
    into clean, standalone TikZ LaTeX code without relying on rigid static templates.
    """
    if not struct.nodes:
        return "% Empty diagram structure"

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

    # 2. Dynamic Node Definitions
    tikz_nodes = []
    for i, nid in enumerate(spine):
        n = nodes_by_id[nid]
        style = get_shape_style(n.type)
        label = escape_latex_text(n.label)
        pos = "" if i == 0 else f", below={vertical_sep}cm of {spine[i-1]}"
        tikz_nodes.append(f"  \\node[{style}{pos}] ({nid}) {{{label}}};")

    placed_side_parents = {}
    for nid in side_nodes:
        n = nodes_by_id[nid]
        style = get_shape_style(n.type)
        label = escape_latex_text(n.label)
        parents = adj_in.get(nid, [])
        parent_id = parents[0] if parents else spine[-1]
        
        if parent_id in placed_side_parents:
            prev_side_id = placed_side_parents[parent_id]
            tikz_nodes.append(f"  \\node[{style}, below={vertical_sep}cm of {prev_side_id}] ({nid}) {{{label}}};")
        else:
            tikz_nodes.append(f"  \\node[{style}, right={horizontal_sep}cm of {parent_id}] ({nid}) {{{label}}};")
        placed_side_parents[parent_id] = nid

    # 3. Dynamic Edge Wiring & Feedback Loop Routing
    spine_index = {nid: i for i, nid in enumerate(spine)}
    tikz_edges = []

    for e in struct.edges:
        src = str(e.from_id)
        tgt = str(e.to_id)
        lbl_str = f" node[midway, above, elabel] {{{escape_latex_text(e.label)}}}" if e.label else ""
        
        if src in spine_index and tgt in spine_index:
            s_idx = spine_index[src]
            t_idx = spine_index[tgt]
            
            if t_idx == s_idx + 1:
                # Direct sequential downward flow
                f_lbl = f" node[midway, right, elabel] {{{escape_latex_text(e.label)}}}" if e.label else ""
                tikz_edges.append(f"  \\draw[flow] ({src}) -- ({tgt}){f_lbl};")
            elif t_idx > s_idx + 1:
                # Forward bypass jumping past intermediate nodes (route around right side)
                bp_lbl = f" node[pos=0.15, above, elabel] {{{escape_latex_text(e.label)}}}" if e.label else ""
                tikz_edges.append(f"  \\draw[flow] ({src}.east) -- ++(1.8cm, 0) |- ({tgt}.north){bp_lbl};")
            else:
                # Feedback loop / self-loop jumping upward (route around left side)
                lp_lbl = f" node[pos=0.15, above, elabel] {{{escape_latex_text(e.label)}}}" if e.label else ""
                tikz_edges.append(f"  \\draw[loop] ({src}.west) -- ++(-1.2cm, 0) |- ({tgt}.west){lp_lbl};")
                
        elif src in spine and tgt in side_nodes:
            # Spine branching to side node
            tikz_edges.append(f"  \\draw[flow] ({src}.east) -- ({tgt}.west){lbl_str};")
            
        elif src in side_nodes and tgt in spine_index:
            # Side node reconnecting to spine
            s_parent = adj_in.get(src, [spine[-1]])[0]
            p_idx = spine_index.get(s_parent, len(spine))
            t_idx = spine_index[tgt]
            if t_idx <= p_idx:
                # Loop back up to ancestor
                tikz_edges.append(f"  \\draw[loop] ({src}.north) |- ({tgt}.east){lbl_str};")
            else:
                # Merge down into spine
                tikz_edges.append(f"  \\draw[flow] ({src}.south) |- ({tgt}.east){lbl_str};")
                
        else:
            flow_lbl = f" node[midway, right, elabel] {{{escape_latex_text(e.label)}}}" if e.label else ""
            tikz_edges.append(f"  \\draw[flow] ({src}) -- ({tgt}){flow_lbl};")

    nodes_str = "\n".join(tikz_nodes)
    edges_str = "\n".join(tikz_edges)

    # Standalone TikZ Template Document
    doc = f"""\\documentclass[border=8pt]{{standalone}}
\\usepackage{{tikz}}
\\usetikzlibrary{{positioning, arrows.meta, shapes.geometric, shapes.misc}}

\\definecolor{{otblue}}{{HTML}}{{0072B2}}
\\definecolor{{otorange}}{{HTML}}{{E69F00}}
\\definecolor{{otteal}}{{HTML}}{{009E73}}
\\definecolor{{otpurple}}{{HTML}}{{CC79A7}}
\\definecolor{{otgray}}{{HTML}}{{5A5A5A}}

\\begin{{document}}
\\begin{{tikzpicture}}[
    node distance={vertical_sep}cm,
    >={{Stealth[length=2.4mm]}},
    base/.style={{
      line width=0.7pt, align=center, font=\\sffamily\\small,
      minimum width=2.5cm, minimum height=0.95cm,
    }},
    terminal/.style={{base, shape=rounded rectangle, draw=otteal!70!black, fill=otteal!16}},
    process/.style={{base, rounded corners=3pt, draw=otblue!70!black, fill=otblue!16}},
    io/.style={{base, shape=trapezium, trapezium left angle=70, trapezium right angle=110,
      draw=otblue!70!black, fill=otblue!16, inner sep=4pt}},
    decision/.style={{base, shape=diamond, aspect=2.2, inner sep=1pt,
      draw=otorange!80!black, fill=otorange!20, minimum width=2.6cm}},
    flow/.style={{draw=otgray!75, line width=0.9pt, ->}},
    loop/.style={{draw=otpurple!85!black, line width=1.0pt, ->}},
    elabel/.style={{font=\\sffamily\\footnotesize, text=otgray}},
  ]

{nodes_str}

{edges_str}

\\end{{tikzpicture}}
\\end{{document}}
"""
    return doc


def apply_operations(
    template_path: Union[str, Path],
    operations: Union[OperationList, dict, list]
) -> str:
    """
    Legacy macro-substitution editor for fixed templates.
    """
    path_obj = Path(template_path)
    if not path_obj.exists():
        raise FileNotFoundError(f"Template file not found at: {template_path}")
        
    with open(path_obj, "r", encoding="utf-8") as f:
        tex = f.read()

    if isinstance(operations, dict):
        op_list = OperationList.model_validate(operations).operations
    elif isinstance(operations, list):
        op_list = operations
    elif isinstance(operations, OperationList):
        op_list = operations.operations
    else:
        raise ValueError("Invalid operations format. Expected OperationList or dict.")

    for item in op_list:
        if isinstance(item, dict):
            op_type = item.get("op", "")
            macro = item.get("macro") or item.get("param", "")
            val = item.get("value", "")
        else:
            op_type = getattr(item, "op", "")
            macro = getattr(item, "macro", None) or getattr(item, "param", "")
            val = getattr(item, "value", "")
            
        if op_type in ["set_label", "rename_step", "set_parameter"]:
            clean_macro = macro.lstrip("\\").strip()
            clean_val = escape_latex_text(str(val)) if op_type != "set_parameter" else str(val).strip()
            pattern = rf"(\\def\s*\\{re.escape(clean_macro)}\s*\{{)[^}}]*(\}})"
            if re.search(pattern, tex):
                tex = re.sub(pattern, rf"\g<1>{clean_val}\2", tex)
            else:
                param_anchor = "% ==== parameters (edit these) ============================================"
                if param_anchor in tex:
                    insert_line = f"\n\\def\\{clean_macro}{{{clean_val}}}"
                    tex = tex.replace(param_anchor, param_anchor + insert_line, 1)

    return tex
