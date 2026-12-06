from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

from app.models.pending_agent_action import PendingAgentAction


def _make_pending_action(
    db_session,
    user_id: int,
    tool_name: str = "create_task",
    action_summary: str = "Create task: Follow up",
    arguments: dict | None = None,
    expires_delta: timedelta = timedelta(minutes=15),
) -> PendingAgentAction:
    action = PendingAgentAction(
        user_id=user_id,
        tool_name=tool_name,
        action_summary=action_summary,
        arguments=arguments if arguments is not None else {"title": "Follow up", "priority": "Medium"},
        approval_status="pending",
        execution_status="not_executed",
        expires_at=datetime.now(timezone.utc) + expires_delta,
    )
    db_session.add(action)
    db_session.commit()
    db_session.refresh(action)
    return action


def test_agent_read_only_executes_without_approval(client, auth_headers):
    mock_result = {
        "reply": "You have 2 pending tasks.",
        "used_tools": ["list_tasks"],
        "pending_actions": [],
        "conversation_id": None,
    }
    with patch("app.api.routes.agent.run_agent_turn", new=AsyncMock(return_value=mock_result)):
        resp = client.post(
            "/api/v1/agent/chat",
            headers=auth_headers,
            json={"message": "List my tasks"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["reply"] == "You have 2 pending tasks."
    assert data["pending_actions"] == []
    assert data["used_tools"] == ["list_tasks"]


def test_write_action_remains_pending_before_approval(client, db_session, test_user, auth_headers):
    action = _make_pending_action(db_session, test_user.id)

    resp = client.get("/api/v1/agent/actions/pending", headers=auth_headers)
    assert resp.status_code == 200
    items = resp.json()
    assert any(item["id"] == action.id and item["approval_status"] == "pending" for item in items)


def test_approved_action_executes_successfully(client, db_session, test_user, auth_headers):
    action = _make_pending_action(db_session, test_user.id)

    with patch(
        "app.ai.tool_executor._execute_write_tool",
        return_value={"task_id": 42, "title": "Follow up"},
    ) as mock_exec:
        resp = client.post(f"/api/v1/agent/actions/{action.id}/approve", headers=auth_headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["action"]["approval_status"] == "approved"
    assert data["action"]["execution_status"] == "executed"
    assert data["action"]["execution_result"] == {"task_id": 42, "title": "Follow up"}
    mock_exec.assert_called_once()


def test_rejected_action_never_executes_and_persists(client, db_session, test_user, auth_headers):
    action = _make_pending_action(db_session, test_user.id)

    with patch("app.ai.tool_executor._execute_write_tool") as mock_exec:
        resp = client.post(f"/api/v1/agent/actions/{action.id}/reject", headers=auth_headers)

    assert resp.status_code == 200
    data = resp.json()
    assert data["action"]["approval_status"] == "rejected"
    assert data["action"]["execution_status"] == "not_executed"
    mock_exec.assert_not_called()

    db_session.refresh(action)
    assert action.approval_status == "rejected"
    assert action.execution_status == "not_executed"


def test_duplicate_approval_cannot_execute_twice(client, db_session, test_user, auth_headers):
    action = _make_pending_action(db_session, test_user.id)

    with patch(
        "app.ai.tool_executor._execute_write_tool",
        return_value={"task_id": 1},
    ) as mock_exec:
        first = client.post(f"/api/v1/agent/actions/{action.id}/approve", headers=auth_headers)
        assert first.status_code == 200

        second = client.post(f"/api/v1/agent/actions/{action.id}/approve", headers=auth_headers)
        assert second.status_code == 400
        mock_exec.assert_called_once()


def test_expired_action_cannot_execute(client, db_session, test_user, auth_headers):
    action = _make_pending_action(
        db_session,
        test_user.id,
        expires_delta=timedelta(minutes=-5),
    )

    with patch("app.ai.tool_executor._execute_write_tool") as mock_exec:
        resp = client.post(f"/api/v1/agent/actions/{action.id}/approve", headers=auth_headers)

    assert resp.status_code == 400
    mock_exec.assert_not_called()


def test_invalid_action_arguments_rejected_safely(client, db_session, test_user, auth_headers):
    action = _make_pending_action(
        db_session,
        test_user.id,
        tool_name="create_task",
        arguments={"title": ""},  # invalid empty title
    )

    resp = client.post(f"/api/v1/agent/actions/{action.id}/approve", headers=auth_headers)
    assert resp.status_code in (400, 422, 500)
    db_session.refresh(action)
    assert action.execution_status != "executed"


def test_other_user_cannot_approve_or_reject_action(
    client, db_session, test_user, other_auth_headers
):
    action = _make_pending_action(db_session, test_user.id)

    approve_resp = client.post(
        f"/api/v1/agent/actions/{action.id}/approve",
        headers=other_auth_headers,
    )
    assert approve_resp.status_code == 404

    reject_resp = client.post(
        f"/api/v1/agent/actions/{action.id}/reject",
        headers=other_auth_headers,
    )
    assert reject_resp.status_code == 404


def test_execution_failure_recorded_correctly(client, db_session, test_user, auth_headers):
    action = _make_pending_action(db_session, test_user.id)

    with patch(
        "app.ai.tool_executor._execute_write_tool",
        side_effect=RuntimeError("Simulated tool failure"),
    ):
        resp = client.post(f"/api/v1/agent/actions/{action.id}/approve", headers=auth_headers)

    assert resp.status_code == 500
    db_session.refresh(action)
    assert action.execution_status == "failed"
    assert "Simulated tool failure" in (action.error_message or "")
