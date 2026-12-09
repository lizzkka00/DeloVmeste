from types import SimpleNamespace
from unittest.mock import patch

import jwt


def make_token(app, user_id=1):
    return jwt.encode(
        {"user_id": user_id},
        app.config["SECRET_KEY"],
        algorithm="HS256"
    )


def test_api_requires_authorization(client):
    response = client.get("/api/projects/1/tasks")

    assert response.status_code == 401


def test_api_project_access_denied(client, app):
    token = make_token(app)

    worker = SimpleNamespace(
        id=1,
        role="worker"
    )

    project = SimpleNamespace(
        id=1,
        manager_id=2
    )

    with patch(
        "app.security.jwt.get_user_by_id",
        return_value=worker
    ), patch(
        "app.routes.workspace.get_project_by_id",
        return_value=project
    ), patch(
        "app.routes.workspace.user_has_tasks_in_project",
        return_value=False
    ):
        response = client.get(
            "/api/projects/1/tasks",
            headers={
                "Authorization": f"Bearer {token}"
            }
        )

    assert response.status_code == 403


def test_api_task_access_denied(client, app):
    token = make_token(app)

    worker = SimpleNamespace(
        id=1,
        role="worker"
    )

    project = SimpleNamespace(
        manager_id=2
    )

    task = SimpleNamespace(
        id=1,
        assignee_id=3,
        project=project
    )

    with patch(
        "app.security.jwt.get_user_by_id",
        return_value=worker
    ), patch(
        "app.routes.workspace.get_task_by_id",
        return_value=task
    ):
        response = client.put(
            "/api/tasks/1/status",
            json={"status": "done"},
            headers={
                "Authorization": f"Bearer {token}"
            }
        )

    assert response.status_code == 403


def test_api_task_status_update(client, app):
    token = make_token(app)

    worker = SimpleNamespace(
        id=1,
        role="worker",
        username="Worker"
    )

    assignee = SimpleNamespace(
        username="Worker"
    )

    project = SimpleNamespace(
        manager_id=2
    )

    task = SimpleNamespace(
        id=1,
        title="Test task",
        status="todo",
        assignee_id=1,
        assignee=assignee,
        project=project
    )

    with patch(
        "app.security.jwt.get_user_by_id",
        return_value=worker
    ), patch(
        "app.routes.workspace.get_task_by_id",
        return_value=task
    ), patch(
        "app.routes.workspace.update_task"
    ) as update_mock, patch(
        "app.routes.workspace.start_task_notification"
    ):
        response = client.put(
            "/api/tasks/1/status",
            json={"status": "done"},
            headers={
                "Authorization": f"Bearer {token}"
            }
        )

    assert response.status_code == 200
    assert response.json["success"] is True
    assert response.json["status"] == "done"

    update_mock.assert_called_once_with(task)


def test_create_task_success(client):
    manager = SimpleNamespace(
        id=1,
        role="manager",
        username="Manager"
    )

    worker = SimpleNamespace(
        id=2,
        role="worker",
        username="Worker"
    )

    project = SimpleNamespace(
        id=10,
        manager_id=1
    )

    def get_user(user_id):
        if user_id == 1:
            return manager
        if user_id == 2:
            return worker
        return None

    with patch(
        "app.routes.workspace.get_user_by_id",
        side_effect=get_user
    ), patch(
        "app.routes.workspace.get_project_by_id",
        return_value=project
    ), patch(
        "app.routes.workspace.repository_create_task"
    ) as create_mock, patch(
        "app.routes.workspace.start_task_notification"
    ):
        with client.session_transaction() as session:
            session["user_id"] = 1

        response = client.post(
            "/projects/10/tasks/create",
            data={
                "title": "Test task",
                "description": "Task description",
                "assignee_id": "2",
                "priority": "high"
            }
        )

    assert response.status_code == 302

    create_mock.assert_called_once()

    created_task = create_mock.call_args[0][0]

    assert created_task.title == "Test task"
    assert created_task.description == "Task description"
    assert created_task.project_id == 10
    assert created_task.creator_id == 1
    assert created_task.assignee_id == 2
    assert created_task.priority == "high"
    assert created_task.status == "todo"


def test_worker_cannot_create_task(client):
    worker = SimpleNamespace(
        id=2,
        role="worker"
    )

    with patch(
        "app.routes.workspace.get_user_by_id",
        return_value=worker
    ), patch(
        "app.routes.workspace.repository_create_task"
    ) as create_mock:
        with client.session_transaction() as session:
            session["user_id"] = 2

        response = client.post(
            "/projects/10/tasks/create",
            data={
                "title": "Forbidden task",
                "assignee_id": "2"
            }
        )

    assert response.status_code == 302
    create_mock.assert_not_called()