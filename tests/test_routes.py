import pytest

from app import create_app, db
from app.models import User


@pytest.fixture
def app():

    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret-key",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
    })

    # Добавляем тестовый маршрут главной страницы.
    # Он нужен для проверки перенаправления после входа.
    if "index" not in app.view_functions:
        app.add_url_rule(
            "/",
            endpoint="index",
            view_func=lambda: "Главная страница CRM"
        )

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):

    return app.test_client()


# =====================================
# ПРОВЕРКА СУЩЕСТВОВАНИЯ РАЗДЕЛОВ
# =====================================

def test_analytics_requires_login(client):

    response = client.get("/analytics")

    assert response.status_code == 302


def test_ai_requires_login(client):

    response = client.get("/ai")

    assert response.status_code == 302


def test_analytics_page_exists(client):

    response = client.get("/analytics")

    assert response.status_code != 404


def test_ai_page_exists(client):

    response = client.get("/ai")

    assert response.status_code != 404


# =====================================
# РЕГИСТРАЦИЯ
# =====================================

def test_register_first_user(client, app):

    response = client.post(
        "/register",
        data={
            "username": "admin",
            "email": "admin@test.com",
            "password": "password123"
        },
        follow_redirects=True
    )

    assert response.status_code == 200

    with app.app_context():

        user = User.query.filter_by(
            email="admin@test.com"
        ).first()

        assert user is not None
        assert user.username == "admin"
        assert user.role == "admin"
        assert user.check_password("password123")


def test_register_second_user(client, app):

    client.post(
        "/register",
        data={
            "username": "admin",
            "email": "admin@test.com",
            "password": "password123"
        }
    )

    client.post(
        "/register",
        data={
            "username": "worker",
            "email": "worker@test.com",
            "password": "password123"
        }
    )

    with app.app_context():

        worker = User.query.filter_by(
            email="worker@test.com"
        ).first()

        assert worker is not None
        assert worker.role == "worker"


def test_register_duplicate_email(client, app):

    client.post(
        "/register",
        data={
            "username": "admin",
            "email": "admin@test.com",
            "password": "password123"
        }
    )

    response = client.post(
        "/register",
        data={
            "username": "another",
            "email": "admin@test.com",
            "password": "password456"
        },
        follow_redirects=True
    )

    assert response.status_code == 200

    with app.app_context():

        assert User.query.filter_by(
            email="admin@test.com"
        ).count() == 1


def test_register_short_password(client, app):

    response = client.post(
        "/register",
        data={
            "username": "user",
            "email": "user@test.com",
            "password": "123"
        },
        follow_redirects=True
    )

    assert response.status_code == 200

    with app.app_context():

        assert User.query.count() == 0


def test_register_empty_fields(client, app):

    response = client.post(
        "/register",
        data={
            "username": "",
            "email": "",
            "password": ""
        },
        follow_redirects=True
    )

    assert response.status_code == 200

    with app.app_context():

        assert User.query.count() == 0


# =====================================
# АВТОРИЗАЦИЯ
# =====================================

def test_login_success(client, app):

    client.post(
        "/register",
        data={
            "username": "admin",
            "email": "admin@test.com",
            "password": "password123"
        }
    )

    response = client.post(
        "/login",
        data={
            "email": "admin@test.com",
            "password": "password123"
        }
    )

    assert response.status_code == 302

    with client.session_transaction() as session:

        assert session.get("user_id") is not None


def test_login_wrong_password(client):

    response = client.post(
        "/login",
        data={
            "email": "unknown@test.com",
            "password": "wrongpassword"
        },
        follow_redirects=True
    )

    assert response.status_code == 200

    with client.session_transaction() as session:

        assert session.get("user_id") is None


def test_login_email_case_insensitive(client, app):

    client.post(
        "/register",
        data={
            "username": "admin",
            "email": "admin@test.com",
            "password": "password123"
        }
    )

    response = client.post(
        "/login",
        data={
            "email": "ADMIN@TEST.COM",
            "password": "password123"
        }
    )

    assert response.status_code == 302


# =====================================
# ВЫХОД ИЗ АККАУНТА
# =====================================

def test_logout(client, app):

    client.post(
        "/register",
        data={
            "username": "admin",
            "email": "admin@test.com",
            "password": "password123"
        }
    )

    client.post(
        "/login",
        data={
            "email": "admin@test.com",
            "password": "password123"
        }
    )

    response = client.get("/logout")

    assert response.status_code == 302

    with client.session_transaction() as session:

        assert session.get("user_id") is None