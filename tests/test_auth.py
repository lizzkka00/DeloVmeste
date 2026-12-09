from types import SimpleNamespace
from unittest.mock import patch


def test_login_success(client):
    user = SimpleNamespace(
        id=1,
        email="test@example.com",
        check_password=lambda password: password == "password123"
    )

    with patch(
        "app.routes.auth.get_user_by_email",
        return_value=user
    ), patch(
        "app.routes.auth.create_access_token",
        return_value="test-token"
    ):
        response = client.post(
            "/login",
            data={
                "email": "test@example.com",
                "password": "password123"
            }
        )

    assert response.status_code == 302

    with client.session_transaction() as session:
        assert session["user_id"] == 1
        assert session["api_token"] == "test-token"


def test_login_wrong_password(client):
    user = SimpleNamespace(
        id=1,
        email="test@example.com",
        check_password=lambda password: False
    )

    with patch(
        "app.routes.auth.get_user_by_email",
        return_value=user
    ):
        response = client.post(
            "/login",
            data={
                "email": "test@example.com",
                "password": "wrong-password"
            }
        )

    assert response.status_code == 200

    with client.session_transaction() as session:
        assert "user_id" not in session