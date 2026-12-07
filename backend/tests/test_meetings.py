import io
from unittest.mock import patch


def test_meeting_crud_and_ownership(client, auth_headers, other_auth_headers, tmp_path):
    with patch("app.core.config.settings.UPLOAD_DIR", str(tmp_path)):
        file_content = b"fake-audio-bytes"
        upload_resp = client.post(
            "/api/v1/meetings",
            headers=auth_headers,
            data={"title": "Sprint Planning"},
            files={"file": ("sprint.mp3", io.BytesIO(file_content), "audio/mpeg")},
        )
        assert upload_resp.status_code in (200, 201)
        meeting = upload_resp.json()
        meeting_id = meeting["id"]
        assert meeting["title"] == "Sprint Planning"

        # List meetings for owner
        list_resp = client.get("/api/v1/meetings", headers=auth_headers)
        assert list_resp.status_code == 200
        items = list_resp.json()["items"]
        assert any(m["id"] == meeting_id for m in items)

        # Other user cannot see or access this meeting
        other_list = client.get("/api/v1/meetings", headers=other_auth_headers)
        assert other_list.status_code == 200
        assert all(m["id"] != meeting_id for m in other_list.json()["items"])

        other_detail = client.get(f"/api/v1/meetings/{meeting_id}", headers=other_auth_headers)
        assert other_detail.status_code in (403, 404)

        # Owner can retrieve details
        detail_resp = client.get(f"/api/v1/meetings/{meeting_id}", headers=auth_headers)
        assert detail_resp.status_code == 200
        assert detail_resp.json()["id"] == meeting_id

        # Owner can delete
        del_resp = client.delete(f"/api/v1/meetings/{meeting_id}", headers=auth_headers)
        assert del_resp.status_code in (200, 204)

        after_del = client.get(f"/api/v1/meetings/{meeting_id}", headers=auth_headers)
        assert after_del.status_code == 404


def test_meeting_upload_rejects_invalid_extension(client, auth_headers):
    resp = client.post(
        "/api/v1/meetings",
        headers=auth_headers,
        data={"title": "Bad File"},
        files={"file": ("malware.exe", io.BytesIO(b"MZ"), "application/octet-stream")},
    )
    assert resp.status_code in (400, 415, 422)
