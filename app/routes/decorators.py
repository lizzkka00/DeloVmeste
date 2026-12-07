from functools import wraps

from flask import session, redirect, url_for, flash

from app import db
from app.models import User


def get_current_user():
    user_id = session.get("user_id")

    if not user_id:
        return None

    user = db.session.get(User, user_id)

    if not user:
        session.clear()

    return user


def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        user = get_current_user()

        if not user:
            flash("Для доступа необходимо авторизоваться.", "error")
            return redirect(url_for("auth.login"))

        return func(*args, **kwargs)

    return wrapper


def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        user = get_current_user()

        if not user:
            flash("Для доступа необходимо авторизоваться.", "error")
            return redirect(url_for("auth.login"))

        if user.role != "admin":
            flash("У вас нет доступа к этой странице.", "error")
            return redirect(url_for("index"))

        return func(*args, **kwargs)

    return wrapper