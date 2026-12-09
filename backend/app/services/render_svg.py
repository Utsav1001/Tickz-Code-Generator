import os
import shutil
import subprocess
import json
import re
import html
import math
import textwrap
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple

from ..config import settings
from ..schemas.structure import DiagramStructure
from .math_expr import evaluate_math_expression


def _cluster_coords_1d(values: List[float], tolerance: float) -> List[float]:
    """Group nearby 1D coordinates into sorted cluster centers."""
    if not values:
        return []
    sorted_vals = sorted(values)
    clusters = [[sorted_vals[0]]]
    for v in sorted_vals[1:]:
        if v - clusters[-1][-1] <= tolerance:
            clusters[-1].append(v)
        else:
            clusters.append([v])
    return [sum(c) / len(c) for c in clusters]


def _nearest_cluster_idx(val: float, centers: List[float]) -> int:
    return min(range(len(centers)), key=lambda i: abs(centers[i] - val))


def _resolve_bidirectional_edges(edges: List[Any]) -> List[Tuple[str, str, Optional[str], bool]]:
    """
    Normalize edges into (from_id, to_id, label, bidirectional) tuples.
    Preserves explicit bidirectional=True and merges opposing (A->B, B->A) pairs with matching/empty labels.
    """
    pair_map: Dict[Tuple[str, str], List[Optional[str]]] = {}
    for e in edges:
        src, tgt = str(e.from_id), str(e.to_id)
        pair_map.setdefault((src, tgt), []).append((e.label or "").strip() or None)

    resolved = []
    consumed_reverse = set()
    for e in edges:
        src, tgt = str(e.from_id), str(e.to_id)
        lbl = (e.label or "").strip() or None
        if (src, tgt) in consumed_reverse:
            continue
        is_bidir = bool(getattr(e, "bidirectional", False))
        rev_labels = pair_map.get((tgt, src), [])
        if not is_bidir and rev_labels and (lbl in rev_labels or lbl is None and None in rev_labels):
            is_bidir = True
            consumed_reverse.add((tgt, src))
        resolved.append((src, tgt, lbl, is_bidir))
    return resolved


def _render_2d_block_diagram_svg(struct: DiagramStructure) -> str:
    """
    Render a multi-column 2D block diagram preserving approx_position spatial rows/columns,
    with wrapped multi-line labels, dynamic box sizes, and orthogonal port-to-port routing.
    """
    nodes_by_id = {str(n.id): n for n in struct.nodes}
    has_all_bboxes = all(getattr(n, "bbox", None) is not None for n in struct.nodes)
    box_info: Dict[str, Dict[str, Any]] = {}

    def _clean_svg_block_label(raw_lbl: str) -> List[str]:
        s = raw_lbl.replace("\top", r"\top").replace("\times", r"\times").replace("$", "").strip()
        if s == "cdot":
            s = "·"
        s = s.replace(r"\cdot", "·").replace(r"\top", "ᵀ").replace("^ᵀ", "ᵀ").replace("^T", "ᵀ").replace(r"\oplus", "⊕")
        s = s.replace(r"\\", "")
        wrapped = []
        for para in s.splitlines():
            wrapped.extend(textwrap.wrap(para.strip(), width=20) or [""])
        return [html.escape(l) for l in (wrapped or [s])]

    if has_all_bboxes:
        total_w = 1180 if len(struct.nodes) >= 12 else 980
        total_h = 720 if len(struct.nodes) >= 12 else 680
        pad = 40
        usable_w = total_w - 2 * pad
        usable_h = total_h - 2 * pad
        y_vals = sorted([n.bbox.y for n in struct.nodes])
        y_rows = _cluster_coords_1d(y_vals, tolerance=0.08)
        for n in struct.nodes:
            nid = str(n.id)
            b = n.bbox
            cx = pad + b.x * usable_w
            cy = pad + b.y * usable_h
            lines = _clean_svg_block_label((n.label or nid).strip())
            max_chars = max((len(l) for l in lines), default=1)
            min_text_w = (max_chars * 6.8 + 16.0) if n.size_class != "small" else 28.0
            min_text_h = (len(lines) * 14.5 + 14.0) if n.size_class != "small" else 28.0
            bw = max(min_text_w, min(280.0, b.w * usable_w))
            bh = max(min_text_h, min(280.0, b.h * usable_h))
            row = _nearest_cluster_idx(b.y, y_rows) if y_rows else 0
            box_info[nid] = {
                "node": n,
                "lines": lines,
                "bw": bw,
                "bh": bh,
                "cx": cx,
                "cy": cy,
                "row": row,
            }

        # Nudge any overlapping boxes apart cleanly
        nids = list(box_info.keys())
        for _ in range(3):
            for i in range(len(nids)):
                for j in range(i + 1, len(nids)):
                    a, b_box = box_info[nids[i]], box_info[nids[j]]
                    dx = b_box["cx"] - a["cx"]
                    dy = b_box["cy"] - a["cy"]
                    ox = (a["bw"] + b_box["bw"]) / 2.0 + 14.0 - abs(dx)
                    oy = (a["bh"] + b_box["bh"]) / 2.0 + 14.0 - abs(dy)
                    if ox > 0 and oy > 0:
                        if a["row"] != b_box["row"] and oy <= ox:
                            shift = oy / 2.0
                            if dy >= 0:
                                a["cy"] -= shift
                                b_box["cy"] += shift
                            else:
                                a["cy"] += shift
                                b_box["cy"] -= shift
                        else:
                            shift = ox / 2.0
                            if dx >= 0:
                                a["cx"] -= shift
                                b_box["cx"] += shift
                            else:
                                a["cx"] += shift
                                b_box["cx"] -= shift
                        total_w = max(total_w, int(max(a["cx"] + a["bw"], b_box["cx"] + b_box["bw"]) + pad))
                        total_h = max(total_h, int(max(a["cy"] + a["bh"], b_box["cy"] + b_box["bh"]) + pad))
    else:
        xs = [n.approx_position.x for n in struct.nodes if n.approx_position]
        ys = [n.approx_position.y for n in struct.nodes if n.approx_position]
        x_centers = _cluster_coords_1d(xs, tolerance=55.0)
        y_centers = _cluster_coords_1d(ys, tolerance=50.0)

        col_widths = {i: 130.0 for i in range(len(x_centers))}
        row_heights = {j: 50.0 for j in range(len(y_centers))}

        for n in struct.nodes:
            nid = str(n.id)
            raw_lbl = (n.label or nid).strip()
            wrapped = []
            for para in raw_lbl.splitlines():
                wrapped.extend(textwrap.wrap(para.strip(), width=18) or [""])
            if not wrapped:
                wrapped = [nid]
            max_chars = max(len(line) for line in wrapped)
            bw = max(126.0, min(210.0, max_chars * 7.6 + 24.0))
            bh = max(48.0, len(wrapped) * 16.0 + 18.0)

            col = _nearest_cluster_idx(n.approx_position.x, x_centers) if (n.approx_position and x_centers) else 0
            row = _nearest_cluster_idx(n.approx_position.y, y_centers) if (n.approx_position and y_centers) else 0

            col_widths[col] = max(col_widths.get(col, 130.0), bw)
            row_heights[row] = max(row_heights.get(row, 50.0), bh)
            box_info[nid] = {
                "node": n,
                "lines": [html.escape(l) for l in wrapped],
                "bw": bw,
                "bh": bh,
                "col": col,
                "row": row,
            }

        # Compute column X centers and row Y centers with generous gaps
        pad_x, pad_y = 40.0, 45.0
        col_gap, row_gap = 42.0, 68.0

        col_x = {}
        cur_x = pad_x
        for c_idx in range(len(x_centers)):
            w = col_widths[c_idx]
            col_x[c_idx] = cur_x + w / 2.0
            cur_x += w + col_gap

        row_y = {}
        cur_y = pad_y
        for r_idx in range(len(y_centers)):
            h = row_heights[r_idx]
            row_y[r_idx] = cur_y + h / 2.0
            cur_y += h + row_gap

        total_w = max(760, int(cur_x - col_gap + pad_x))
        total_h = max(460, int(cur_y - row_gap + pad_y))

        # Assign final box center coordinates & resolve same-cell collisions if any
        occupied = set()
        for nid, info in box_info.items():
            c, r = info["col"], info["row"]
            while (c, r) in occupied:
                c += 1
                if c not in col_x:
                    col_x[c] = col_x[c - 1] + 170.0
                    total_w = max(total_w, int(col_x[c] + 130))
            occupied.add((c, r))
            info["cx"] = col_x[c]
            info["cy"] = row_y[r]

    svg_defs = """  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#475569" />
    </marker>
    <filter id="shadow" x="-5%" y="-5%" width="110%" height="115%" filterUnits="userSpaceOnUse">
      <feDropShadow dx="0" dy="2" stdDeviation="2" flood-color="#0f172a" flood-opacity="0.06"/>
    </filter>
  </defs>"""

    edge_elements = []
    label_elements = []
    placed_label_boxes: List[Tuple[float, float, float, float]] = []
    for src, tgt, edge_lbl, is_bidir in _resolve_bidirectional_edges(struct.edges):
        if src not in box_info or tgt not in box_info:
            continue
        s = box_info[src]
        t = box_info[tgt]
        sx, sy, sw, sh = s["cx"], s["cy"], s["bw"], s["bh"]
        tx, ty, tw, th = t["cx"], t["cy"], t["bw"], t["bh"]

        dx, dy = tx - sx, ty - sy
        if abs(dy) < 14.0 and abs(dx) >= 14.0:
            # Horizontal connection on same row
            if dx >= 0:
                x1, y1, x2, y2 = sx + sw / 2.0, sy, tx - tw / 2.0, ty
            else:
                x1, y1, x2, y2 = sx - sw / 2.0, sy, tx + tw / 2.0, ty
            path_d = f"M {x1:.1f} {y1:.1f} L {x2:.1f} {y2:.1f}"
            lx, ly = (x1 + x2) / 2.0, y1 - 8.0
        elif abs(dx) < 15.0 and abs(dy) >= 14.0:
            # Vertical connection in same column
            if dy >= 0:
                x1, y1, x2, y2 = sx, sy + sh / 2.0, tx, ty - th / 2.0
            else:
                x1, y1, x2, y2 = sx, sy - sh / 2.0, tx, ty + th / 2.0
            path_d = f"M {x1:.1f} {y1:.1f} L {x2:.1f} {y2:.1f}"
            lx, ly = x1, (y1 + y2) / 2.0
        elif abs(dx) >= abs(dy):
            # Horizontal-first orthogonal routing (-|): exit east/west, enter north/south
            x1 = sx + sw / 2.0 if dx >= 0 else sx - sw / 2.0
            y1 = sy
            x2 = tx
            y2 = ty - th / 2.0 if dy >= 0 else ty + th / 2.0
            path_d = f"M {x1:.1f} {y1:.1f} L {x2:.1f} {y1:.1f} L {x2:.1f} {y2:.1f}"
            lx, ly = (x1 + x2) / 2.0, y1 - 8.0
        else:
            # Vertical-first orthogonal routing (|-): exit north/south, enter east/west
            x1 = sx
            y1 = sy + sh / 2.0 if dy >= 0 else sy - sh / 2.0
            x2 = tx - tw / 2.0 if dx >= 0 else tx + tw / 2.0
            y2 = ty
            path_d = f"M {x1:.1f} {y1:.1f} L {x1:.1f} {y2:.1f} L {x2:.1f} {y2:.1f}"
            lx, ly = (x1 + x2) / 2.0, y2 - 8.0

        marker_start_attr = ' marker-start="url(#arrow)"' if is_bidir else ''
        edge_elements.append(
            f'  <path d="{path_d}" fill="none" stroke="#475569" stroke-width="1.8"{marker_start_attr} marker-end="url(#arrow)" />'
        )
        if edge_lbl:
            lbl = html.escape(edge_lbl)
            pill_w = max(36, len(lbl) * 6.5 + 10)
            # Nudge edge label away from any node box or previously placed label
            for _ in range(6):
                hit_node = any(
                    abs(lx - b["cx"]) < (pill_w + b["bw"]) / 2.0 + 2.0
                    and abs(ly - b["cy"]) < (15.0 + b["bh"]) / 2.0 + 2.0
                    for b in box_info.values()
                )
                hit_lbl = any(
                    abs(lx - px) < (pill_w + pw) / 2.0 + 2.0 and abs(ly - py) < 16.0
                    for px, py, pw, _ in placed_label_boxes
                )
                if not hit_node and not hit_lbl:
                    break
                ly -= 16.0
            placed_label_boxes.append((lx, ly, pill_w, 15.0))
            label_elements.append(
                f'  <rect x="{lx - pill_w/2:.1f}" y="{ly - 10:.1f}" width="{pill_w:.1f}" height="15" rx="3" fill="#ffffff" fill-opacity="0.92" />'
            )
            label_elements.append(
                f'  <text x="{lx:.1f}" y="{ly + 1:.1f}" text-anchor="middle" font-size="10.5" font-weight="600" fill="#334155">{lbl}</text>'
            )

    node_elements = []
    row_colors = [
        ("#e6f1f8", "#0072B2"),
        ("#fdf5e6", "#E69F00"),
        ("#e8f6f2", "#009E73"),
        ("#f8edf4", "#CC79A7"),
    ]
    for nid, info in box_info.items():
        x, y, bw, bh = info["cx"], info["cy"], info["bw"], info["bh"]
        lines = info["lines"]
        is_small = getattr(info["node"], "size_class", None) == "small"
        fill_col = "#f1f5f9" if is_small else "#f8fafc"
        stroke_col = "#475569"

        if len(lines) == 1:
            text_svg = f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle" font-size="11.5" font-weight="600" fill="#0f172a">{lines[0]}</text>'
        else:
            start_y = y - (len(lines) - 1) * 7.5 + 4.0
            tspans = "\n".join(
                f'    <tspan x="{x:.1f}" dy="{15 if i > 0 else 0}">{line}</tspan>'
                for i, line in enumerate(lines)
            )
            text_svg = f'<text x="{x:.1f}" y="{start_y:.1f}" text-anchor="middle" font-size="11" font-weight="600" fill="#0f172a">\n{tspans}\n  </text>'

        node_elements.append(
            f'  <rect x="{x - bw/2:.1f}" y="{y - bh/2:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="6" ry="6" fill="{fill_col}" stroke="{stroke_col}" stroke-width="1.8" filter="url(#shadow)"/>\n'
            f'  {text_svg}'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_w} {total_h}" width="100%" height="100%" style="background:#ffffff; font-family:-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
{svg_defs}

  <!-- Edge Connections -->
{chr(10).join(edge_elements)}

  <!-- Graph Nodes -->
{chr(10).join(node_elements)}

  <!-- Edge Labels -->
{chr(10).join(label_elements)}
</svg>"""


def _render_multi_column_flowchart_svg(struct: DiagramStructure) -> str:
    """
    2D layered SVG renderer for multi-branch / multi-column flowcharts
    (e.g. 3-way decision fan-outs and cross-connected DAGs).
    """
    nodes_by_id = {str(n.id): n for n in struct.nodes}
    xs = [float(n.approx_position.x) for n in struct.nodes if n.approx_position]
    ys = [float(n.approx_position.y) for n in struct.nodes if n.approx_position]
    min_x, max_x = (min(xs), max(xs)) if xs else (0.0, 1000.0)
    min_y, max_y = (min(ys), max(ys)) if ys else (0.0, 1000.0)
    span_x = max(1.0, max_x - min_x)
    span_y = max(1.0, max_y - min_y)

    svg_w = 1040
    pad_x, pad_y = 145, 55
    usable_w = svg_w - 2 * pad_x

    # Wrap labels and compute per-node dimensions so text never overflows any box
    node_lines: dict[str, list[str]] = {}
    node_dims: dict[str, tuple[int, int]] = {}
    for n in struct.nodes:
        nid = str(n.id)
        wrapped: list[str] = []
        for para in (n.label or "").splitlines():
            p_clean = para.strip()
            if p_clean:
                wrapped.extend(textwrap.wrap(p_clean, width=26) or [p_clean])
        if not wrapped:
            wrapped = [""]
        escaped = [html.escape(l) for l in wrapped]
        max_chars = max((len(l) for l in wrapped), default=1)
        nbw = max(145, min(260, int(max_chars * 6.8 + 28)))
        nbh = max(44, len(escaped) * 15 + 18)
        node_lines[nid] = escaped
        node_dims[nid] = (nbw, nbh)

    # Group into Y rows and space rows dynamically by each row's tallest box
    raw_ys = [
        ((float(n.approx_position.y) - min_y) / span_y) * 600.0 if n.approx_position else 300.0
        for n in struct.nodes
    ]
    y_rows = _cluster_coords_1d(raw_ys, tolerance=45.0)
    row_nodes: dict[int, list[str]] = {i: [] for i in range(len(y_rows))}
    coords: dict[str, tuple[int, int]] = {}
    node_row: dict[str, int] = {}

    for n in struct.nodes:
        nid = str(n.id)
        ny_val = ((float(n.approx_position.y) - min_y) / span_y) * 600.0 if n.approx_position else 300.0
        r_idx = _nearest_cluster_idx(ny_val, y_rows) if y_rows else 0
        node_row[nid] = r_idx
        row_nodes.setdefault(r_idx, []).append(nid)

    row_y_px: dict[int, int] = {}
    cur_y = float(pad_y)
    for r_idx in sorted(row_nodes.keys()):
        r_nids = row_nodes[r_idx]
        max_h = max((node_dims[nid][1] for nid in r_nids), default=44)
        row_y_px[r_idx] = int(round(cur_y + max_h / 2.0))
        cur_y += max_h + 46.0

    svg_h = max(680, int(round(cur_y + pad_y - 20)))

    raw_xs = [
        pad_x + ((float(n.approx_position.x) - min_x) / span_x) * usable_w if n.approx_position else svg_w / 2.0
        for n in struct.nodes
    ]
    x_cols = _cluster_coords_1d(raw_xs, tolerance=65.0)

    for n in struct.nodes:
        nid = str(n.id)
        nx = (float(n.approx_position.x) - min_x) / span_x if n.approx_position else 0.5
        x_raw = pad_x + nx * usable_w
        x_px = int(round(min(x_cols, key=lambda c: abs(c - x_raw)))) if x_cols else int(round(x_raw))
        coords[nid] = (x_px, row_y_px[node_row[nid]])

    # Nudge horizontally within each row if widened boxes overlap
    for r_nids in row_nodes.values():
        r_sorted = sorted(r_nids, key=lambda nid: coords[nid][0])
        for i in range(1, len(r_sorted)):
            prev_id, cur_id = r_sorted[i - 1], r_sorted[i]
            px, py = coords[prev_id]
            cx, cy = coords[cur_id]
            min_sep = (node_dims[prev_id][0] + node_dims[cur_id][0]) // 2 + 24
            if cx - px < min_sep:
                cx = px + min_sep
                coords[cur_id] = (cx, cy)
                svg_w = max(svg_w, cx + node_dims[cur_id][0] // 2 + 40)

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

    edge_elements = []
    for e in struct.edges:
        src, tgt = str(e.from_id), str(e.to_id)
        if src not in coords or tgt not in coords:
            continue
        sx, sy = coords[src]
        tx, ty = coords[tgt]
        s_bw, s_bh = node_dims[src]
        t_bw, t_bh = node_dims[tgt]
        s_type = (nodes_by_id[src].type or "process").lower()
        t_type = (nodes_by_id[tgt].type or "process").lower()
        s_hw = 76 if s_type in ("decision", "condition", "diamond", "rhombus") else (22 if s_type in ("circle", "disc", "dot") else s_bw // 2)
        s_hh = 40 if s_type in ("decision", "condition", "diamond", "rhombus") else (22 if s_type in ("circle", "disc", "dot") else s_bh // 2)
        t_hw = 76 if t_type in ("decision", "condition", "diamond", "rhombus") else (22 if t_type in ("circle", "disc", "dot") else t_bw // 2)
        t_hh = 40 if t_type in ("decision", "condition", "diamond", "rhombus") else (22 if t_type in ("circle", "disc", "dot") else t_bh // 2)
        lbl = html.escape((e.label or "").strip())

        if ty > sy + 20 and abs(tx - sx) <= 14:
            # Straight vertical flow
            x1, y1 = sx, sy + s_hh
            x2, y2 = tx, ty - t_hh
            edge_elements.append(
                f'  <line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#5A5A5A" stroke-width="1.8" marker-end="url(#arrow)" />'
            )
            mx, my = (x1 + x2) // 2, (y1 + y2) // 2
        elif ty > sy + 20:
            # Orthogonal branching / merging (-| for decision fan-out, |- for merge)
            if s_type in ("decision", "condition", "diamond", "rhombus"):
                x1 = sx + s_hw if tx >= sx else sx - s_hw
                y1 = sy
                x2, y2 = tx, ty - t_hh
                path_d = f"M {x1} {y1} L {x2} {y1} L {x2} {y2}"
                mx, my = (x1 + x2) // 2, y1 - 8
            else:
                x1, y1 = sx, sy + s_hh
                x2 = tx - t_hw if tx >= sx else tx + t_hw
                y2 = ty
                path_d = f"M {x1} {y1} L {x1} {y2} L {x2} {y2}"
                mx, my = (x1 + x2) // 2, y2 - 8
            edge_elements.append(
                f'  <path d="{path_d}" fill="none" stroke="#5A5A5A" stroke-width="1.8" marker-end="url(#arrow)" />'
            )
        elif ty < sy - 20 or src == tgt:
            # Orthogonal upward feedback / self-loop around outer gutter
            go_left = sx <= svg_w / 2
            if go_left:
                gutter_x = min(sx - s_hw, tx - t_hw) - 36
                x1, y1 = sx - s_hw, sy
                x2, y2 = tx - t_hw, ty
            else:
                gutter_x = max(sx + s_hw, tx + t_hw) + 36
                x1, y1 = sx + s_hw, sy
                x2, y2 = tx + t_hw, ty
            path_d = f"M {x1} {y1} L {gutter_x} {y1} L {gutter_x} {y2} L {x2} {y2}"
            edge_elements.append(
                f'  <path d="{path_d}" fill="none" stroke="#CC79A7" stroke-width="1.8" marker-end="url(#loop-arrow)" />'
            )
            mx, my = gutter_x, (y1 + y2) // 2
        else:
            # Horizontal
            if tx >= sx:
                x1, y1, x2, y2 = sx + s_hw, sy, tx - t_hw, ty
            else:
                x1, y1, x2, y2 = sx - s_hw, sy, tx + t_hw, ty
            edge_elements.append(
                f'  <line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#5A5A5A" stroke-width="1.8" marker-end="url(#arrow)" />'
            )
            mx, my = (x1 + x2) // 2, (y1 + y2) // 2 - 8

        if lbl:
            lw = max(36, len(lbl) * 7 + 12)
            edge_elements.append(
                f'  <rect x="{mx - lw//2}" y="{my - 10}" width="{lw}" height="18" rx="4" fill="#ffffff" fill-opacity="0.92" />'
            )
            edge_elements.append(
                f'  <text x="{mx}" y="{my + 3}" text-anchor="middle" font-size="11" fill="#475569" font-weight="600">{lbl}</text>'
            )

    node_elements = []
    for nid, (x, y) in coords.items():
        n = nodes_by_id[nid]
        ntype = (n.type or "process").lower()
        bw, bh = node_dims[nid]
        lines = node_lines[nid]
        if len(lines) == 1:
            text_svg = f'<text x="{x}" y="{y + 4}" text-anchor="middle" font-size="12" font-weight="500">{lines[0]}</text>'
        else:
            start_y = y - (len(lines) - 1) * 7.5 + 4
            tspans = "\n".join(f'    <tspan x="{x}" dy="{15 if i > 0 else 0}">{line}</tspan>' for i, line in enumerate(lines))
            text_svg = f'<text x="{x}" y="{start_y:.1f}" text-anchor="middle" font-size="11" font-weight="500">\n{tspans}\n  </text>'

        if ntype in ["start", "end", "terminal"]:
            node_elements.append(
                f'  <rect x="{x - bw//2}" y="{y - bh//2}" width="{bw}" height="{bh}" rx="20" ry="20" fill="#e8f6f2" stroke="#009E73" stroke-width="1.8" filter="url(#shadow)"/>\n  {text_svg}'
            )
        elif ntype in ["circle", "disc", "dot"]:
            r = 22
            node_elements.append(
                f'  <circle cx="{x}" cy="{y}" r="{r}" fill="#e8f6f2" stroke="#009E73" stroke-width="1.8" filter="url(#shadow)"/>\n  {text_svg}'
            )
        elif ntype in ["decision", "condition", "diamond", "rhombus"]:
            dw, dh = 76, 40
            pts = f"{x},{y - dh} {x + dw},{y} {x},{y + dh} {x - dw},{y}"
            node_elements.append(
                f'  <polygon points="{pts}" fill="#fdf5e6" stroke="#E69F00" stroke-width="2" filter="url(#shadow)"/>\n  {text_svg}'
            )
        elif ntype in ["io", "input", "output", "parallelogram"]:
            slant = 12
            pts = f"{x - bw//2 + slant},{y - bh//2} {x + bw//2 + slant},{y - bh//2} {x + bw//2 - slant},{y + bh//2} {x - bw//2 - slant},{y + bh//2}"
            node_elements.append(
                f'  <polygon points="{pts}" fill="#e6f1f8" stroke="#0072B2" stroke-width="1.8" filter="url(#shadow)"/>\n  {text_svg}'
            )
        else:
            node_elements.append(
                f'  <rect x="{x - bw//2}" y="{y - bh//2}" width="{bw}" height="{bh}" rx="6" ry="6" fill="#e6f1f8" stroke="#0072B2" stroke-width="1.8" filter="url(#shadow)"/>\n  {text_svg}'
            )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {svg_w} {svg_h}" width="100%" height="100%" style="background:#ffffff; font-family:-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
{svg_defs}

  <!-- Edge Connections -->
{chr(10).join(edge_elements)}

  <!-- Graph Nodes -->
{chr(10).join(node_elements)}
</svg>"""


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

    # Dispatch multi-column 2D diagrams
    pos_xs = [n.approx_position.x for n in struct.nodes if n.approx_position]
    if struct.diagram_type == "block_diagram" and len(_cluster_coords_1d(pos_xs, tolerance=55.0)) >= 3:
        return _render_2d_block_diagram_svg(struct)
    if struct.diagram_type != "block_diagram" and len(_cluster_coords_1d(pos_xs, tolerance=90.0)) >= 3:
        return _render_multi_column_flowchart_svg(struct)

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

    # 2. Layout coordinates calculation
    bw = 180
    bh = 50
    v_gap = 105
    cx = 340 if left_side_nodes else 240
    if left_side_nodes and right_side_nodes:
        width = max(width, 720)
    elif left_side_nodes:
        width = max(width, 580)

    coords = {}
    for i, nid in enumerate(spine):
        coords[nid] = (cx, 60 + i * v_gap)

    for x_side, group in ((cx - 230, left_side_nodes), (cx + 230, right_side_nodes)):
        placed_side_parents = {}
        for nid in group:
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

    def _half_extents(nid: str) -> Tuple[int, int]:
        nt = (nodes_by_id[nid].type or "process").lower()
        if nt in ["decision", "condition", "diamond", "rhombus"]:
            return 72, 38
        if nt in ["circle", "disc", "dot"]:
            r = max(22, min(bw, bh) // 2)
            return r, r
        return bw // 2, bh // 2

    for e in struct.edges:
        src = str(e.from_id)
        tgt = str(e.to_id)
        if src not in coords or tgt not in coords:
            continue

        sx, sy = coords[src]
        tx, ty = coords[tgt]
        s_hw, s_hh = _half_extents(src)
        t_hw, t_hh = _half_extents(tgt)
        lbl = html.escape(e.label or "")

        if src in spine_index and tgt in spine_index:
            s_idx = spine_index[src]
            t_idx = spine_index[tgt]
            
            if t_idx == s_idx + 1:
                # Direct sequential downward flow
                edge_elements.append(f'  <line x1="{sx}" y1="{sy + s_hh}" x2="{tx}" y2="{ty - t_hh}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />')
                if lbl:
                    edge_elements.append(f'  <text x="{sx + 14}" y="{(sy + ty)//2}" font-size="12" fill="#5A5A5A" font-weight="600">{lbl}</text>')
            elif t_idx > s_idx + 1:
                # Forward bypass jumping past intermediate nodes (route around right side)
                bx = max(sx + s_hw, tx + t_hw) + 55
                path_d = f"M {sx + s_hw} {sy} L {bx} {sy} L {bx} {ty} L {tx + t_hw} {ty}"
                edge_elements.append(f'  <path d="{path_d}" fill="none" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />')
                if lbl:
                    edge_elements.append(f'  <text x="{sx + s_hw + 15}" y="{sy - 8}" font-size="12" fill="#5A5A5A" font-weight="600">{lbl}</text>')
            else:
                # Feedback loop / self-loop jumping upward (route around left side)
                lx = min(sx - s_hw, tx - t_hw) - 45
                path_d = f"M {sx - s_hw} {sy} L {lx} {sy} L {lx} {ty} L {tx - t_hw} {ty}"
                edge_elements.append(f'  <path d="{path_d}" fill="none" stroke="#CC79A7" stroke-width="2" marker-end="url(#loop-arrow)" />')
                if lbl:
                    edge_elements.append(f'  <text x="{lx + 6}" y="{ty - 8}" font-size="12" fill="#7a2a5e" font-weight="600">{lbl}</text>')

        elif src in spine and tgt in left_side_set:
            # Lateral branch to left side node
            edge_elements.append(f'  <line x1="{sx - s_hw}" y1="{sy}" x2="{tx + t_hw}" y2="{ty}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />')
            if lbl:
                edge_elements.append(f'  <text x="{sx - s_hw - 28}" y="{sy - 8}" font-size="12" fill="#5A5A5A" font-weight="600">{lbl}</text>')

        elif src in spine and tgt in right_side_set:
            # Lateral branch to right side node
            edge_elements.append(f'  <line x1="{sx + s_hw}" y1="{sy}" x2="{tx - t_hw}" y2="{ty}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />')
            if lbl:
                edge_elements.append(f'  <text x="{sx + s_hw + 18}" y="{sy - 8}" font-size="12" fill="#5A5A5A" font-weight="600">{lbl}</text>')

        elif src in left_side_set and tgt in spine_index:
            # Left side node connecting back to spine
            s_parent = adj_in.get(src, [spine[-1]])[0]
            p_idx = spine_index.get(s_parent, len(spine))
            t_idx = spine_index[tgt]
            if t_idx <= p_idx:
                path_d = f"M {sx} {sy - s_hh} L {sx} {ty} L {tx - t_hw} {ty}"
                edge_elements.append(f'  <path d="{path_d}" fill="none" stroke="#CC79A7" stroke-width="2" marker-end="url(#loop-arrow)" />')
            else:
                path_d = f"M {sx} {sy + s_hh} L {sx} {ty} L {tx - t_hw} {ty}"
                edge_elements.append(f'  <path d="{path_d}" fill="none" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />')
            if lbl:
                edge_elements.append(f'  <text x="{sx + 10}" y="{ty - 8}" font-size="12" fill="#7a2a5e" font-weight="600">{lbl}</text>')

        elif src in right_side_set and tgt in spine_index:
            # Right side node connecting back to spine
            s_parent = adj_in.get(src, [spine[-1]])[0]
            p_idx = spine_index.get(s_parent, len(spine))
            t_idx = spine_index[tgt]
            if t_idx <= p_idx:
                path_d = f"M {sx} {sy - s_hh} L {sx} {ty} L {tx + t_hw} {ty}"
                edge_elements.append(f'  <path d="{path_d}" fill="none" stroke="#CC79A7" stroke-width="2" marker-end="url(#loop-arrow)" />')
            else:
                path_d = f"M {sx} {sy + s_hh} L {sx} {ty} L {tx + t_hw} {ty}"
                edge_elements.append(f'  <path d="{path_d}" fill="none" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />')
            if lbl:
                edge_elements.append(f'  <text x="{sx - 35}" y="{ty - 8}" font-size="12" fill="#7a2a5e" font-weight="600">{lbl}</text>')

        else:
            edge_elements.append(f'  <line x1="{sx}" y1="{sy + s_hh}" x2="{tx}" y2="{ty - t_hh}" stroke="#5A5A5A" stroke-width="2" marker-end="url(#arrow)" />')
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
        elif ntype in ["circle", "disc", "dot"]:
            r = max(22, min(bw, bh) // 2)
            node_elements.append(
                f'  <circle cx="{x}" cy="{y}" r="{r}" fill="#e8f6f2" stroke="#009E73" stroke-width="1.8" filter="url(#shadow)"/>\n'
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


def evaluate_curve_math(
    ctype: str,
    coeffs: Dict[str, float],
    x: float,
    expression: Optional[str] = None,
) -> Optional[float]:
    """Safely evaluate mathematical curve y = f(x) for all supported function types."""
    try:
        ctype = ctype.lower()
        if ctype == "expression" and expression:
            return evaluate_math_expression(expression, x)
        if ctype == "linear":
            m = coeffs.get("a", coeffs.get("m", coeffs.get("slope", 1.0)))
            b = coeffs.get("b", coeffs.get("c", coeffs.get("intercept", 0.0)))
            return m * x + b
        elif ctype == "polynomial":
            # Check for numeric degree keys
            deg_map = {}
            for k, v in coeffs.items():
                try:
                    deg_map[int(k)] = float(v)
                except ValueError:
                    pass
            if deg_map:
                return sum(c * (x ** d) for d, c in deg_map.items())
            a = coeffs.get("a", 1.0)
            b = coeffs.get("b", 0.0)
            c = coeffs.get("c", 0.0)
            d = coeffs.get("d", 0.0)
            return a * (x ** 3) + b * (x ** 2) + c * x + d if "d" in coeffs else a * (x ** 2) + b * x + c
        elif ctype in ["sin", "cos", "tan"]:
            a = coeffs.get("amplitude", coeffs.get("a", 1.0))
            b = coeffs.get("frequency", coeffs.get("b", 1.0))
            c = coeffs.get("phase", coeffs.get("c", 0.0))
            d = coeffs.get("offset", coeffs.get("d", 0.0))
            arg = b * x + c
            if ctype == "sin":
                return a * math.sin(arg) + d
            elif ctype == "cos":
                return a * math.cos(arg) + d
            else:
                cos_val = math.cos(arg)
                if abs(cos_val) < 1e-4:
                    return None
                val = a * math.tan(arg) + d
                return val if abs(val) < 50 else None
        elif ctype == "exp":
            a = coeffs.get("a", 1.0)
            b = coeffs.get("b", 1.0)
            c = coeffs.get("c", 0.0)
            clamped_arg = max(-40.0, min(30.0, b * x))
            return a * math.exp(clamped_arg) + c
        elif ctype == "log":
            a = coeffs.get("a", 1.0)
            b = coeffs.get("b", 1.0)
            c = coeffs.get("c", 0.0)
            arg = b * x
            if arg <= 0:
                return None
            return a * math.log(arg) + c
        elif ctype == "abs":
            a = coeffs.get("a", 1.0)
            b = coeffs.get("b", 1.0)
            c = coeffs.get("c", 0.0)
            d = coeffs.get("d", 0.0)
            return a * abs(b * x + c) + d
        return x
    except Exception:
        return None


def format_svg_math_text(text: str) -> str:
    """
    Format LaTeX math expressions, exponents (e.g. x^2 -> x²),
    and coordinate labels cleanly for SVG text display.
    """
    if not text:
        return ""
    s = text.strip()
    if s.startswith("$") and s.endswith("$"):
        s = s[1:-1].strip()

    # Handle annotated point text like "vertex (3, -12.5)" or "vertex = (3, -12.5)"
    m_annot = re.match(r"^([a-zA-Z\s]+?)\s*(=?\s*\([^\)]+\))$", s)
    if m_annot:
        desc = m_annot.group(1).strip()
        coords = m_annot.group(2).strip()
        return f"{desc} {coords}"

    # Unicode superscript dictionary for crisp math exponents in SVG
    superscript_map = {
        "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
        "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
        "+": "⁺", "-": "⁻", "=": "⁼", "(": "⁽", ")": "⁾",
        "n": "ⁿ", "i": "ⁱ", "x": "ˣ", "y": "ʸ"
    }

    def replace_power(match):
        power_chars = match.group(1)
        return "".join(superscript_map.get(ch, ch) for ch in power_chars)

    # Convert ^2, ^{2}, ^x, etc. into superscripts
    s = re.sub(r"\^{([^}]+)}", replace_power, s)
    s = re.sub(r"\^([0-9a-zA-Z\+\-]+)", replace_power, s)

    # Clean standard LaTeX commands
    s = re.sub(r"\\text\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\frac\{([^}]*)\}\{([^}]*)\}", r"\1/\2", s)
    s = s.replace(r"\pi", "π").replace(r"\theta", "θ").replace(r"\alpha", "α").replace(r"\beta", "β").replace(r"\infty", "∞")
    s = s.replace(r"\sin", "sin").replace(r"\cos", "cos").replace(r"\tan", "tan")
    s = s.replace(r"\exp", "exp").replace(r"\ln", "ln").replace(r"\log", "log")
    s = s.replace(r"\cdot", "·").replace(r"\times", "×")
    s = s.replace(r"\\", "")
    s = s.replace("~", " ")
    return html.escape(s)


def generate_vector_svg_from_plot_spec(spec: Any, width: int = 680, height: int = 460) -> str:
    """
    Generate a high-fidelity vector SVG programmatically from any PlotSpec.
    Features:
      - Title placed strictly above the plot area (never overlapping y-axis label)
      - Axis on top: grid & ticks never hidden by plotted curves
      - Clean clipping of curves to the designated [x_range, y_range]
      - Rendering of annotated marked_points (vertices, intercepts, roots) as dots + labels
      - Proper exponent formatting (e.g. x^2 -> x², e^x -> eˣ)
    """
    x_min, x_max = spec.x_range
    if x_min >= x_max:
        x_min, x_max = -5.0, 5.0

    margin_left = 65
    margin_right = 45
    # Ample top margin so title and y-axis top arrow never collide
    margin_top = 62 if spec.title else 34
    margin_bottom = 45

    plot_w = width - margin_left - margin_right
    plot_h = height - margin_top - margin_bottom

    # Determine y_min and y_max
    if spec.y_range is not None:
        y_min, y_max = spec.y_range
    else:
        # Evaluate curve values to auto-scale Y
        samples = []
        for c in spec.curves:
            d_min = c.domain[0] if c.domain else x_min
            d_max = c.domain[1] if c.domain else x_max
            for i in range(41):
                xv = d_min + (d_max - d_min) * (i / 40.0)
                yv = evaluate_curve_math(c.type, c.coefficients or {}, xv, getattr(c, "expression", None))
                if yv is not None and not math.isnan(yv) and not math.isinf(yv) and abs(yv) < 60:
                    samples.append(yv)
        if samples:
            y_min = min(samples)
            y_max = max(samples)
            span = max(1.0, y_max - y_min)
            y_min -= span * 0.12
            y_max += span * 0.12
        else:
            y_min, y_max = -5.0, 5.0

    if y_min >= y_max:
        y_min, y_max = -5.0, 5.0

    def to_svg_x(x: float) -> float:
        return margin_left + (x - x_min) / (x_max - x_min) * plot_w

    def to_svg_y(y: float) -> float:
        return margin_top + (y_max - y) / (y_max - y_min) * plot_h

    # Okabe-Ito Palette
    palette = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#D55E00", "#5A5A5A"]
    named_colors = {
        "otblue": "#0072B2",
        "otorange": "#E69F00",
        "otteal": "#009E73",
        "otpurple": "#CC79A7",
        "otvermilion": "#D55E00",
        "otgray": "#5A5A5A",
        "gray": "#5A5A5A",
        "grey": "#5A5A5A",
        "blue": "#0072B2",
        "red": "#D55E00",
        "green": "#009E73",
        "orange": "#E69F00",
        "purple": "#CC79A7",
        "black": "#0f172a"
    }

    # Generate grid lines & tick values
    def calc_ticks(vmin: float, vmax: float, max_ticks: int = 7) -> List[float]:
        span = vmax - vmin
        raw_step = span / (max_ticks - 1)
        magnitude = 10 ** math.floor(math.log10(raw_step)) if raw_step > 0 else 1.0
        normalized = raw_step / magnitude
        if normalized <= 1.5:
            step = 1.0 * magnitude
        elif normalized <= 3.5:
            step = 2.0 * magnitude
        elif normalized <= 7.5:
            step = 5.0 * magnitude
        else:
            step = 10.0 * magnitude

        start = math.ceil(vmin / step) * step
        ticks = []
        curr = start
        while curr <= vmax + step * 0.01:
            if abs(curr) < 1e-9:
                ticks.append(0.0)
            else:
                ticks.append(round(curr, 4))
            curr += step
        return ticks

    # Detect pi-based trig domain so X-axis ticks show π/2, π, 3π/2, 2π instead of 1, 2, 3...
    has_pi_points = any("pi" in (pt.label or "").lower() or "π" in (pt.label or "") for pt in spec.marked_points)
    has_trig_curve = any(any(fn in (c.expression or "").lower() for fn in ("sin", "cos", "tan")) for c in spec.curves)
    pi_bound = any(abs(abs(bound) - m * math.pi) < 0.25 for bound in (x_min, x_max) for m in (0.5, 1.0, 1.5, 2.0, 3.0, 4.0))
    use_pi_ticks = has_pi_points or (has_trig_curve and pi_bound)

    if use_pi_ticks:
        half_pi = math.pi / 2.0
        k_start = math.ceil((x_min - 0.02) / half_pi)
        k_end = math.floor((x_max + 0.02) / half_pi)
        x_ticks_labeled = []
        for k in range(k_start, k_end + 1):
            val = k * half_pi
            if k == 0:
                lbl_t = "0"
            elif k % 2 == 0:
                m = k // 2
                lbl_t = "π" if m == 1 else ("-π" if m == -1 else f"{m}π")
            else:
                lbl_t = "π/2" if k == 1 else ("-π/2" if k == -1 else f"{k}π/2")
            x_ticks_labeled.append((val, lbl_t))
        x_ticks = [v for v, _ in x_ticks_labeled]
    else:
        x_ticks = calc_ticks(x_min, x_max, 7)
        x_ticks_labeled = [(xt, f"{xt:g}") for xt in x_ticks]
    y_ticks = calc_ticks(y_min, y_max, 7)

    grid_elements = []
    if spec.grid:
        for xt in x_ticks:
            sx = to_svg_x(xt)
            grid_elements.append(f'  <line x1="{sx:.1f}" y1="{margin_top}" x2="{sx:.1f}" y2="{height - margin_bottom}" stroke="#e2e8f0" stroke-width="1" stroke-dasharray="3,3" />')
        for yt in y_ticks:
            sy = to_svg_y(yt)
            grid_elements.append(f'  <line x1="{margin_left}" y1="{sy:.1f}" x2="{width - margin_right}" y2="{sy:.1f}" stroke="#e2e8f0" stroke-width="1" stroke-dasharray="3,3" />')

    # Calculate Axis positions
    if spec.axis_lines in ["middle", "center"] and (y_min <= 0 <= y_max):
        axis_y_pos = to_svg_y(0.0)
    else:
        axis_y_pos = height - margin_bottom

    if spec.axis_lines in ["middle", "center"] and (x_min <= 0 <= x_max):
        axis_x_pos = to_svg_x(0.0)
    else:
        axis_x_pos = margin_left

    # Axes lines with arrowheads
    axis_elements = [
        # X Axis
        f'  <line x1="{margin_left}" y1="{axis_y_pos:.1f}" x2="{width - margin_right + 14}" y2="{axis_y_pos:.1f}" stroke="#334155" stroke-width="1.8" marker-end="url(#axis-arrow)" />',
        # Y Axis
        f'  <line x1="{axis_x_pos:.1f}" y1="{height - margin_bottom}" x2="{axis_x_pos:.1f}" y2="{margin_top - 8}" stroke="#334155" stroke-width="1.8" marker-end="url(#axis-arrow)" />',
    ]

    # Axis Labels - placed beside arrowheads so they never overlap the title
    xlbl = format_svg_math_text(spec.axis_labels.x) or "x"
    ylbl = format_svg_math_text(spec.axis_labels.y) or "y"
    axis_elements.append(f'  <text x="{width - margin_right + 24}" y="{axis_y_pos + 4:.1f}" font-size="13" font-weight="600" fill="#1e293b" font-style="italic">{xlbl}</text>')
    axis_elements.append(f'  <text x="{axis_x_pos + 12:.1f}" y="{margin_top + 4:.1f}" text-anchor="start" font-size="13" font-weight="600" fill="#1e293b" font-style="italic">{ylbl}</text>')

    # Tick marks and numbers
    tick_elements = []
    for xt, xt_lbl in x_ticks_labeled:
        if abs(xt) < 1e-9 and (y_min <= 0 <= y_max):
            continue
        sx = to_svg_x(xt)
        tick_elements.append(f'  <line x1="{sx:.1f}" y1="{axis_y_pos - 3:.1f}" x2="{sx:.1f}" y2="{axis_y_pos + 3:.1f}" stroke="#334155" stroke-width="1.2" />')
        tick_elements.append(f'  <text x="{sx:.1f}" y="{axis_y_pos + 16:.1f}" text-anchor="middle" font-size="11" fill="#475569" font-family="monospace">{xt_lbl}</text>')

    for yt in y_ticks:
        if abs(yt) < 1e-9 and (x_min <= 0 <= x_max):
            continue
        sy = to_svg_y(yt)
        tick_elements.append(f'  <line x1="{axis_x_pos - 3:.1f}" y1="{sy:.1f}" x2="{axis_x_pos + 3:.1f}" y2="{sy:.1f}" stroke="#334155" stroke-width="1.2" />')
        tick_elements.append(f'  <text x="{axis_x_pos - 8:.1f}" y="{sy + 4:.1f}" text-anchor="end" font-size="11" fill="#475569" font-family="monospace">{yt:g}</text>')

    # Curves plotting (clipped cleanly inside plot-clip)
    curve_elements = []
    legend_items = []

    for idx, curve in enumerate(spec.curves):
        color_key = (curve.color or "").lower()
        curve_color = named_colors.get(color_key, palette[idx % len(palette)])
        stroke_dash = 'stroke-dasharray="5,5"' if curve.style == "dashed" else 'stroke-dasharray="2,3"' if curve.style == "dotted" else ""

        c_xmin = curve.domain[0] if curve.domain else x_min
        c_xmax = curve.domain[1] if curve.domain else x_max
        c_expr = getattr(curve, "expression", None)
        has_log = curve.type.lower() == "log" or (c_expr and ("ln(" in c_expr or "log(" in c_expr))
        if has_log and c_xmin <= 0:
            c_xmin = max(0.002, c_xmin)

        steps = 240
        paths = []
        current_path = []
        prev_y = None

        for s in range(steps + 1):
            xv = c_xmin + (c_xmax - c_xmin) * (s / float(steps))
            yv = evaluate_curve_math(curve.type, curve.coefficients or {}, xv, c_expr)
            if yv is None or math.isnan(yv) or math.isinf(yv):
                if current_path:
                    paths.append(current_path)
                    current_path = []
                prev_y = None
                continue

            # Check for vertical asymptote jumps (like tan)
            if prev_y is not None and abs(yv - prev_y) > (y_max - y_min) * 0.7:
                if current_path:
                    paths.append(current_path)
                    current_path = []

            # Clamp visually so SVG stays contained
            clamped_y = max(y_min - (y_max - y_min) * 0.5, min(y_max + (y_max - y_min) * 0.5, yv))
            sx = to_svg_x(xv)
            sy = to_svg_y(clamped_y)
            current_path.append((sx, sy))
            prev_y = yv

        if current_path:
            paths.append(current_path)

        for p in paths:
            if len(p) >= 2:
                d_str = "M " + " L ".join(f"{pt[0]:.1f} {pt[1]:.1f}" for pt in p)
                curve_elements.append(f'    <path d="{d_str}" fill="none" stroke="{curve_color}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" {stroke_dash} />')

        if curve.label:
            lbl_clean = format_svg_math_text(curve.label)
            legend_items.append((curve_color, lbl_clean, curve.style))

    # Marked Points (Annotated coordinates, roots, vertices, intercepts)
    marked_elements = []
    if getattr(spec, "marked_points", None):
        for pt in spec.marked_points:
            # Render if inside visible axis bounds
            if (x_min - 0.5) <= pt.x <= (x_max + 0.5) and (y_min - 0.5) <= pt.y <= (y_max + 0.5):
                sx = to_svg_x(pt.x)
                sy = to_svg_y(pt.y)
                pt_col = named_colors.get((pt.color or "").lower(), "#0f172a")
                marked_elements.append(f'  <circle cx="{sx:.1f}" cy="{sy:.1f}" r="3.5" fill="{pt_col}" stroke="#ffffff" stroke-width="1.2" />')
                if pt.label:
                    lbl_clean = format_svg_math_text(pt.label)
                    is_dup_xtick = (
                        abs(pt.y) <= 0.05 * max(1e-6, y_max - y_min)
                        and any(abs(pt.x - xt) <= 0.15 and lbl_clean == xt_lbl for xt, xt_lbl in x_ticks_labeled)
                    )
                    if not is_dup_xtick:
                        pos = (pt.pos or "above right").lower()
                        dx, dy, anchor = 8, -6, "start"
                        if "left" in pos:
                            dx, anchor = -8, "end"
                        if "below" in pos:
                            dy = 14
                        marked_elements.append(f'  <text x="{sx + dx:.1f}" y="{sy + dy:.1f}" text-anchor="{anchor}" font-size="11" font-weight="600" fill="#0f172a">{lbl_clean}</text>')

    # Legend box (honor legend_pos: north east | north west | south east | south west)
    legend_elements = []
    if spec.legend and legend_items:
        leg_w = max(110, max(len(it[1]) * 8 + 40 for it in legend_items))
        leg_h = len(legend_items) * 22 + 14
        leg_pos = (getattr(spec, "legend_pos", None) or "north east").lower()
        leg_x = (margin_left + 12) if "west" in leg_pos else (width - margin_right - leg_w - 10)
        leg_y = (height - margin_bottom - leg_h - 10) if "south" in leg_pos else (margin_top + 10)
        legend_elements.append(f'  <rect x="{leg_x}" y="{leg_y}" width="{leg_w}" height="{leg_h}" rx="6" fill="#ffffff" fill-opacity="0.92" stroke="#cbd5e1" stroke-width="1" />')
        for i, (col, lbl, sty) in enumerate(legend_items):
            iy = leg_y + 16 + i * 22
            dash_attr = 'stroke-dasharray="3,3"' if sty == "dashed" else ""
            legend_elements.append(f'  <line x1="{leg_x + 10}" y1="{iy - 4}" x2="{leg_x + 28}" y2="{iy - 4}" stroke="{col}" stroke-width="2.5" {dash_attr} />')
            legend_elements.append(f'  <text x="{leg_x + 35}" y="{iy}" font-size="11" font-weight="500" fill="#334155">{lbl}</text>')

    # Title - strictly positioned above the plot area (never overlapping y-axis label)
    title_element = ""
    if spec.title:
        formatted_title = format_svg_math_text(spec.title)
        title_element = f'  <text x="{width // 2}" y="{26}" text-anchor="middle" font-size="15" font-weight="700" fill="#0f172a">{formatted_title}</text>'

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="100%" height="100%" style="background:#ffffff; font-family:-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
  <defs>
    <marker id="axis-arrow" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#334155" />
    </marker>
    <clipPath id="plot-clip">
      <rect x="{margin_left}" y="{margin_top}" width="{plot_w}" height="{plot_h}" />
    </clipPath>
  </defs>

{title_element}

  <!-- Grid Lines -->
{chr(10).join(grid_elements)}

  <!-- Function Curves (Clipped cleanly to plot area) -->
  <g clip-path="url(#plot-clip)">
{chr(10).join(curve_elements)}
  </g>

  <!-- Axes (Drawn on top of curves so ticks & lines are never hidden) -->
{chr(10).join(axis_elements)}

  <!-- Ticks & Labels (Axis on Top) -->
{chr(10).join(tick_elements)}

  <!-- Marked Points (Vertices, Intercepts, Roots) -->
{chr(10).join(marked_elements)}

  <!-- Legend -->
{chr(10).join(legend_elements)}
</svg>"""
    return svg


def pdf_to_svg(job_id: str) -> Optional[Path]:
    """
    Render output.pdf into scalable vector output.svg in backend/storage/{job_id}/.
    Uses dvisvgm/pdf2svg if present, or dynamic DiagramStructure/PlotSpec vector SVG generator.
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

            if struct_data.get("diagram_type") == "plot":
                from ..schemas.plot import PlotSpec
                plot_obj = PlotSpec.model_validate(struct_data)
                vector_svg = generate_vector_svg_from_plot_spec(plot_obj)
            else:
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

    if "\\begin{axis}" in tex_content or "pgfplots" in tex_content:
        # Fallback plot vector generator
        from ..schemas.plot import PlotSpec, CurveSpec
        fallback_plot = PlotSpec(
            x_range=(-5.0, 5.0),
            curves=[CurveSpec(type="sin", coefficients={"amplitude": 1, "frequency": 1}, label="y = sin(x)")]
        )
        vector_svg = generate_vector_svg_from_plot_spec(fallback_plot)
    else:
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
