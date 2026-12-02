import io
import os

import pytest

from app import create_app, db
from app.models import User, Project, Task, TaskAttachment


@pytest.fixture
def app(tmp_path):

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret-key",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
    })

    # Переносим тестовые файлы во временную папку.
    # Настоящая папка uploads не затрагивается.
    app.root_path = str(tmp_path)

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


# =====================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# =====================================

def create_user(role, email):

    user = User(
        username=email.split("@")[0],
        email=email,
        role=role
    )

    user.set_password("password123")

    db.session.add(user)
    db.session.commit()

    return user


def create_project(manager):

    project = Project(
        name="Тестовый проект",
        description="Описание",
        manager_id=manager.id
    )

    db.session.add(project)
    db.session.commit()

    return project


def create_task(project, manager, worker):

    task = Task(
        title="Тестовая задача",
        description="Описание задачи",
        project_id=project.id,
        creator_id=manager.id,
        assignee_id=worker.id
    )

    db.session.add(task)
    db.session.commit()

    return task


def login_as(client, user_id):

    with client.session_transaction() as session:
        session["user_id"] = user_id


def create_test_attachment(task, user, filename="test.txt"):

    stored_filename = "test_file.txt"

    attachment = TaskAttachment(
        original_filename=filename,
        stored_filename=stored_filename,
        task_id=task.id,
        user_id=user.id
    )

    db.session.add(attachment)
    db.session.commit()

    upload_folder = os.path.join(
        __import__("flask").current_app.root_path,
        "uploads",
        "tasks"
    )

    os.makedirs(upload_folder, exist_ok=True)

    with open(
        os.path.join(upload_folder, stored_filename),
        "wb"
    ) as file:
        file.write(b"Test file content")

    return attachment


# =====================================
# ЗАГРУЗКА ФАЙЛОВ
# =====================================

def test_worker_can_upload_file(client, app):

    with app.app_context():

        manager = create_user(
            "manager",
            "manager@test.com"
        )

        worker = create_user(
            "worker",
            "worker@test.com"
        )

        project = create_project(manager)

        task = create_task(
            project,
            manager,
            worker
        )

        task_id = task.id
        worker_id = worker.id

    login_as(client, worker_id)

    response = client.post(
        f"/tasks/{task_id}/attachments",
        data={
            "file": (
                io.BytesIO(b"Hello CRM!"),
                "document.txt"
            )
        },
        content_type="multipart/form-data"
    )

    assert response.status_code == 302

    with app.app_context():

        attachment = TaskAttachment.query.filter_by(
            original_filename="document.txt"
        ).first()

        assert attachment is not None
        assert attachment.task_id == task_id
        assert attachment.user_id == worker_id


def test_manager_can_upload_file(client, app):

    with app.app_context():

        manager = create_user(
            "manager",
            "manager@test.com"
        )

        worker = create_user(
            "worker",
            "worker@test.com"
        )

        project = create_project(manager)

        task = create_task(
            project,
            manager,
            worker
        )

        task_id = task.id
        manager_id = manager.id

    login_as(client, manager_id)

    response = client.post(
        f"/tasks/{task_id}/attachments",
        data={
            "file": (
                io.BytesIO(b"Manager document"),
                "report.pdf"
            )
        },
        content_type="multipart/form-data"
    )

    assert response.status_code == 302

    with app.app_context():

        assert TaskAttachment.query.count() == 1


def test_unsupported_file_format_rejected(client, app):

    with app.app_context():

        manager = create_user(
            "manager",
            "manager@test.com"
        )

        worker = create_user(
            "worker",
            "worker@test.com"
        )

        project = create_project(manager)

        task = create_task(
            project,
            manager,
            worker
        )

        task_id = task.id
        worker_id = worker.id

    login_as(client, worker_id)

    response = client.post(
        f"/tasks/{task_id}/attachments",
        data={
            "file": (
                io.BytesIO(b"malicious content"),
                "program.exe"
            )
        },
        content_type="multipart/form-data"
    )

    assert response.status_code == 302

    with app.app_context():

        assert TaskAttachment.query.count() == 0


def test_worker_cannot_upload_to_another_task(client, app):

    with app.app_context():

        manager = create_user(
            "manager",
            "manager@test.com"
        )

        worker1 = create_user(
            "worker",
            "worker1@test.com"
        )

        worker2 = create_user(
            "worker",
            "worker2@test.com"
        )

        project = create_project(manager)

        task = create_task(
            project,
            manager,
            worker1
        )

        task_id = task.id
        worker2_id = worker2.id

    login_as(client, worker2_id)

    response = client.post(
        f"/tasks/{task_id}/attachments",
        data={
            "file": (
                io.BytesIO(b"Forbidden"),
                "secret.txt"
            )
        },
        content_type="multipart/form-data"
    )

    assert response.status_code == 302

    with app.app_context():

        assert TaskAttachment.query.count() == 0


# =====================================
# СКАЧИВАНИЕ ФАЙЛОВ
# =====================================

def test_user_can_download_attachment(client, app):

    with app.app_context():

        manager = create_user(
            "manager",
            "manager@test.com"
        )

        worker = create_user(
            "worker",
            "worker@test.com"
        )

        project = create_project(manager)

        task = create_task(
            project,
            manager,
            worker
        )

        attachment = create_test_attachment(
            task,
            worker
        )

        attachment_id = attachment.id
        worker_id = worker.id

    login_as(client, worker_id)

    response = client.get(
        f"/attachments/{attachment_id}/download"
    )

    assert response.status_code == 200
    assert response.data == b"Test file content"
    assert "test.txt" in response.headers["Content-Disposition"]


def test_another_worker_cannot_download_attachment(client, app):

    with app.app_context():

        manager = create_user(
            "manager",
            "manager@test.com"
        )

        worker1 = create_user(
            "worker",
            "worker1@test.com"
        )

        worker2 = create_user(
            "worker",
            "worker2@test.com"
        )

        project = create_project(manager)

        task = create_task(
            project,
            manager,
            worker1
        )

        attachment = create_test_attachment(
            task,
            worker1
        )

        attachment_id = attachment.id
        worker2_id = worker2.id

    login_as(client, worker2_id)

    response = client.get(
        f"/attachments/{attachment_id}/download"
    )

    assert response.status_code == 302


def test_download_requires_login(client, app):

    response = client.get(
        "/attachments/1/download"
    )

    assert response.status_code == 302


def test_download_nonexistent_attachment(client, app):

    with app.app_context():

        manager = create_user(
            "manager",
            "manager@test.com"
        )

        manager_id = manager.id

    login_as(client, manager_id)

    response = client.get(
        "/attachments/99999/download"
    )

    assert response.status_code == 302