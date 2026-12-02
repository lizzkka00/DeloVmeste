from functools import wraps

from flask import session, redirect, url_for, flash
from app.models import User


def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):

        user_id = session.get("user_id")

        if not user_id:
            return redirect(url_for("auth.login"))

        user = User.query.get(user_id)

        if not user or user.role != "admin":
            flash("У вас нет доступа к этой странице", "error")
            return redirect(url_for("index"))

        return func(*args, **kwargs)

    return wrapper