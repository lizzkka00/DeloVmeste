from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt

from flask import request, jsonify, g, current_app

from app.repositories.users import get_user_by_id


def create_access_token(user):
    """Создание JWT для пользователя."""

    now = datetime.now(timezone.utc)

    payload = {
        "user_id": user.id,
        "exp": now + timedelta(hours=24),
        "iat": now
    }

    token = jwt.encode(
        payload,
        current_app.config["SECRET_KEY"],
        algorithm="HS256"
    )

    return token


def token_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):

        auth_header = request.headers.get("Authorization", "")

        if not auth_header.startswith("Bearer "):
            return jsonify({
                "success": False,
                "message": "Требуется токен авторизации"
            }), 401

        token = auth_header.split(" ", 1)[1].strip()

        if not token:
            return jsonify({
                "success": False,
                "message": "Пустой токен авторизации"
            }), 401

        try:
            payload = jwt.decode(
                token,
                current_app.config["SECRET_KEY"],
                algorithms=["HS256"]
            )

            user_id = payload.get("user_id")

            if user_id is None:
                return jsonify({
                    "success": False,
                    "message": "Некорректный токен"
                }), 401

            user = get_user_by_id(user_id)

            if user is None:
                return jsonify({
                    "success": False,
                    "message": "Пользователь не найден"
                }), 401

            g.jwt_user = user

        except jwt.ExpiredSignatureError:
            return jsonify({
                "success": False,
                "message": "Срок действия токена истёк"
            }), 401

        except jwt.InvalidTokenError:
            return jsonify({
                "success": False,
                "message": "Недействительный токен"
            }), 401

        return func(*args, **kwargs)

    return wrapper