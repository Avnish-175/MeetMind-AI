from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.ai.agent_service import run_agent_turn
from app.ai.tool_executor import (
    approve_and_execute_pending_action,
    reject_pending_action,
)
from app.api.dependencies.auth import get_current_user
from app.database.dependencies import get_db
from app.models.pending_agent_action import PendingAgentAction
from app.models.user import User
from app.schemas.agent import (
    AgentActionDecisionResponse,
    AgentChatRequest,
    AgentChatResponse,
    PendingActionResponse,
)

router = APIRouter(prefix="/api/v1/agent", tags=["Agent"])


@router.post(
    "/chat",
    response_model=AgentChatResponse,
    status_code=status.HTTP_200_OK,
)
async def agent_chat(
    payload: AgentChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentChatResponse:
    """Run an agentic turn with controlled read tools and approval-gated write tools."""
    return await run_agent_turn(
        db=db,
        user_id=current_user.id,
        message=payload.message,
        conversation_id=payload.conversation_id,
    )


@router.get(
    "/actions/pending",
    response_model=list[PendingActionResponse],
    status_code=status.HTTP_200_OK,
)
def list_pending_actions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PendingActionResponse]:
    """List pending approval actions belonging to the authenticated user."""
    rows = (
        db.query(PendingAgentAction)
        .filter(
            PendingAgentAction.user_id == current_user.id,
            PendingAgentAction.approval_status == "pending",
        )
        .order_by(PendingAgentAction.created_at.desc())
        .limit(20)
        .all()
    )
    return [PendingActionResponse.model_validate(r) for r in rows]


@router.post(
    "/actions/{action_id}/approve",
    response_model=AgentActionDecisionResponse,
    status_code=status.HTTP_200_OK,
)
def approve_action(
    action_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentActionDecisionResponse:
    """Approve and execute a pending write action once."""
    action = approve_and_execute_pending_action(
        db=db, user_id=current_user.id, action_id=action_id
    )
    return AgentActionDecisionResponse(
        action=PendingActionResponse.model_validate(action),
        message=f"Approved and executed: {action.action_summary}",
    )


@router.post(
    "/actions/{action_id}/reject",
    response_model=AgentActionDecisionResponse,
    status_code=status.HTTP_200_OK,
)
def reject_action(
    action_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentActionDecisionResponse:
    """Reject a pending write action."""
    action = reject_pending_action(
        db=db, user_id=current_user.id, action_id=action_id
    )
    return AgentActionDecisionResponse(
        action=PendingActionResponse.model_validate(action),
        message=f"Rejected: {action.action_summary}",
    )
