from enum import StrEnum, auto
from uuid import uuid4

from pydantic import BaseModel, Field


class FailureMode(StrEnum):
    NONE = "NONE"
    INVALID_JSON = "INVALID_JSON"
    MAX_TURNS = "MAX_TURNS"
    TOOL_TIMEOUT = "TOOL_TIMEOUT"
    RUNTIME_ERROR = "RUNTIME_ERROR"

class SpanType(StrEnum):
    LLM = auto() # "llm"
    TOOL = auto() # "tool"
    
# data transfer object
class Span(BaseModel):
    # default_factory passes the function itself to Pydantic --> invokes it fresh for every new Span() instance
    span_id: str = Field(default_factory=lambda:str(uuid4()))
    # leave this field empty -> makes it a required field -> require passing 'run_id'
    run_id: str
    step_idx: int = Field(ge=0)
    span_type: SpanType
    input_json: str = "{}"
    output_json: str = "{}"
    latency_ms: float = Field(default=0.0, ge=0.0)
    error: str | None = None

class Run(BaseModel):
    run_id: str = Field(default_factory=lambda:str(uuid4()))
    # required fields!
    config_name: str
    model: str
    pass_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    total_latency_ms: float = Field(default=0.0, ge=0.0)
    total_tokens: int = Field(default=0, ge=0)
    failure_mode: FailureMode = Field(default=FailureMode.NONE)