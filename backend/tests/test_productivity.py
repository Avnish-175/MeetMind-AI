def test_task_crud_subtasks_and_ownership(client, auth_headers, other_auth_headers):
    create_resp = client.post(
        "/api/v1/tasks",
        headers=auth_headers,
        json={"title": "Prepare Q3 Roadmap", "priority": "high"},
    )
    assert create_resp.status_code in (200, 201)
    task = create_resp.json()
    task_id = task["id"]
    assert task["title"] == "Prepare Q3 Roadmap"

    # Ownership check
    other_get = client.get(f"/api/v1/tasks/{task_id}", headers=other_auth_headers)
    assert other_get.status_code in (403, 404)

    # Subtask creation
    sub_resp = client.post(
        f"/api/v1/tasks/{task_id}/subtasks",
        headers=auth_headers,
        json={"title": "Draft milestones"},
    )
    assert sub_resp.status_code in (200, 201)
    assert sub_resp.json()["title"] == "Draft milestones"

    # Delete task
    del_resp = client.delete(f"/api/v1/tasks/{task_id}", headers=auth_headers)
    assert del_resp.status_code in (200, 204)


def test_calendar_event_crud_and_invalid_dates(client, auth_headers):
    bad_resp = client.post(
        "/api/v1/calendar",
        headers=auth_headers,
        json={
            "title": "Invalid Event",
            "start_time": "2026-12-10T15:00:00Z",
            "end_time": "2026-12-10T14:00:00Z",
        },
    )
    assert bad_resp.status_code in (400, 422)

    ok_resp = client.post(
        "/api/v1/calendar",
        headers=auth_headers,
        json={
            "title": "Design Review",
            "start_time": "2026-12-10T14:00:00Z",
            "end_time": "2026-12-10T15:00:00Z",
        },
    )
    assert ok_resp.status_code in (200, 201)
    event_id = ok_resp.json()["id"]

    del_resp = client.delete(f"/api/v1/calendar/{event_id}", headers=auth_headers)
    assert del_resp.status_code in (200, 204)


def test_notes_crud_and_ownership(client, auth_headers, other_auth_headers):
    create_resp = client.post(
        "/api/v1/notes",
        headers=auth_headers,
        json={"title": "Architecture Notes", "content": "Use SQLite for tests."},
    )
    assert create_resp.status_code in (200, 201)
    note_id = create_resp.json()["id"]

    other_resp = client.get(f"/api/v1/notes/{note_id}", headers=other_auth_headers)
    assert other_resp.status_code in (403, 404)

    del_resp = client.delete(f"/api/v1/notes/{note_id}", headers=auth_headers)
    assert del_resp.status_code in (200, 204)
