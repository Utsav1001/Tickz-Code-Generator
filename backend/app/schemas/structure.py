from typing import Literal, Optional, List, Union, Tuple
from pydantic import BaseModel, Field, field_validator


class ApproxPosition(BaseModel):
    x: float = Field(..., description="Approximate X coordinate or normalized horizontal position (0-1000 or 0-1)")
    y: float = Field(..., description="Approximate Y coordinate or normalized vertical position (0-1000 or 0-1)")


class BBox(BaseModel):
    x: float = Field(..., ge=0.0, le=1.0, description="Normalized center X (0-1) of the node bounding box")
    y: float = Field(..., ge=0.0, le=1.0, description="Normalized center Y (0-1) of the node bounding box")
    w: float = Field(..., gt=0.0, le=1.0, description="Normalized width (0-1) of the node bounding box")
    h: float = Field(..., gt=0.0, le=1.0, description="Normalized height (0-1) of the node bounding box")


class Node(BaseModel):
    id: str = Field(..., description="Unique node identifier, e.g., 'start', 'proc1', 'check1', 'end'")
    type: Literal["start", "end", "process", "decision", "io", "circle"] = Field(
        ...,
        description="Node shape type: 'start' (pill/oval), 'end' (pill/oval), 'process' (rectangle), 'decision' (diamond), 'io' (parallelogram/trapezium), 'circle' (circle)"
    )
    label: str = Field(..., description="Text content or label inside the node")
    approx_position: Union[ApproxPosition, Tuple[float, float], List[float]] = Field(
        ...,
        description="Approximate (x, y) center position of node in the diagram"
    )
    bbox: Optional[BBox] = Field(
        None,
        description="Optional normalized bounding box (x, y, w, h as fractions 0-1 of image width/height)"
    )
    size_class: Optional[Literal["small", "medium", "large"]] = Field(
        None,
        description="Optional relative size class ('small' | 'medium' | 'large') for block diagrams"
    )

    @field_validator("approx_position", mode="before")
    @classmethod
    def parse_position(cls, v):
        if isinstance(v, (list, tuple)) and len(v) >= 2:
            return ApproxPosition(x=float(v[0]), y=float(v[1]))
        if isinstance(v, dict):
            return ApproxPosition(x=float(v.get("x", 0)), y=float(v.get("y", 0)))
        return v

    @field_validator("bbox", mode="before")
    @classmethod
    def parse_bbox(cls, v):
        if v is None:
            return None
        if isinstance(v, (list, tuple)) and len(v) >= 4:
            x, y, w, h = float(v[0]), float(v[1]), float(v[2]), float(v[3])
        elif isinstance(v, dict):
            x = float(v.get("x", 0.5))
            y = float(v.get("y", 0.5))
            w = float(v.get("w", 0.15))
            h = float(v.get("h", 0.1))
        else:
            return v
        x = max(0.0, min(1.0, x))
        y = max(0.0, min(1.0, y))
        w = max(0.01, min(1.0, w))
        h = max(0.01, min(1.0, h))
        return BBox(x=x, y=y, w=w, h=h)

    @field_validator("size_class", mode="before")
    @classmethod
    def normalize_size_class(cls, v):
        if v is None:
            return None
        s = str(v).lower().strip()
        if s in ("s", "sm", "small", "tiny"):
            return "small"
        if s in ("m", "md", "med", "medium", "normal"):
            return "medium"
        if s in ("l", "lg", "large", "big"):
            return "large"
        return s


class Edge(BaseModel):
    from_id: str = Field(..., description="Source node id")
    to_id: str = Field(..., description="Target node id")
    label: Optional[str] = Field(
        None,
        description="Optional label on the edge/flow arrow, e.g. 'Yes', 'No', 'retry', 'error'"
    )
    bidirectional: bool = Field(
        False,
        description="True if the connector has arrowheads on both ends (<->)"
    )


class DiagramStructure(BaseModel):
    diagram_type: Literal["flowchart", "block_diagram"] = "flowchart"
    nodes: List[Node] = Field(default_factory=list, description="List of flowchart/diagram nodes")
    edges: List[Edge] = Field(default_factory=list, description="List of directed flow edges")
