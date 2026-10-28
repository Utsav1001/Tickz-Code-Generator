from typing import Literal, Optional, List, Union, Tuple
from pydantic import BaseModel, Field, field_validator


class ApproxPosition(BaseModel):
    x: float = Field(..., description="Approximate X coordinate or normalized horizontal position (0-1000 or 0-1)")
    y: float = Field(..., description="Approximate Y coordinate or normalized vertical position (0-1000 or 0-1)")


class Node(BaseModel):
    id: str = Field(..., description="Unique node identifier, e.g., 'start', 'proc1', 'check1', 'end'")
    type: Literal["start", "end", "process", "decision", "io"] = Field(
        ...,
        description="Node shape type: 'start' (pill/oval), 'end' (pill/oval), 'process' (rectangle), 'decision' (diamond), 'io' (parallelogram/trapezium)"
    )
    label: str = Field(..., description="Text content or label inside the node")
    approx_position: Union[ApproxPosition, Tuple[float, float], List[float]] = Field(
        ...,
        description="Approximate (x, y) center position of node in the diagram"
    )

    @field_validator("approx_position", mode="before")
    @classmethod
    def parse_position(cls, v):
        if isinstance(v, (list, tuple)) and len(v) >= 2:
            return ApproxPosition(x=float(v[0]), y=float(v[1]))
        if isinstance(v, dict):
            return ApproxPosition(x=float(v.get("x", 0)), y=float(v.get("y", 0)))
        return v


class Edge(BaseModel):
    from_id: str = Field(..., description="Source node id")
    to_id: str = Field(..., description="Target node id")
    label: Optional[str] = Field(
        None,
        description="Optional label on the edge/flow arrow, e.g. 'Yes', 'No', 'retry', 'error'"
    )


class DiagramStructure(BaseModel):
    diagram_type: Literal["flowchart", "block_diagram"] = "flowchart"
    nodes: List[Node] = Field(default_factory=list, description="List of flowchart/diagram nodes")
    edges: List[Edge] = Field(default_factory=list, description="List of directed flow edges")
