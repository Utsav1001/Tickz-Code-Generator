from typing import Literal, Optional, List, Union, Dict, Any
from pydantic import BaseModel, Field


class SetLabel(BaseModel):
    op: Literal["set_label", "rename_step"] = Field("set_label", description="Operation type")
    macro: str = Field(..., description="The LaTeX macro name to edit, e.g. '\\startlabel', '\\readlabel', '\\checklabel', '\\proclabel', '\\endlabel', '\\errorlabel', '\\yeslabel', '\\nolabel', '\\looplabel'")
    value: str = Field(..., description="The new text value for the label")


class SetParameter(BaseModel):
    op: Literal["set_parameter"] = Field("set_parameter", description="Operation type")
    param: str = Field(..., description="The parameter macro name, e.g. '\\rowsep', '\\boxminw', '\\boxminh'")
    value: str = Field(..., description="The new value for the parameter, e.g. '1.1', '2.8'")


class AddProcessStep(BaseModel):
    op: Literal["add_process_step"] = Field("add_process_step", description="Operation type")
    node_id: str = Field(..., description="Unique semantic identifier for the new process node, e.g. 'proc2'")
    label: str = Field(..., description="Text content of the process step")
    below_of: str = Field(..., description="ID of the node above this one")
    connect_to: Optional[str] = Field(None, description="Optional ID of the target node below this one")


class AddDecision(BaseModel):
    op: Literal["add_decision"] = Field("add_decision", description="Operation type")
    node_id: str = Field(..., description="Unique semantic identifier for the decision node, e.g. 'check2'")
    label: str = Field(..., description="Decision question text ending with '?'")
    below_of: str = Field(..., description="ID of the node above this one")
    yes_to: str = Field(..., description="Target node for the Yes branch")
    no_to: str = Field(..., description="Target node for the No branch")
    yes_label: str = Field("Yes", description="Label on the positive branch")
    no_label: str = Field("No", description="Label on the negative branch")


class ChangeShape(BaseModel):
    op: Literal["change_shape"] = Field("change_shape", description="Operation type")
    node_id: str = Field(..., description="Target node identifier")
    new_style: Literal["process", "decision", "terminal", "io"] = Field(..., description="New shape style")


class AddIOStep(BaseModel):
    op: Literal["add_io_step"] = Field("add_io_step", description="Operation type")
    node_id: str = Field(..., description="Unique semantic identifier for the I/O node")
    label: str = Field(..., description="I/O operation label")
    below_of: str = Field(..., description="ID of the node above this one")
    connect_to: Optional[str] = Field(None, description="Target node identifier")


class Recolor(BaseModel):
    op: Literal["recolor"] = Field("recolor", description="Operation type")
    style_name: str = Field(..., description="Target style name, e.g. 'terminal', 'process', 'decision', 'flow'")
    color_name: Literal["otblue", "otorange", "otteal", "otpurple", "otgray"] = Field(..., description="OpenTikZ palette color name")


class GenericOperation(BaseModel):
    op: str = Field(..., description="Operation identifier")
    params: Dict[str, Any] = Field(default_factory=dict, description="Arbitrary operation parameters")


OperationItem = Union[SetLabel, SetParameter, AddProcessStep, AddDecision, ChangeShape, AddIOStep, Recolor, GenericOperation]


class OperationList(BaseModel):
    template_name: str = Field("flowchart", description="Target template name")
    operations: List[OperationItem] = Field(default_factory=list, description="Ordered list of edits to apply to the template")
