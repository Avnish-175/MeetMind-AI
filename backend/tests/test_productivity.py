def test_task_crud_subtasks_and_ownership(client, auth_headers, other_auth_headers):
    create_resp = client.post(
        "/api/v1/tasks",
        headers=auth_headers,
        json={"title": "Prepare Q3 Roadmap", "priority": "High"},
    )
    assert create_resp.status_code == 201
    task = create_resp.json()
    task_id = task["id"]
    assert task["title"] == "Prepare Q3 Roadmap"
    assert task["priority"] == "High"

    # Ownership check
    other_get = client.get(f"/api/v1/tasks/{task_id}", headers=other_auth_headers)
    assert other_get.status_code == 404

    # Update task
    patch_resp = client.patch(
        f"/api/v1/tasks/{task_id}",
        headers=auth_headers,
        json={"status": "In Progress", "priority": "Urgent"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "In Progress"
    assert patch_resp.json()["priority"] == "Urgent"

    # Subtask creation & update
    sub_resp = client.post(
        f"/api/v1/tasks/{task_id}/subtasks",
        headers=auth_headers,
        json={"title": "Draft milestones"},
    )
    assert sub_resp.status_code == 201
    subtask_id = sub_resp.json()["id"]
    assert sub_resp.json()["title"] == "Draft milestones"

    sub_patch = client.patch(
        f"/api/v1/tasks/{task_id}/subtasks/{subtask_id}",
        headers=auth_headers,
        json={"is_completed": True},
    )
    assert sub_patch.status_code == 200
    assert sub_patch.json()["is_completed"] is True

    # Delete task
    del_resp = client.delete(f"/api/v1/tasks/{task_id}", headers=auth_headers)
    assert del_resp.status_code == 204


def test_calendar_event_crud_and_invalid_dates(client, auth_headers, other_auth_headers):
    bad_resp = client.post(
        "/api/v1/calendar/events",
        headers=auth_headers,
        json={
            "title": "Invalid Event",
            "start_datetime": "2026-12-10T15:00:00Z",
            "end_datetime": "2026-12-10T14:00:00Z",
        },
    )
    assert bad_resp.status_code == 422

    ok_resp = client.post(
        "/api/v1/calendar/events",
        headers=auth_headers,
        json={
            "title": "Design Review",
            "start_datetime": "2026-12-10T14:00:00Z",
            "end_datetime": "2026-12-10T15:00:00Z",
        },
    )
    assert ok_resp.status_code == 201
    event_id = ok_resp.json()["id"]
    assert ok_resp.json()["title"] == "Design Review"

    # Ownership check
    other_get = client.get(f"/api/v1/calendar/events/{event_id}", headers=other_auth_headers)
    assert other_get.status_code == 404

    # Update event
    patch_resp = client.patch(
        f"/api/v1/calendar/events/{event_id}",
        headers=auth_headers,
        json={"title": "Design Review v2", "location": "Room A"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["title"] == "Design Review v2"
    assert patch_resp.json()["location"] == "Room A"

    del_resp = client.delete(f"/api/v1/calendar/events/{event_id}", headers=auth_headers)
    assert del_resp.status_code == 204


def test_notes_crud_and_ownership(client, auth_headers, other_auth_headers):
    create_resp = client.post(
        "/api/v1/notes",
        headers=auth_headers,
        json={"title": "Architecture Notes", "content": "Use SQLite for tests."},
    )
    assert create_resp.status_code == 201
    note_id = create_resp.json()["id"]

    other_resp = client.get(f"/api/v1/notes/{note_id}", headers=other_auth_headers)
    assert other_resp.status_code == 404

    patch_resp = client.patch(
        f"/api/v1/notes/{note_id}",
        headers=auth_headers,
        json={"is_pinned": True, "content": "Updated content."},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["is_pinned"] is True
    assert patch_resp.json()["content"] == "Updated content."

    del_resp = client.delete(f"/api/v1/notes/{note_id}", headers=auth_headers)
    assert del_resp.status_code == 204
