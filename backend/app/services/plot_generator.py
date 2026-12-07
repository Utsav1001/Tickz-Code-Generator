import re
import math
from typing import Dict, Any, Optional, Tuple, List
from ..schemas.plot import PlotSpec, CurveSpec
from .math_expr import expression_to_pgfplots

# Accessible Okabe-Ito Color Palette
OKABE_ITO_COLORS = ["otblue", "otorange", "otteal", "otpurple", "otvermilion", "otgray"]


def escape_latex_label(text: str) -> str:
    """
    Safely escape characters in plot titles, axis labels, and legends
    while preserving existing math mode expressions ($...$).
    """
    if not text:
        return ""
    text = text.strip()
    if text.startswith("$") and text.endswith("$"):
        return text

    # Handle coordinate/annotated point text like "vertex (3, -12.5)" or "vertex = (3, -12.5)"
    m_annot = re.match(r"^([a-zA-Z\s]+?)\s*(=?\s*\([^\)]+\))$", text)
    if m_annot:
        desc = m_annot.group(1).strip()
        coords = m_annot.group(2).strip()
        return f"\\text{{{desc}}}~${coords}$"

    # If it contains math operators or exponents like x^2, wrap in math mode cleanly
    if any(ch in text for ch in ["=", "^", "\\", "+", "-", "*", "/"]):
        # If formula text starts with f(x) or similar
        m_func = re.match(r"^([a-zA-Z]\([a-zA-Z]\))\s*=\s*(.+)$", text)
        if m_func:
            return f"${m_func.group(1)} = {m_func.group(2)}$"
        return f"${text}$"

    # Standard text escaping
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
    return escaped


def format_polynomial_expr(coeffs: Dict[str, float]) -> str:
    """
    Format polynomial coefficients into pgfplots mathematical expression.
    Handles degree-based keys ('2', '1', '0') and letter-based keys ('a', 'b', 'c').
    """
    # 1. Check if keys are degree integers ('2', '1', '0')
    deg_map = {}
    for k, v in coeffs.items():
        try:
            d = int(k)
            deg_map[d] = float(v)
        except ValueError:
            pass

    if deg_map:
        terms = []
        for d in sorted(deg_map.keys(), reverse=True):
            c = deg_map[d]
            if abs(c) < 1e-9:
                continue
            if d == 0:
                terms.append(f"{c:g}")
            elif d == 1:
                if c == 1.0:
                    terms.append("x")
                elif c == -1.0:
                    terms.append("-x")
                else:
                    terms.append(f"{c:g}*x")
            else:
                if c == 1.0:
                    terms.append(f"x^{d}")
                elif c == -1.0:
                    terms.append(f"-x^{d}")
                else:
                    terms.append(f"{c:g}*x^{d}")
        if not terms:
            return "0"
        
        # Combine terms with proper signs
        expr = terms[0]
        for t in terms[1:]:
            if t.startswith("-"):
                expr += f" - {t[1:]}"
            else:
                expr += f" + {t}"
        return expr

    # 2. Letter-based keys ('a', 'b', 'c', 'd')
    a = coeffs.get("a", 1.0)
    b = coeffs.get("b", 0.0)
    c = coeffs.get("c", 0.0)
    d = coeffs.get("d", 0.0)

    # Check if cubic
    if "d" in coeffs:
        parts = []
        if a != 0:
            parts.append(f"{a:g}*x^3" if a != 1 else "x^3")
        if b != 0:
            parts.append(f"{b:g}*x^2" if b != 1 else "x^2")
        if c != 0:
            parts.append(f"{c:g}*x" if c != 1 else "x")
        if d != 0:
            parts.append(f"{d:g}")
        return " + ".join(parts).replace("+ -", "- ") if parts else "0"

    # Quadratic ax^2 + bx + c
    parts = []
    if a != 0:
        parts.append(f"{a:g}*x^2" if a != 1 else "x^2")
    if b != 0:
        parts.append(f"{b:g}*x" if b != 1 else "x")
    if c != 0:
        parts.append(f"{c:g}")
    return " + ".join(parts).replace("+ -", "- ") if parts else "x^2"


def format_linear_expr(coeffs: Dict[str, float]) -> str:
    """Format linear curve y = a*x + b (or m*x + c)."""
    m = coeffs.get("a", coeffs.get("m", coeffs.get("slope", 1.0)))
    b = coeffs.get("b", coeffs.get("c", coeffs.get("intercept", 0.0)))

    if m == 0:
        return f"{b:g}"
    
    if m == 1.0:
        m_str = "x"
    elif m == -1.0:
        m_str = "-x"
    else:
        m_str = f"{m:g}*x"

    if b == 0:
        return m_str
    elif b > 0:
        return f"{m_str} + {b:g}"
    else:
        return f"{m_str} - {abs(b):g}"


def format_trig_expr(curve_type: str, coeffs: Dict[str, float]) -> str:
    """
    Format sin, cos, or tan expression for pgfplots.
    In pgfplots, trigonometric math functions expect angles in degrees:
    A * sin(deg(B*x + C)) + D
    """
    a = coeffs.get("amplitude", coeffs.get("a", 1.0))
    b = coeffs.get("frequency", coeffs.get("b", 1.0))
    c = coeffs.get("phase", coeffs.get("c", 0.0))
    d = coeffs.get("offset", coeffs.get("d", 0.0))

    # Inner angle expression in radians before conversion to deg()
    if b == 1.0 and c == 0:
        arg = "x"
    elif c == 0:
        arg = f"{b:g}*x"
    elif c > 0:
        arg = f"{b:g}*x + {c:g}" if b != 1.0 else f"x + {c:g}"
    else:
        arg = f"{b:g}*x - {abs(c):g}" if b != 1.0 else f"x - {abs(c):g}"

    func_call = f"{curve_type}(deg({arg}))"

    if a == 1.0:
        expr = func_call
    elif a == -1.0:
        expr = f"-{func_call}"
    else:
        expr = f"{a:g}*{func_call}"

    if d > 0:
        expr += f" + {d:g}"
    elif d < 0:
        expr += f" - {abs(d):g}"

    return expr


def format_exp_expr(coeffs: Dict[str, float]) -> str:
    """Format exponential curve y = a * exp(b * x) + c."""
    a = coeffs.get("a", 1.0)
    b = coeffs.get("b", 1.0)
    c = coeffs.get("c", 0.0)

    if b == 1.0:
        inner = "exp(x)"
    elif b == -1.0:
        inner = "exp(-x)"
    else:
        inner = f"exp({b:g}*x)"

    if a == 1.0:
        expr = inner
    elif a == -1.0:
        expr = f"-{inner}"
    else:
        expr = f"{a:g}*{inner}"

    if c > 0:
        expr += f" + {c:g}"
    elif c < 0:
        expr += f" - {abs(c):g}"

    return expr


def format_log_expr(coeffs: Dict[str, float]) -> str:
    """Format logarithmic curve y = a * ln(b * x) + c."""
    a = coeffs.get("a", 1.0)
    b = coeffs.get("b", 1.0)
    c = coeffs.get("c", 0.0)

    if b == 1.0:
        inner = "ln(x)"
    else:
        inner = f"ln({b:g}*x)"

    if a == 1.0:
        expr = inner
    elif a == -1.0:
        expr = f"-{inner}"
    else:
        expr = f"{a:g}*{inner}"

    if c > 0:
        expr += f" + {c:g}"
    elif c < 0:
        expr += f" - {abs(c):g}"

    return expr


def format_abs_expr(coeffs: Dict[str, float]) -> str:
    """Format absolute value curve y = a * abs(b*x + c) + d."""
    a = coeffs.get("a", 1.0)
    b = coeffs.get("b", 1.0)
    c = coeffs.get("c", 0.0)
    d = coeffs.get("d", 0.0)

    if b == 1.0 and c == 0:
        inner = "abs(x)"
    elif c == 0:
        inner = f"abs({b:g}*x)"
    elif c > 0:
        inner = f"abs({b:g}*x + {c:g})" if b != 1.0 else f"abs(x + {c:g})"
    else:
        inner = f"abs({b:g}*x - {abs(c):g})" if b != 1.0 else f"abs(x - {abs(c):g})"

    if a == 1.0:
        expr = inner
    elif a == -1.0:
        expr = f"-{inner}"
    else:
        expr = f"{a:g}*{inner}"

    if d > 0:
        expr += f" + {d:g}"
    elif d < 0:
        expr += f" - {abs(d):g}"

    return expr


def curve_to_pgfplots_expr(curve: CurveSpec, x_bounds: Optional[Tuple[float, float]] = None) -> Tuple[str, Optional[Tuple[float, float]]]:
    """
    Generate the pgfplots math expression and effective domain for a curve.
    """
    ctype = curve.type.lower()
    coeffs = curve.coefficients or {}

    default_domain = curve.domain
    x_min_b, x_max_b = x_bounds if x_bounds else (-10.0, 10.0)

    if ctype == "linear":
        expr = format_linear_expr(coeffs)
    elif ctype == "polynomial":
        expr = format_polynomial_expr(coeffs)
    elif ctype in ["sin", "cos", "tan"]:
        expr = format_trig_expr(ctype, coeffs)
    elif ctype == "exp":
        expr = format_exp_expr(coeffs)
    elif ctype == "log":
        expr = format_log_expr(coeffs)
        # Ensure log domain doesn't evaluate at <= 0 while respecting actual upper bound
        upper = default_domain[1] if default_domain else x_max_b
        lower = default_domain[0] if default_domain else x_min_b
        if lower <= 0:
            lower = 0.005
        if upper <= lower:
            upper = max(lower + 1.0, x_max_b)
        default_domain = (lower, upper)
    elif ctype == "abs":
        expr = format_abs_expr(coeffs)
    elif ctype == "expression" and curve.expression:
        expr = expression_to_pgfplots(curve.expression)
        if ("ln(" in expr or "log(" in expr or "sqrt(" in expr):
            upper = default_domain[1] if default_domain else x_max_b
            lower = default_domain[0] if default_domain else x_min_b
            if lower <= 0 and ("ln(" in expr or "log(" in expr):
                lower = 0.005
            elif lower < 0 and "sqrt(" in expr:
                lower = 0.0
            if upper <= lower:
                upper = max(lower + 1.0, x_max_b)
            default_domain = (lower, upper)
    else:
        expr = "x"

    return expr, default_domain


def build_pgfplots_from_spec(spec: PlotSpec) -> str:
    """
    Deterministic pgfplots LaTeX generator:
    Produces a standalone compilable document with \\begin{axis}...\\addplot,
    with no LLM writing LaTeX directly and proper escaping of labels.
    """
    x_min, x_max = spec.x_range
    if x_min >= x_max:
        x_min, x_max = -5.0, 5.0

    # Format axis options
    axis_opts = [
        "width=11cm",
        "height=7.8cm",
        f"xlabel={{{escape_latex_label(spec.axis_labels.x)}}}",
        f"ylabel={{{escape_latex_label(spec.axis_labels.y)}}}",
        "ylabel style={at={(ticklabel* cs:1.02)},anchor=west}",
        f"xmin={x_min:g}",
        f"xmax={x_max:g}",
        "axis on top",
        "clip=true",
    ]

    # Optional y-range
    if spec.y_range is not None:
        y_min, y_max = spec.y_range
        if y_min < y_max:
            axis_opts.append(f"ymin={y_min:g}")
            axis_opts.append(f"ymax={y_max:g}")

    # Axis style
    if spec.axis_lines in ["middle", "center"]:
        axis_opts.append("axis lines=middle")
    elif spec.axis_lines in ["left", "box"]:
        axis_opts.append(f"axis lines={spec.axis_lines}")
    else:
        axis_opts.append("axis lines=middle")

    # Grid options
    if spec.grid:
        axis_opts.append("grid=major")
        axis_opts.append("grid style={dashed, gray!30}")

    # Title - placed strictly above the plot area (never overlapping y-axis label)
    if spec.title:
        axis_opts.append(f"title={{{escape_latex_label(spec.title)}}}")
        axis_opts.append("title style={at={(0.5,1.06)},anchor=south,font=\\bfseries}")

    # Legend setup
    has_labels = any(bool(c.label) for c in spec.curves)
    if spec.legend and has_labels:
        pos = spec.legend_pos or "north east"
        axis_opts.append(f"legend pos={pos}")
        axis_opts.append("legend cell align={left}")
        axis_opts.append("legend style={fill=white, fill opacity=0.85, draw=gray!40, font=\\small}")

    axis_opts.extend([
        "samples=200",
        "unbounded coords=discard",
        "thick"
    ])

    formatted_axis_opts = ",\n    ".join(axis_opts)

    # Build \addplot lines for each curve
    plot_lines = []
    for idx, curve in enumerate(spec.curves):
        color = curve.color or OKABE_ITO_COLORS[idx % len(OKABE_ITO_COLORS)]
        style = curve.style or "solid"
        expr, eff_domain = curve_to_pgfplots_expr(curve, x_bounds=(x_min, x_max))

        dom_min = eff_domain[0] if eff_domain else x_min
        dom_max = eff_domain[1] if eff_domain else x_max

        addplot_opts = [
            f"color={color}",
            "very thick",
            f"domain={dom_min:g}:{dom_max:g}"
        ]
        if style != "solid":
            addplot_opts.append(style)

        opts_str = ", ".join(addplot_opts)
        plot_lines.append(f"    \\addplot [{opts_str}] {{{expr}}};")

        if curve.label:
            escaped_lbl = escape_latex_label(curve.label)
            plot_lines.append(f"    \\addlegendentry{{{escaped_lbl}}}")

    # Build marked points (annotated coordinates, roots, vertices, intercepts)
    if getattr(spec, "marked_points", None):
        for pt in spec.marked_points:
            pt_col = pt.color or "black"
            plot_lines.append(f"    \\addplot [only marks, mark=*, mark size=2.5pt, color={pt_col}] coordinates {{({pt.x:g}, {pt.y:g})}};")
            if pt.label:
                pt_lbl = escape_latex_label(pt.label)
                pos = pt.pos or "above right"
                plot_lines.append(f"    \\node[{pos}, font=\\footnotesize] at (axis cs:{pt.x:g}, {pt.y:g}) {{{pt_lbl}}};")

    plots_block = "\n".join(plot_lines)

    latex_code = f"""\\documentclass[border=10pt]{{standalone}}
\\usepackage{{pgfplots}}
\\pgfplotsset{{compat=1.18}}
\\usepackage{{amsmath,amssymb}}

% Okabe-Ito accessible color palette
\\definecolor{{otblue}}{{HTML}}{{0072B2}}
\\definecolor{{otorange}}{{HTML}}{{E69F00}}
\\definecolor{{otteal}}{{HTML}}{{009E73}}
\\definecolor{{otpurple}}{{HTML}}{{CC79A7}}
\\definecolor{{otvermilion}}{{HTML}}{{D55E00}}
\\definecolor{{otgray}}{{HTML}}{{5A5A5A}}

\\begin{{document}}
\\begin{{tikzpicture}}
  \\begin{{axis}}[
    {formatted_axis_opts}
  ]
{plots_block}
  \\end{{axis}}
\\end{{tikzpicture}}
\\end{{document}}
"""
    return latex_code
