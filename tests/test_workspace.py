import pytest

from app import create_app, db
from app.models import User, Project, Task, Comment
from app.security.jwt import create_access_token


@pytest.fixture
def app():

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret-key",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
    })

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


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
        description="Проект для автоматического тестирования",
        manager_id=manager.id
    )

    db.session.add(project)
    db.session.commit()

    return project


def create_task(project, creator, assignee):

    task = Task(
        title="Тестовая задача",
        description="Описание тестовой задачи",
        project_id=project.id,
        creator_id=creator.id,
        assignee_id=assignee.id,
        status="todo",
        priority="medium"
    )

    db.session.add(task)
    db.session.commit()

    return task


def login_as(client, user_id):

    with client.application.app_context():

        user = db.session.get(User, user_id)

        assert user is not None, "Пользователь для авторизации не найден"

        token = create_access_token(user)

    with client.session_transaction() as session:
        session["user_id"] = user_id
        session["api_token"] = token

    client.environ_base["HTTP_AUTHORIZATION"] = f"Bearer {token}"


# =====================================
# СОЗДАНИЕ ПРОЕКТОВ
# =====================================

def test_manager_can_create_project(client, app):

    with app.app_context():

        manager = create_user(
            "manager",
            "manager@test.com"
        )

        manager_id = manager.id

    login_as(client, manager_id)

    response = client.post(
        "/projects/create",
        data={
            "name": "Новый проект",
            "description": "Описание проекта"
        }
    )

    assert response.status_code == 302

    with app.app_context():

        project = Project.query.filter_by(
            name="Новый проект"
        ).first()

        assert project is not None
        assert project.manager_id == manager_id


def test_worker_cannot_create_project(client, app):

    with app.app_context():

        worker = create_user(
            "worker",
            "worker@test.com"
        )

        worker_id = worker.id

    login_as(client, worker_id)

    client.post(
        "/projects/create",
        data={
            "name": "Запрещённый проект"
        }
    )

    with app.app_context():

        assert Project.query.count() == 0


def test_project_requires_name(client, app):

    with app.app_context():

        manager = create_user(
            "manager",
            "manager@test.com"
        )

        manager_id = manager.id

    login_as(client, manager_id)

    client.post(
        "/projects/create",
        data={
            "name": "",
            "description": "Описание"
        }
    )

    with app.app_context():

        assert Project.query.count() == 0


# =====================================
# СОЗДАНИЕ ЗАДАЧ
# =====================================

def test_manager_can_create_task(client, app):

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

        manager_id = manager.id
        worker_id = worker.id
        project_id = project.id

    login_as(client, manager_id)

    response = client.post(
        f"/projects/{project_id}/tasks/create",
        data={
            "title": "Новая задача",
            "description": "Описание",
            "assignee_id": str(worker_id),
            "priority": "high"
        }
    )

    assert response.status_code == 302

    with app.app_context():

        task = Task.query.filter_by(
            title="Новая задача"
        ).first()

        assert task is not None
        assert task.assignee_id == worker_id
        assert task.creator_id == manager_id
        assert task.priority == "high"
        assert task.status == "todo"


def test_worker_cannot_create_task(client, app):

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

        worker_id = worker.id
        project_id = project.id

    login_as(client, worker_id)

    client.post(
        f"/projects/{project_id}/tasks/create",
        data={
            "title": "Запрещённая задача",
            "assignee_id": str(worker_id)
        }
    )

    with app.app_context():

        assert Task.query.count() == 0


def test_task_requires_valid_assignee(client, app):

    with app.app_context():

        manager = create_user(
            "manager",
            "manager@test.com"
        )

        project = create_project(manager)

        manager_id = manager.id
        project_id = project.id

    login_as(client, manager_id)

    client.post(
        f"/projects/{project_id}/tasks/create",
        data={
            "title": "Задача без исполнителя",
            "assignee_id": "99999"
        }
    )

    with app.app_context():

        assert Task.query.count() == 0


def test_task_rejects_invalid_priority(client, app):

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

        manager_id = manager.id
        worker_id = worker.id
        project_id = project.id

    login_as(client, manager_id)

    client.post(
        f"/projects/{project_id}/tasks/create",
        data={
            "title": "Задача",
            "assignee_id": str(worker_id),
            "priority": "urgent"
        }
    )

    with app.app_context():

        assert Task.query.count() == 0


# =====================================
# ИЗМЕНЕНИЕ СТАТУСА KANBAN
# =====================================

def test_worker_can_change_assigned_task_status(client, app):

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

    response = client.put(
        f"/api/tasks/{task_id}/status",
        json={
            "status": "in_progress"
        }
    )

    assert response.status_code == 200
    assert response.json["success"] is True

    with app.app_context():

        task = db.session.get(Task, task_id)

        assert task.status == "in_progress"


def test_worker_cannot_change_another_worker_task(client, app):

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

    response = client.put(
        f"/api/tasks/{task_id}/status",
        json={
            "status": "done"
        }
    )

    assert response.status_code == 403

    with app.app_context():

        task = db.session.get(Task, task_id)

        assert task.status == "todo"


def test_invalid_task_status_is_rejected(client, app):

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

    response = client.put(
        f"/api/tasks/{task_id}/status",
        json={
            "status": "invalid_status"
        }
    )

    assert response.status_code == 400


def test_status_api_requires_login(client, app):

    response = client.put(
        "/api/tasks/1/status",
        json={
            "status": "done"
        }
    )

    assert response.status_code == 401


# =====================================
# КОММЕНТАРИИ
# =====================================

def test_worker_can_add_comment(client, app):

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
        f"/tasks/{task_id}/comments",
        data={
            "text": "Мой первый комментарий"
        }
    )

    assert response.status_code == 302

    with app.app_context():

        comment = Comment.query.filter_by(
            text="Мой первый комментарий"
        ).first()

        assert comment is not None
        assert comment.user_id == worker_id


def test_empty_comment_is_rejected(client, app):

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

    client.post(
        f"/tasks/{task_id}/comments",
        data={
            "text": "   "
        }
    )

    with app.app_context():

        assert Comment.query.count() == 0


def test_comment_too_long_is_rejected(client, app):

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

    client.post(
        f"/tasks/{task_id}/comments",
        data={
            "text": "А" * 2001
        }
    )

    with app.app_context():

        assert Comment.query.count() == 0