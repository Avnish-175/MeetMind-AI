from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AgentChatRequest(BaseModel):
    """Request payload for sending a message in Agent Mode."""

    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: int | None = Field(default=None, gt=0)

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Message cannot be blank.")
        return stripped


class ToolExecutionTrace(BaseModel):
    """Trace of a single read tool executed during an agent turn."""

    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: Literal["success", "error"]
    summary: str
    result: Any = None


class PendingActionResponse(BaseModel):
    """API representation of a database-backed pending write action."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    conversation_id: int | None
    tool_name: str
    action_summary: str
    arguments: dict[str, Any]
    approval_status: str
    execution_status: str
    execution_result: dict[str, Any] | None = None
    error_message: str | None = None
    expires_at: datetime
    approved_at: datetime | None = None
    executed_at: datetime | None = None
    created_at: datetime


class AgentChatResponse(BaseModel):
    """Response returned by the agentic workflow endpoint."""

    conversation_id: int
    answer: str
    tool_executions: list[ToolExecutionTrace] = Field(default_factory=list)
    pending_actions: list[PendingActionResponse] = Field(default_factory=list)
    needs_clarification: bool = False


class AgentActionDecisionResponse(BaseModel):
    """Response returned after approving or rejecting a pending agent action."""

    action: PendingActionResponse
    message: str
