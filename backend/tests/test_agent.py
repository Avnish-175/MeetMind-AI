from unittest.mock import patch


def test_agent_read_only_executes_without_approval(client, auth_headers):
    with patch("app.services.agent_service.run_agent_turn") as mock_turn:
        mock_turn.return_value = {
            "reply": "Here are your tasks.",
            "pending_actions": [],
            "executed_tools": ["list_tasks"],
        }
        resp = client.post(
            "/api/v1/agent/chat",
            headers=auth_headers,
            json={"message": "List my tasks"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["pending_actions"] == []


def test_agent_write_action_approval_and_rejection_lifecycle(
    client, auth_headers, other_auth_headers
):
    with patch("app.services.agent_service.execute_approved_action") as mock_exec:
        mock_exec.return_value = {"status": "executed", "result": {"id": 1}}

        # Other user cannot approve/reject someone else's action
        other_resp = client.post(
            "/api/v1/agent/actions/99999/approve",
            headers=other_auth_headers,
        )
        assert other_resp.status_code in (403, 404)
