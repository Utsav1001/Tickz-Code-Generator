import ast
import math
import operator
import re
from typing import Optional

ALLOWED_FUNCS = {
    "sin", "cos", "tan", "exp", "ln", "log", "log10",
    "abs", "sqrt", "tanh", "sinh", "cosh",
    "sigmoid", "relu", "leaky_relu", "gelu", "max", "min", "erf",
}

ALLOWED_CONSTS = {"pi": math.pi, "e": math.e}

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}

_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def normalize_math_expression(expr: str) -> str:
    """
    Normalize LaTeX/human math syntax (e.g. '$-x \\ln(x)$', '0.5x^2 - 3x')
    into clean algebraic syntax suitable for AST parsing and pgfplots.
    """
    if not expr:
        return ""
    s = expr.strip()
    if s.startswith("$") and s.endswith("$"):
        s = s[1:-1].strip()

    # Strip leading 'y =' or 'f(x) =' if present
    s = re.sub(r"^(?:[a-zA-Z]\s*\(\s*x\s*\)|y)\s*=\s*", "", s)

    # Convert LaTeX commands to function names
    for cmd in ["sin", "cos", "tan", "exp", "ln", "log", "tanh", "sinh", "cosh", "sqrt", "erf", "max", "min"]:
        s = s.replace(f"\\{cmd}", cmd)
    s = s.replace(r"\cdot", "*").replace(r"\times", "*").replace(r"\pi", "pi")
    s = s.replace("{", "(").replace("}", ")")

    # Replace ^ with ** temporarily for AST, handle implicit multiplication
    # Protect function names before inserting '*'
    func_pattern = "|".join(sorted(ALLOWED_FUNCS, key=len, reverse=True))

    # Number followed by variable/func/paren (avoid breaking function names like log10(...) or scientific notation 1e-5)
    s = re.sub(rf"(?<![a-zA-Z_])(\d+(?:\.\d+)?)(?=\s*(?:x\b|pi\b|e\b(?![+-]?\d)|\(|(?:{func_pattern})\())", r"\1*", s)

    # ')' followed by variable/number/func/'(': (x+1)x -> (x+1)*x, )( -> )*(
    s = re.sub(r"\)(?=\s*(?:[0-9a-zA-Z]|\())", ")*", s)

    # 'x' followed by '(', variable, or function: x ln(x) -> x*ln(x), x(x+1) -> x*(x+1)
    s = re.sub(rf"\bx\s*(?=(?:\(|x\b|pi\b|e\b(?![+-]?\d)|(?:{func_pattern})\())", "x*", s)

    # Collapse spaces around *
    s = re.sub(r"\s*\*\s*", "*", s)
    return s.strip()


def _to_python_ast(expr: str) -> ast.Expression:
    norm = normalize_math_expression(expr)
    if not norm:
        raise ValueError("Empty math expression.")
    py_expr = norm.replace("^", "**")
    tree = ast.parse(py_expr, mode="eval")
    _validate_ast_node(tree.body)
    return tree


def _validate_ast_node(node: ast.AST) -> None:
    if isinstance(node, ast.Constant):
        if not isinstance(node.value, (int, float)) or isinstance(node.value, bool):
            raise ValueError(f"Unsupported constant type in expression: {type(node.value).__name__}")
        return
    if isinstance(node, ast.Name):
        if node.id != "x" and node.id not in ALLOWED_CONSTS:
            raise ValueError(f"Unknown identifier '{node.id}' in math expression.")
        return
    if isinstance(node, ast.UnaryOp):
        if type(node.op) not in _UNARY_OPS:
            raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
        _validate_ast_node(node.operand)
        return
    if isinstance(node, ast.BinOp):
        if type(node.op) not in _BIN_OPS:
            raise ValueError(f"Unsupported binary operator: {type(node.op).__name__}")
        _validate_ast_node(node.left)
        _validate_ast_node(node.right)
        return
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in ALLOWED_FUNCS:
            fname = getattr(node.func, "id", type(node.func).__name__)
            raise ValueError(f"Unsupported function '{fname}' in math expression.")
        if node.keywords:
            raise ValueError("Keyword arguments are not supported in math expressions.")
        for arg in node.args:
            _validate_ast_node(arg)
        return
    raise ValueError(f"Disallowed syntax in math expression: {type(node).__name__}")


def validate_math_expression(expr: str) -> str:
    """Validate and return normalized algebraic math expression (raises ValueError if invalid/unsafe)."""
    _to_python_ast(expr)
    return normalize_math_expression(expr)


def _safe_exp(val: float) -> float:
    return math.exp(max(-60.0, min(60.0, val)))


def _eval_node(node: ast.AST, x: float) -> Optional[float]:
    if isinstance(node, ast.Constant):
        return float(node.value)
    if isinstance(node, ast.Name):
        return x if node.id == "x" else ALLOWED_CONSTS[node.id]
    if isinstance(node, ast.UnaryOp):
        val = _eval_node(node.operand, x)
        if val is None:
            return None
        return _UNARY_OPS[type(node.op)](val)
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, x)
        right = _eval_node(node.right, x)
        if left is None or right is None:
            return None
        if isinstance(node.op, ast.Div) and abs(right) < 1e-12:
            return None
        if isinstance(node.op, ast.Pow):
            # Guard fractional powers of negative numbers and huge powers
            if left < 0 and abs(right - round(right)) > 1e-9:
                return None
            if abs(right) > 50:
                return None
        return _BIN_OPS[type(node.op)](left, right)
    if isinstance(node, ast.Call):
        fname = node.func.id
        args = [_eval_node(a, x) for a in node.args]
        if any(a is None for a in args):
            return None
        if fname == "sin":
            return math.sin(args[0])
        if fname == "cos":
            return math.cos(args[0])
        if fname == "tan":
            if abs(math.cos(args[0])) < 1e-4:
                return None
            val = math.tan(args[0])
            return val if abs(val) < 100 else None
        if fname == "exp":
            return _safe_exp(args[0])
        if fname in ("ln", "log"):
            return math.log(args[0]) if args[0] > 0 else None
        if fname == "log10":
            return math.log10(args[0]) if args[0] > 0 else None
        if fname == "abs":
            return abs(args[0])
        if fname == "sqrt":
            return math.sqrt(args[0]) if args[0] >= 0 else None
        if fname == "tanh":
            return math.tanh(args[0])
        if fname == "sinh":
            return math.sinh(max(-30.0, min(30.0, args[0])))
        if fname == "cosh":
            return math.cosh(max(-30.0, min(30.0, args[0])))
        if fname == "sigmoid":
            return 1.0 / (1.0 + _safe_exp(-args[0]))
        if fname == "relu":
            return max(0.0, args[0])
        if fname == "leaky_relu":
            alpha = args[1] if len(args) > 1 else 0.01
            return args[0] if args[0] >= 0 else alpha * args[0]
        if fname == "gelu":
            u = args[0]
            return 0.5 * u * (1.0 + math.erf(u / math.sqrt(2.0)))
        if fname == "erf":
            return math.erf(args[0])
        if fname == "max":
            return max(args)
        if fname == "min":
            return min(args)
    return None


def evaluate_math_expression(expr: str, x: float) -> Optional[float]:
    """Safely evaluate a math expression at x using AST interpretation (never eval())."""
    try:
        tree = _to_python_ast(expr)
        val = _eval_node(tree.body, float(x))
        if val is None or math.isnan(val) or math.isinf(val):
            return None
        return float(val)
    except Exception:
        return None


def _wrap_trig_deg(expr: str) -> str:
    """Wrap arguments of sin(...), cos(...), tan(...) in deg(...) for pgfplots."""
    out = []
    i = 0
    n = len(expr)
    while i < n:
        matched_fn = None
        for fn in ("sin", "cos", "tan"):
            # Ensure whole word before '(' (not tanh/sinh/cosh)
            if expr.startswith(fn + "(", i) and (i == 0 or not expr[i - 1].isalpha()):
                matched_fn = fn
                break
        if matched_fn:
            start_arg = i + len(matched_fn) + 1
            depth = 1
            j = start_arg
            while j < n and depth > 0:
                if expr[j] == "(":
                    depth += 1
                elif expr[j] == ")":
                    depth -= 1
                j += 1
            inner = expr[start_arg:j - 1]
            inner_conv = _wrap_trig_deg(inner)
            if inner_conv.startswith("deg(") and inner_conv.endswith(")"):
                out.append(f"{matched_fn}({inner_conv})")
            else:
                out.append(f"{matched_fn}(deg({inner_conv}))")
            i = j
        else:
            out.append(expr[i])
            i += 1
    return "".join(out)


def _expand_named_call(expr: str, fn: str, builder) -> str:
    """Recursively expand helper function calls like sigmoid(u) into pgfplots math."""
    out = []
    i = 0
    n = len(expr)
    while i < n:
        prev_is_ident = i > 0 and (expr[i - 1].isalnum() or expr[i - 1] == "_")
        if expr.startswith(fn + "(", i) and not prev_is_ident:
            start_arg = i + len(fn) + 1
            depth = 1
            j = start_arg
            while j < n and depth > 0:
                if expr[j] == "(":
                    depth += 1
                elif expr[j] == ")":
                    depth -= 1
                j += 1
            inner = _expand_named_call(expr[start_arg:j - 1], fn, builder)
            out.append(builder(inner))
            i = j
        else:
            out.append(expr[i])
            i += 1
    return "".join(out)


def expression_to_pgfplots(expr: str) -> str:
    """
    Validate a mathematical expression and deterministically convert it
    into safe, portable pgfplots expression syntax.
    """
    norm = validate_math_expression(expr).replace("**", "^")
    norm = _expand_named_call(norm, "leaky_relu", lambda u: f"max(0.01*({u}),{u})")
    norm = _expand_named_call(norm, "sigmoid", lambda u: f"(1/(1+exp(-({u}))))")
    norm = _expand_named_call(norm, "relu", lambda u: f"max(0,{u})")
    norm = _expand_named_call(
        norm,
        "tanh",
        lambda u: f"((exp(2*({u}))-1)/(exp(2*({u}))+1))",
    )
    norm = _expand_named_call(
        norm,
        "gelu",
        lambda u: f"(0.5*({u})*(1+((exp(2*(0.797885*(({u})+0.044715*({u})^3)))-1)/(exp(2*(0.797885*(({u})+0.044715*({u})^3)))+1))))",
    )
    # Replace standalone constant e with exp(1) for pgfplots safety (e^x -> exp(x))
    norm = re.sub(r"\be\^\(([^)]+)\)", r"exp(\1)", norm)
    norm = re.sub(r"\be\^([a-zA-Z0-9\.\-]+)", r"exp(\1)", norm)
    norm = _wrap_trig_deg(norm)
    return norm
