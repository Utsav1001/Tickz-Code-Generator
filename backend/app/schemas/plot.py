from typing import Literal, Optional, List, Dict, Tuple, Union, Any
from pydantic import BaseModel, Field, field_validator

CurveType = Literal["linear", "polynomial", "sin", "cos", "tan", "exp", "log", "abs"]


class AxisLabels(BaseModel):
    x: str = Field("$x$", description="X-axis label (escaped LaTeX or math)")
    y: str = Field("$y$", description="Y-axis label (escaped LaTeX or math)")

    @field_validator("x", "y", mode="before")
    @classmethod
    def clean_label(cls, v):
        if v is None:
            return ""
        s = str(v).strip()
        return s or "$x$"


class CurveSpec(BaseModel):
    type: CurveType = Field(..., description="Function curve type: linear|polynomial|sin|cos|tan|exp|log|abs")
    coefficients: Dict[str, float] = Field(
        default_factory=dict,
        description="Parameters for the function curve (e.g. {'a': 1, 'b': 0} for a*x + b, or amplitude/frequency for trig)"
    )
    label: Optional[str] = Field(None, description="Optional legend label (e.g. '$y = \\sin(x)$' or '$f(x) = x^2$')")
    domain: Optional[Tuple[float, float]] = Field(None, description="Optional domain [x_min, x_max] restricting this specific curve")
    color: Optional[str] = Field(None, description="Optional curve color name (e.g. 'otblue', 'otorange', 'otteal', 'otpurple')")
    style: Optional[str] = Field("solid", description="Line style: 'solid', 'dashed', 'dotted'")

    @field_validator("type", mode="before")
    @classmethod
    def normalize_curve_type(cls, v):
        s = str(v).lower().strip()
        if s in ["quad", "quadratic", "parabola", "cubic"]:
            return "polynomial"
        if s in ["line"]:
            return "linear"
        if s in ["sine"]:
            return "sin"
        if s in ["cosine"]:
            return "cos"
        if s in ["tangent"]:
            return "tan"
        if s in ["exponential"]:
            return "exp"
        if s in ["logarithm", "ln"]:
            return "log"
        if s in ["absolute", "absolute_value"]:
            return "abs"
        return s

    @field_validator("coefficients", mode="before")
    @classmethod
    def normalize_coefficients(cls, v):
        if not isinstance(v, dict):
            return {}
        res = {}
        for k, val in v.items():
            try:
                res[str(k).lower()] = float(val)
            except (ValueError, TypeError):
                continue
        return res

    @field_validator("domain", mode="before")
    @classmethod
    def parse_domain(cls, v):
        if v is None:
            return None
        if isinstance(v, (list, tuple)) and len(v) >= 2:
            return (float(v[0]), float(v[1]))
        if isinstance(v, dict):
            return (float(v.get("min", -10)), float(v.get("max", 10)))
        return None


class MarkedPoint(BaseModel):
    x: float = Field(..., description="X coordinate of the marked point")
    y: float = Field(..., description="Y coordinate of the marked point")
    label: Optional[str] = Field(None, description="Optional label for the point, e.g. 'vertex (3, -12.5)' or '(-2, 0)'")
    color: Optional[str] = Field(None, description="Optional color name for the point marker")
    pos: Optional[str] = Field("above right", description="Position of label relative to marker: 'above', 'below', 'left', 'right', 'above right', 'above left', 'below right', 'below left'")

    @field_validator("x", "y", mode="before")
    @classmethod
    def parse_coordinate(cls, v):
        try:
            return float(v)
        except (ValueError, TypeError):
            return 0.0


class PlotSpec(BaseModel):
    diagram_type: Literal["plot"] = "plot"
    title: Optional[str] = Field(None, description="Optional title above the plot")
    axis_labels: AxisLabels = Field(default_factory=AxisLabels, description="Labels for X and Y axes")
    x_range: Tuple[float, float] = Field((-10.0, 10.0), description="Plot horizontal range [x_min, x_max]")
    y_range: Optional[Tuple[float, float]] = Field(None, description="Optional plot vertical range [y_min, y_max]")
    grid: bool = Field(True, description="Whether grid lines are visible")
    curves: List[CurveSpec] = Field(..., min_length=1, description="List of function curves on this plot")
    marked_points: List[MarkedPoint] = Field(default_factory=list, description="Annotated points/coordinates on the curve or grid (e.g. vertex, intercepts, roots)")
    legend: bool = Field(True, description="Whether to display legend if curves have labels")
    legend_pos: Optional[str] = Field("north east", description="Legend position: 'north east', 'north west', 'south east', 'south west'")
    axis_lines: Literal["middle", "box", "left"] = Field("middle", description="Axis style: 'middle' (axes cross at origin) or 'box'/'left'")

    @field_validator("x_range", mode="before")
    @classmethod
    def parse_x_range(cls, v):
        if isinstance(v, (list, tuple)) and len(v) >= 2:
            return (float(v[0]), float(v[1]))
        if isinstance(v, dict):
            return (float(v.get("min", -10)), float(v.get("max", 10)))
        return (-10.0, 10.0)

    @field_validator("y_range", mode="before")
    @classmethod
    def parse_y_range(cls, v):
        if v is None:
            return None
        if isinstance(v, (list, tuple)) and len(v) >= 2:
            return (float(v[0]), float(v[1]))
        if isinstance(v, dict):
            return (float(v.get("min", -10)), float(v.get("max", 10)))
        return None
