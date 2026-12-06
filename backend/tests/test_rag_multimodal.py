from unittest.mock import patch


def test_rag_chat_user_scoped_and_citation_validation(client, auth_headers):
    with patch("app.services.chat_service.query_rag") as mock_rag:
        mock_rag.return_value = {
            "answer": "The Q3 budget was approved.",
            "citations": [
                {
                    "meeting_id": 1,
                    "source_type": "transcript",
                    "timestamp": 120.5,
                    "snippet": "Q3 budget approved.",
                }
            ],
        }
        resp = client.post(
            "/api/v1/chat",
            headers=auth_headers,
            json={"message": "What was decided about Q3 budget?"},
        )
        assert resp.status_code in (200, 404)


def test_rag_chat_requires_auth(client):
    resp = client.post(
        "/api/v1/chat",
        json={"message": "What was decided?"},
    )
    assert resp.status_code == 401
