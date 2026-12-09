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
    elif ntype == "circle":
        return "circle"
    elif ntype in ["decision", "condition", "rhombus", "diamond"]:
        return "decision"
    elif ntype in ["io", "input", "output", "parallelogram", "data"]:
        return "io"
    elif ntype == "block":
        return "block"
    elif ntype == "operator":
        return "operator"
    elif ntype == "text":
        return "text"
    else:
        return "process"


def format_block_diagram_label(text: str) -> str:
    """
    Format block-diagram node labels:
    - Wrap single letters ($Q$, $K$, $V$, $A$, $Y$) and math symbols ($\\cdot$, $.^\\top$, $\\oplus$) in math mode.
    - Keep operator words like 'softmax', 'add', 'layer 1' as plain text.
    """
    if not text:
        return ""
    # Repair JSON-unescaped \t -> tab in \top / \times / \text
    s = text.strip().replace("\top", r"\top").replace("\times", r"\times").replace("\text", r"\text")
    if s in ("$cdot$", "cdot"):
        return r"$\cdot$"
    if s.startswith("$") and s.endswith("$"):
        return s

    # Map common mathematical symbols / operator glyphs
    symbol_map = {
        "·": r"$\cdot$",
        ".": r"$\cdot$",
        "⋅": r"$\cdot$",
        "*": r"$\cdot$",
        r"\cdot": r"$\cdot$",
        ".T": r"$.^\top$",
        ".^T": r"$.^\top$",
        r".^\top": r"$.^\top$",
        ".⊤": r"$.^\top$",
        "⊤": r"$.^\top$",
        "⊕": r"$\oplus$",
        "+": r"$+$",
    }
    if s in symbol_map:
        return symbol_map[s]

    # Single alphabetical letter (e.g. Q, K, V, A, Y, x) -> math mode
    if len(s) == 1 and s.isalpha():
        return f"${s}$"

    # Explicit math syntax (e.g. F(x) + x, a(x), x_1, QK^\top)
    if any(ch in s for ch in ("^", "\\", "→", "↦", "≤", "≥")) or re.match(r"^[a-zA-Z]\([a-zA-Z]\)$", s):
        return f"${s}$"

    # Plain-text operators (softmax, layer 1, add, etc.) and multi-word prose
    return escape_latex_text(s)


def _snap_dim_cm(val: float, min_cm: float = 0.6, max_cm: float = 4.0) -> float:
    clamped = max(min_cm, min(max_cm, val))
    return round(clamped * 10.0) / 10.0


def _snap_pos_cm(val: float) -> float:
    return round(val * 10.0) / 10.0


def build_block_diagram_tikz(
    struct: DiagramStructure,
    canvas_width_cm: float = 14.0,
    canvas_height_cm: float = 10.0,
) -> str:
    """
    Generate variable-size TikZ code for block diagrams using normalized bboxes,
    at (x cm, y cm) placement, per-node minimum width/height clamped to [0.6, 4.0]cm
    on a 0.1cm grid, and orthogonal |- / -| routing to facing anchors.
    """
    if not struct.nodes:
        return "% Empty block diagram structure"

    size_fallbacks = {
        "small": (0.075, 0.08),
        "medium": (0.14, 0.11),
        "large": (0.22, 0.16),
    }

    node_coords_cm: Dict[str, tuple[float, float]] = {}
    tikz_nodes: List[str] = []

    for n in struct.nodes:
        nid = str(n.id)
        if n.bbox is not None:
            bx, by, bw, bh = n.bbox.x, n.bbox.y, n.bbox.w, n.bbox.h
        else:
            sc = n.size_class or ("small" if len((n.label or "").strip()) <= 4 else "medium")
            bw, bh = size_fallbacks.get(sc, (0.14, 0.11))
            bx = max(0.0, min(1.0, n.approx_position.x / 1000.0 if n.approx_position.x > 1.5 else n.approx_position.x))
            by = max(0.0, min(1.0, n.approx_position.y / 1000.0 if n.approx_position.y > 1.5 else n.approx_position.y))

        x_cm = _snap_pos_cm(bx * canvas_width_cm)
        y_cm = _snap_pos_cm((1.0 - by) * canvas_height_cm)
        w_cm = _snap_dim_cm(bw * canvas_width_cm, 0.6, 4.0)
        h_cm = _snap_dim_cm(bh * canvas_height_cm, 0.6, 4.0)
        node_coords_cm[nid] = (x_cm, y_cm)

        style = "operator" if n.size_class == "small" else "block"
        label = format_block_diagram_label(n.label)
        tikz_nodes.append(
            f"  \\node[{style}, minimum width={w_cm:.1f}cm, minimum height={h_cm:.1f}cm] ({nid}) at ({x_cm:.1f}cm, {y_cm:.1f}cm) {{{label}}};"
        )

    # Deduplicate opposing edges with matching/empty labels into bidirectional <->
    pair_map: Dict[tuple[str, str], List[Optional[str]]] = {}
    for e in struct.edges:
        pair_map.setdefault((str(e.from_id), str(e.to_id)), []).append((e.label or "").strip() or None)

    tikz_edges: List[str] = []
    consumed_rev = set()
    for e in struct.edges:
        src, tgt = str(e.from_id), str(e.to_id)
        if src not in node_coords_cm or tgt not in node_coords_cm:
            continue
        if (src, tgt) in consumed_rev:
            continue

        lbl_clean = (e.label or "").strip() or None
        is_bidir = bool(getattr(e, "bidirectional", False))
        rev_labels = pair_map.get((tgt, src), [])
        if not is_bidir and rev_labels and (lbl_clean in rev_labels or (lbl_clean is None and None in rev_labels)):
            is_bidir = True
            consumed_rev.add((tgt, src))

        edge_style = "flow, <->" if is_bidir else "flow"
        sx, sy = node_coords_cm[src]
        tx, ty = node_coords_cm[tgt]
        dx, dy = tx - sx, ty - sy

        lbl_node = f" node[midway, above, elabel] {{{format_block_diagram_label(lbl_clean)}}}" if lbl_clean else ""

        # Snap edge endpoints to a straight line when within 0.15cm of level;
        # otherwise use orthogonal routing chosen from relative node positions.
        if abs(dy) <= 0.15 and abs(dx) >= 0.15:
            sa, ta = ("east", "west") if dx >= 0 else ("west", "east")
            tikz_edges.append(f"  \\draw[{edge_style}] ({src}.{sa}) -- ({tgt}.{ta}){lbl_node};")
        elif abs(dx) <= 0.15 and abs(dy) >= 0.15:
            sa, ta = ("north", "south") if dy >= 0 else ("south", "north")
            lbl_v = f" node[midway, right, elabel] {{{format_block_diagram_label(lbl_clean)}}}" if lbl_clean else ""
            tikz_edges.append(f"  \\draw[{edge_style}] ({src}.{sa}) -- ({tgt}.{ta}){lbl_v};")
        elif abs(dx) >= abs(dy):
            sa = "east" if dx >= 0 else "west"
            ta = "south" if dy >= 0 else "north"
            tikz_edges.append(f"  \\draw[{edge_style}] ({src}.{sa}) -| ({tgt}.{ta}){lbl_node};")
        else:
            sa = "north" if dy >= 0 else "south"
            ta = "west" if dx >= 0 else "east"
            tikz_edges.append(f"  \\draw[{edge_style}] ({src}.{sa}) |- ({tgt}.{ta}){lbl_node};")

    nodes_str = "\n".join(tikz_nodes)
    edges_str = "\n".join(tikz_edges)

    return f"""\\documentclass[border=8pt]{{standalone}}
\\usepackage{{tikz}}
\\usetikzlibrary{{arrows.meta, shapes.geometric, shapes.misc}}

\\definecolor{{otblue}}{{HTML}}{{0072B2}}
\\definecolor{{otorange}}{{HTML}}{{E69F00}}
\\definecolor{{otteal}}{{HTML}}{{009E73}}
\\definecolor{{otpurple}}{{HTML}}{{CC79A7}}
\\definecolor{{otgray}}{{HTML}}{{5A5A5A}}

\\begin{{document}}
\\begin{{tikzpicture}}[
    >={{Stealth[length=2.4mm]}},
    base/.style={{
      line width=0.7pt, align=center, font=\\sffamily\\small,
    }},
    block/.style={{base, rounded corners=3pt, draw=otgray!80, fill=otgray!6}},
    operator/.style={{base, rounded corners=2pt, draw=otgray!80, fill=otgray!12, font=\\sffamily\\scriptsize, inner sep=3pt}},
    flow/.style={{draw=otgray!75, line width=0.9pt, ->}},
    elabel/.style={{font=\\sffamily\\footnotesize, text=otgray}},
  ]

{nodes_str}

{edges_str}

\\end{{tikzpicture}}
\\end{{document}}
"""


def _cluster_1d_fc(values: List[float], tolerance: float) -> List[float]:
    if not values:
        return []
    sorted_vals = sorted(values)
    clusters: List[List[float]] = [[sorted_vals[0]]]
    for v in sorted_vals[1:]:
        if abs(v - (sum(clusters[-1]) / len(clusters[-1]))) <= tolerance:
            clusters[-1].append(v)
        else:
            clusters.append([v])
    return [sum(c) / len(c) for c in clusters]


def build_multi_column_flowchart_tikz(
    struct: DiagramStructure,
    canvas_width_cm: float = 14.0,
    canvas_height_cm: float = 11.0
) -> str:
    """
    2D layered TikZ generator for multi-branch / multi-column flowcharts
    (e.g. 3-way decision fan-outs and cross-connected DAGs).
    """
    nodes_by_id = {str(n.id): n for n in struct.nodes}
    xs = [float(n.approx_position.x) for n in struct.nodes if n.approx_position]
    ys = [float(n.approx_position.y) for n in struct.nodes if n.approx_position]
    min_x, max_x = (min(xs), max(xs)) if xs else (0.0, 1000.0)
    min_y, max_y = (min(ys), max(ys)) if ys else (0.0, 1000.0)
    span_x = max(1.0, max_x - min_x)
    span_y = max(1.0, max_y - min_y)

    # Snap Y positions into horizontal rows
    raw_ys = []
    for n in struct.nodes:
        ny = (float(n.approx_position.y) - min_y) / span_y if n.approx_position else 0.5
        raw_ys.append(ny * canvas_height_cm)
    y_clusters = _cluster_1d_fc(raw_ys, tolerance=0.75)

    node_coords_cm: dict[str, tuple[float, float]] = {}
    tikz_nodes = []
    for n in struct.nodes:
        nid = str(n.id)
        nx = (float(n.approx_position.x) - min_x) / span_x if n.approx_position else 0.5
        ny = (float(n.approx_position.y) - min_y) / span_y if n.approx_position else 0.5
        x_cm = _snap_pos_cm(nx * canvas_width_cm)
        y_raw = (1.0 - ny) * canvas_height_cm
        # Snap to nearest Y row cluster
        if y_clusters:
            ny_cm = ny * canvas_height_cm
            nearest_y = min(y_clusters, key=lambda c: abs(c - ny_cm))
            y_cm = _snap_pos_cm(canvas_height_cm - nearest_y)
        else:
            y_cm = _snap_pos_cm(y_raw)
        node_coords_cm[nid] = (x_cm, y_cm)
        style = get_shape_style(n.type)
        label = escape_latex_text(n.label)
        tikz_nodes.append(f"  \\node[{style}] ({nid}) at ({x_cm}cm, {y_cm}cm) {{{label}}};")

    tikz_edges = []
    for e in struct.edges:
        src = str(e.from_id)
        tgt = str(e.to_id)
        if src not in node_coords_cm or tgt not in node_coords_cm:
            continue
        is_bidir = bool(getattr(e, "bidirectional", False))
        flow_style = "flow, <->" if is_bidir else "flow"
        sx, sy = node_coords_cm[src]
        tx, ty = node_coords_cm[tgt]
        dx, dy = tx - sx, ty - sy
        lbl_clean = (e.label or "").strip()
        lbl_node = f" node[midway, fill=white, inner sep=1.5pt, elabel] {{{escape_latex_text(lbl_clean)}}}" if lbl_clean else ""

        if dy < -0.3 and abs(dx) <= 0.35:
            # Straight downward flow
            tikz_edges.append(f"  \\draw[{flow_style}] ({src}.south) -- ({tgt}.north){lbl_node};")
        elif dy < -0.3:
            # Orthogonal branching / merging
            if (nodes_by_id[src].type or "").lower() == "decision":
                sa = "east" if dx >= 0 else "west"
                tikz_edges.append(f"  \\draw[{flow_style}] ({src}.{sa}) -| ({tgt}.north){lbl_node};")
            else:
                ta = "west" if dx >= 0 else "east"
                tikz_edges.append(f"  \\draw[{flow_style}] ({src}.south) |- ({tgt}.{ta}){lbl_node};")
        elif dy > 0.3 or src == tgt:
            # Orthogonal upward feedback / self-loop
            side = "west" if sx <= canvas_width_cm / 2.0 else "east"
            step = "-1.2cm" if side == "west" else "1.2cm"
            tikz_edges.append(f"  \\draw[loop] ({src}.{side}) -- ++({step}, 0) |- ({tgt}.{side}){lbl_node};")
        else:
            sa, ta = ("east", "west") if dx >= 0 else ("west", "east")
            tikz_edges.append(f"  \\draw[{flow_style}] ({src}.{sa}) -- ({tgt}.{ta}){lbl_node};")

    nodes_str = "\n".join(tikz_nodes)
    edges_str = "\n".join(tikz_edges)

    return f"""\\documentclass[border=8pt]{{standalone}}
\\usepackage{{tikz}}
\\usetikzlibrary{{positioning, arrows.meta, shapes.geometric, shapes.misc}}

\\definecolor{{otblue}}{{HTML}}{{0072B2}}
\\definecolor{{otorange}}{{HTML}}{{E69F00}}
\\definecolor{{otteal}}{{HTML}}{{009E73}}
\\definecolor{{otpurple}}{{HTML}}{{CC79A7}}
\\definecolor{{otgray}}{{HTML}}{{5A5A5A}}

\\begin{{document}}
\\begin{{tikzpicture}}[
    >={{Stealth[length=2.4mm]}},
    base/.style={{
      line width=0.7pt, align=center, font=\\sffamily\\small,
      text width=3.4cm, minimum width=2.2cm, minimum height=0.85cm, inner sep=4pt,
    }},
    terminal/.style={{base, shape=rounded rectangle, draw=otteal!70!black, fill=otteal!16}},
    circle/.style={{base, shape=circle, minimum width=1.0cm, minimum height=1.0cm, inner sep=2pt, draw=otteal!70!black, fill=otteal!16}},
    process/.style={{base, rounded corners=3pt, draw=otblue!70!black, fill=otblue!16}},
    io/.style={{base, shape=trapezium, trapezium left angle=70, trapezium right angle=110,
      draw=otblue!70!black, fill=otblue!16, inner sep=4pt}},
    decision/.style={{base, shape=diamond, aspect=2.0, inner sep=1pt,
      draw=otorange!80!black, fill=otorange!20, minimum width=2.4cm}},
    flow/.style={{draw=otgray!75, line width=0.9pt, ->}},
    loop/.style={{draw=otpurple!85!black, line width=1.0pt, ->}},
    elabel/.style={{font=\\sffamily\\footnotesize, text=otgray}},
  ]

{nodes_str}

{edges_str}

\\end{{tikzpicture}}
\\end{{document}}
"""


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

    if struct.diagram_type == "block_diagram":
        return build_block_diagram_tikz(struct)

    pos_xs = [float(n.approx_position.x) for n in struct.nodes if n.approx_position]
    if len(_cluster_1d_fc(pos_xs, tolerance=90.0)) >= 3:
        return build_multi_column_flowchart_tikz(struct)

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
    left_side_candidates = []
    right_side_candidates = []

    for n in struct.nodes:
        nid = str(n.id)
        if n.approx_position and (n.approx_position.x - x_base > 100):
            right_side_candidates.append(nid)
        elif n.approx_position and (x_base - n.approx_position.x > 100):
            left_side_candidates.append(nid)
        else:
            spine_candidates.append(nid)

    # Sort spine nodes along vertical flow by Y coordinate
    spine = sorted(
        spine_candidates,
        key=lambda nid: (nodes_by_id[nid].approx_position.y if nodes_by_id[nid].approx_position else 0.0)
    )

    # Sort side nodes by Y coordinate
    left_side_nodes = sorted(
        left_side_candidates,
        key=lambda nid: (nodes_by_id[nid].approx_position.y if nodes_by_id[nid].approx_position else 0.0)
    )
    right_side_nodes = sorted(
        right_side_candidates,
        key=lambda nid: (nodes_by_id[nid].approx_position.y if nodes_by_id[nid].approx_position else 0.0)
    )
    left_side_set = set(left_side_nodes)
    right_side_set = set(right_side_nodes)

    # 2. Dynamic Node Definitions
    tikz_nodes = []
    for i, nid in enumerate(spine):
        n = nodes_by_id[nid]
        style = get_shape_style(n.type)
        label = escape_latex_text(n.label)
        pos = "" if i == 0 else f", below={vertical_sep}cm of {spine[i-1]}"
        tikz_nodes.append(f"  \\node[{style}{pos}] ({nid}) {{{label}}};")

    for direction, group in (("left", left_side_nodes), ("right", right_side_nodes)):
        placed_side_parents = {}
        for nid in group:
            n = nodes_by_id[nid]
            style = get_shape_style(n.type)
            label = escape_latex_text(n.label)
            parents = adj_in.get(nid, [])
            parent_id = parents[0] if parents else spine[-1]

            if parent_id in placed_side_parents:
                prev_side_id = placed_side_parents[parent_id]
                tikz_nodes.append(f"  \\node[{style}, below={vertical_sep}cm of {prev_side_id}] ({nid}) {{{label}}};")
            else:
                tikz_nodes.append(f"  \\node[{style}, {direction}={horizontal_sep}cm of {parent_id}] ({nid}) {{{label}}};")
            placed_side_parents[parent_id] = nid

    # 3. Dynamic Edge Wiring & Feedback Loop Routing
    spine_index = {nid: i for i, nid in enumerate(spine)}
    tikz_edges = []

    for e in struct.edges:
        src = str(e.from_id)
        tgt = str(e.to_id)
        is_bidir = bool(getattr(e, "bidirectional", False))
        flow_style = "flow, <->" if is_bidir else "flow"
        loop_style = "loop, <->" if is_bidir else "loop"
        lbl_str = f" node[midway, above, elabel] {{{escape_latex_text(e.label)}}}" if e.label else ""
        
        if src in spine_index and tgt in spine_index:
            s_idx = spine_index[src]
            t_idx = spine_index[tgt]
            
            if t_idx == s_idx + 1:
                # Direct sequential downward flow
                f_lbl = f" node[midway, right, elabel] {{{escape_latex_text(e.label)}}}" if e.label else ""
                tikz_edges.append(f"  \\draw[{flow_style}] ({src}) -- ({tgt}){f_lbl};")
            elif t_idx > s_idx + 1:
                # Forward bypass jumping past intermediate nodes (route around right side)
                bp_lbl = f" node[pos=0.15, above, elabel] {{{escape_latex_text(e.label)}}}" if e.label else ""
                tikz_edges.append(f"  \\draw[{flow_style}] ({src}.east) -- ++(1.8cm, 0) |- ({tgt}.north){bp_lbl};")
            else:
                # Feedback loop / self-loop jumping upward (route around left side)
                lp_lbl = f" node[pos=0.15, above, elabel] {{{escape_latex_text(e.label)}}}" if e.label else ""
                tikz_edges.append(f"  \\draw[{loop_style}] ({src}.west) -- ++(-1.2cm, 0) |- ({tgt}.west){lp_lbl};")
                
        elif src in spine and tgt in left_side_set:
            # Spine branching to left side node
            tikz_edges.append(f"  \\draw[{flow_style}] ({src}.west) -- ({tgt}.east){lbl_str};")

        elif src in spine and tgt in right_side_set:
            # Spine branching to right side node
            tikz_edges.append(f"  \\draw[{flow_style}] ({src}.east) -- ({tgt}.west){lbl_str};")

        elif src in left_side_set and tgt in spine_index:
            # Left side node reconnecting to spine
            s_parent = adj_in.get(src, [spine[-1]])[0]
            p_idx = spine_index.get(s_parent, len(spine))
            t_idx = spine_index[tgt]
            if t_idx <= p_idx:
                tikz_edges.append(f"  \\draw[{loop_style}] ({src}.north) |- ({tgt}.west){lbl_str};")
            else:
                tikz_edges.append(f"  \\draw[{flow_style}] ({src}.south) |- ({tgt}.west){lbl_str};")

        elif src in right_side_set and tgt in spine_index:
            # Right side node reconnecting to spine
            s_parent = adj_in.get(src, [spine[-1]])[0]
            p_idx = spine_index.get(s_parent, len(spine))
            t_idx = spine_index[tgt]
            if t_idx <= p_idx:
                tikz_edges.append(f"  \\draw[{loop_style}] ({src}.north) |- ({tgt}.east){lbl_str};")
            else:
                tikz_edges.append(f"  \\draw[{flow_style}] ({src}.south) |- ({tgt}.east){lbl_str};")
                
        else:
            flow_lbl = f" node[midway, right, elabel] {{{escape_latex_text(e.label)}}}" if e.label else ""
            tikz_edges.append(f"  \\draw[{flow_style}] ({src}) -- ({tgt}){flow_lbl};")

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
    circle/.style={{base, shape=circle, minimum width=1.0cm, minimum height=1.0cm, inner sep=2pt, draw=otteal!70!black, fill=otteal!16}},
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


def build_faithful_tikz_from_structure(
    struct: DiagramStructure,
    canvas_width_cm: float = 14.0,
    canvas_height_cm: float = 10.0,
) -> str:
    """
    Generate standalone TikZ faithfully using the user's exact coordinates & sizes
    from the visual editor (without re-laying out nodes).
    """
    if not struct.nodes:
        return "% Empty diagram structure"

    nodes_by_id = {str(n.id): n for n in struct.nodes}
    is_block = struct.diagram_type == "block_diagram"
    node_coords_cm: dict[str, tuple[float, float]] = {}
    tikz_nodes = []

    for n in struct.nodes:
        nid = str(n.id)
        if n.bbox is not None:
            bx, by, bw, bh = n.bbox.x, n.bbox.y, n.bbox.w, n.bbox.h
        else:
            px = float(n.approx_position.x) if n.approx_position else 500.0
            py = float(n.approx_position.y) if n.approx_position else 500.0
            bx = max(0.0, min(1.0, px / 1000.0 if px > 1.5 else px))
            by = max(0.0, min(1.0, py / 1000.0 if py > 1.5 else py))
            bw, bh = (0.06, 0.06) if n.size_class == "small" else (0.14, 0.09)

        x_cm = _snap_pos_cm(bx * canvas_width_cm)
        y_cm = _snap_pos_cm((1.0 - by) * canvas_height_cm)
        w_cm = _snap_dim_cm(bw * canvas_width_cm, 0.6, 4.5)
        h_cm = _snap_dim_cm(bh * canvas_height_cm, 0.6, 4.5)
        node_coords_cm[nid] = (x_cm, y_cm)

        style = get_shape_style(n.type)
        if is_block and style == "process":
            style = "operator" if n.size_class == "small" else "block"
        label = format_block_diagram_label(n.label) if is_block else escape_latex_text(n.label)
        size_opts = "" if style in ("text", "circle") else f", minimum width={w_cm}cm, minimum height={h_cm}cm"
        tikz_nodes.append(
            f"  \\node[{style}{size_opts}] ({nid}) at ({x_cm}cm, {y_cm}cm) {{{label}}};"
        )

    tikz_edges = []
    consumed_rev = set()
    edge_pairs = {(str(e.from_id), str(e.to_id)): (e.label or "") for e in struct.edges}

    for e in struct.edges:
        src = str(e.from_id)
        tgt = str(e.to_id)
        if src not in node_coords_cm or tgt not in node_coords_cm:
            continue
        if (src, tgt) in consumed_rev:
            continue

        is_bidir = bool(getattr(e, "bidirectional", False))
        lbl_clean = (e.label or "").strip()
        rev_lbl = edge_pairs.get((tgt, src), "").strip()
        if not is_bidir and src != tgt and (tgt, src) in edge_pairs and (not lbl_clean or not rev_lbl or lbl_clean == rev_lbl):
            is_bidir = True
            consumed_rev.add((tgt, src))

        edge_style = "flow, <->" if is_bidir else "flow"
        sx, sy = node_coords_cm[src]
        tx, ty = node_coords_cm[tgt]
        dx, dy = tx - sx, ty - sy
        lbl_fmt = format_block_diagram_label(lbl_clean) if is_block else escape_latex_text(lbl_clean)
        lbl_node = f" node[midway, above, elabel] {{{lbl_fmt}}}" if lbl_clean else ""

        if src == tgt:
            tikz_edges.append(f"  \\draw[{edge_style}] ({src}.east) -- ++(0.9cm, 0) |- ({tgt}.north){lbl_node};")
        elif abs(dy) <= 0.15 and abs(dx) >= 0.15:
            sa, ta = ("east", "west") if dx >= 0 else ("west", "east")
            tikz_edges.append(f"  \\draw[{edge_style}] ({src}.{sa}) -- ({tgt}.{ta}){lbl_node};")
        elif abs(dx) <= 0.15 and abs(dy) >= 0.15:
            sa, ta = ("north", "south") if dy >= 0 else ("south", "north")
            lbl_v = f" node[midway, right, elabel] {{{lbl_fmt}}}" if lbl_clean else ""
            tikz_edges.append(f"  \\draw[{edge_style}] ({src}.{sa}) -- ({tgt}.{ta}){lbl_v};")
        elif abs(dx) >= abs(dy):
            sa = "east" if dx >= 0 else "west"
            ta = "south" if dy >= 0 else "north"
            tikz_edges.append(f"  \\draw[{edge_style}] ({src}.{sa}) -| ({tgt}.{ta}){lbl_node};")
        else:
            sa = "north" if dy >= 0 else "south"
            ta = "west" if dx >= 0 else "east"
            tikz_edges.append(f"  \\draw[{edge_style}] ({src}.{sa}) |- ({tgt}.{ta}){lbl_node};")

    nodes_str = "\n".join(tikz_nodes)
    edges_str = "\n".join(tikz_edges)

    return f"""\\documentclass[border=8pt]{{standalone}}
\\usepackage{{tikz}}
\\usetikzlibrary{{positioning, arrows.meta, shapes.geometric, shapes.misc}}

\\definecolor{{otblue}}{{HTML}}{{0072B2}}
\\definecolor{{otorange}}{{HTML}}{{E69F00}}
\\definecolor{{otteal}}{{HTML}}{{009E73}}
\\definecolor{{otpurple}}{{HTML}}{{CC79A7}}
\\definecolor{{otgray}}{{HTML}}{{5A5A5A}}

\\begin{{document}}
\\begin{{tikzpicture}}[
    >={{Stealth[length=2.4mm]}},
    base/.style={{
      line width=0.7pt, align=center, font=\\sffamily\\small,
    }},
    terminal/.style={{base, shape=rounded rectangle, draw=otteal!70!black, fill=otteal!16}},
    circle/.style={{base, shape=circle, minimum width=1.0cm, minimum height=1.0cm, inner sep=2pt, draw=otteal!70!black, fill=otteal!16}},
    process/.style={{base, rounded corners=3pt, draw=otblue!70!black, fill=otblue!16}},
    io/.style={{base, shape=trapezium, trapezium left angle=70, trapezium right angle=110,
      draw=otblue!70!black, fill=otblue!16, inner sep=4pt}},
    decision/.style={{base, shape=diamond, aspect=2.0, inner sep=1pt,
      draw=otorange!80!black, fill=otorange!20}},
    block/.style={{base, rounded corners=3pt, draw=otgray!80, fill=otgray!6}},
    operator/.style={{base, rounded corners=2pt, draw=otgray!80, fill=otgray!12, font=\\sffamily\\scriptsize, inner sep=3pt}},
    text/.style={{base, draw=none, fill=none, font=\\sffamily\\small}},
    flow/.style={{draw=otgray!75, line width=0.9pt, ->}},
    elabel/.style={{font=\\sffamily\\footnotesize, text=otgray}},
  ]

{nodes_str}

{edges_str}

\\end{{tikzpicture}}
\\end{{document}}
"""


def autolayout_diagram_structure(struct: DiagramStructure) -> DiagramStructure:
    """
    Recompute tidy layered coordinates (top-to-bottom BFS) for all nodes in a DiagramStructure
    while preserving node IDs, types, labels, sizes, and edges.
    """
    if not struct.nodes:
        return struct

    from collections import deque

    adj: dict[str, list[str]] = {n.id: [] for n in struct.nodes}
    indeg: dict[str, int] = {n.id: 0 for n in struct.nodes}
    for e in struct.edges:
        if e.from_id in adj and e.to_id in indeg and e.from_id != e.to_id:
            adj[e.from_id].append(e.to_id)
            indeg[e.to_id] += 1

    roots = [n.id for n in struct.nodes if indeg[n.id] == 0]
    if not roots:
        roots = [struct.nodes[0].id]

    level: dict[str, int] = {}
    q = deque()
    for r in roots:
        level[r] = 0
        q.append(r)

    while q:
        u = q.popleft()
        for v in adj[u]:
            if v not in level:
                level[v] = level[u] + 1
                q.append(v)

    # Assign any unreachable cycle components
    max_lvl = max(level.values(), default=0)
    for n in struct.nodes:
        if n.id not in level:
            max_lvl += 1
            level[n.id] = max_lvl

    rows: dict[int, list[Any]] = {}
    for n in struct.nodes:
        rows.setdefault(level[n.id], []).append(n)

    num_rows = max(1, len(rows))
    sorted_levels = sorted(rows.keys())

    updated_nodes = []
    for row_idx, lvl in enumerate(sorted_levels):
        row_nodes = sorted(
            rows[lvl],
            key=lambda node: float(node.approx_position.x) if node.approx_position else 500.0,
        )
        cy = 0.5 if num_rows == 1 else (0.12 + (row_idx / max(1, num_rows - 1)) * 0.76)
        cols = len(row_nodes)
        for col_idx, node in enumerate(row_nodes):
            cx = 0.5 if cols == 1 else (0.18 + (col_idx / max(1, cols - 1)) * 0.64)
            bw = node.bbox.w if node.bbox else (0.06 if node.size_class == "small" else 0.14)
            bh = node.bbox.h if node.bbox else (0.06 if node.size_class == "small" else 0.08)
            copy_n = node.model_copy(deep=True)
            copy_n.approx_position = {"x": round(cx * 1000.0, 1), "y": round(cy * 1000.0, 1)}
            copy_n.bbox = {"x": round(cx, 4), "y": round(cy, 4), "w": bw, "h": bh}
            updated_nodes.append(copy_n)

    return DiagramStructure.model_validate({
        "diagram_type": struct.diagram_type,
        "nodes": [n.model_dump() for n in updated_nodes],
        "edges": [e.model_dump() for e in struct.edges],
    })
