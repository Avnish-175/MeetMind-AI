from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch


def test_rag_conversation_and_message_with_citations(client, auth_headers):
    conv_resp = client.post(
        "/api/v1/chat/conversations",
        headers=auth_headers,
        json={"title": "Q3 Planning Chat"},
    )
    assert conv_resp.status_code == 201
    conversation_id = conv_resp.json()["id"]

    mock_assistant_msg = {
        "id": 2,
        "conversation_id": conversation_id,
        "role": "assistant",
        "content": "The Q3 budget was approved at 02:00.",
        "mode": "meeting",
        "meeting_id": 1,
        "citations": [
            {
                "citation_type": "transcript",
                "meeting_id": 1,
                "meeting_title": "Q3 Planning",
                "excerpt": "Q3 budget approved.",
                "start_time": 120.0,
                "end_time": 125.0,
                "similarity_score": 0.92,
            }
        ],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    with patch(
        "app.api.routes.chat.send_user_message_and_generate_response",
        new=AsyncMock(return_value=mock_assistant_msg),
    ) as mock_send:
        msg_resp = client.post(
            f"/api/v1/chat/conversations/{conversation_id}/messages",
            headers=auth_headers,
            json={
                "content": "What was decided about the Q3 budget?",
                "mode": "meeting",
                "meeting_id": 1,
            },
        )

    assert msg_resp.status_code == 201
    data = msg_resp.json()
    assert data["role"] == "assistant"
    assert data["mode"] == "meeting"
    assert data["meeting_id"] == 1
    assert "Q3 budget" in data["content"]
    assert len(data["citations"]) == 1
    assert data["citations"][0]["citation_type"] == "transcript"
    assert data["citations"][0]["meeting_id"] == 1
    assert data["citations"][0]["excerpt"] == "Q3 budget approved."
    mock_send.assert_awaited_once()


def test_rag_conversation_ownership_isolation(client, auth_headers, other_auth_headers):
    conv_resp = client.post(
        "/api/v1/chat/conversations",
        headers=auth_headers,
        json={"title": "Private Conversation"},
    )
    assert conv_resp.status_code == 201
    conversation_id = conv_resp.json()["id"]

    other_get = client.get(
        f"/api/v1/chat/conversations/{conversation_id}",
        headers=other_auth_headers,
    )
    assert other_get.status_code == 404


def test_rag_chat_requires_auth(client):
    conv_resp = client.post(
        "/api/v1/chat/conversations",
        json={"title": "Unauthorized"},
    )
    assert conv_resp.status_code == 401

    msg_resp = client.post(
        "/api/v1/chat/conversations/1/messages",
        json={"content": "What was decided?"},
    )
    assert msg_resp.status_code == 401
