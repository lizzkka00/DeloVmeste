from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)

from app import db
from app.models import User


auth = Blueprint("auth", __name__)


# Регистрация
@auth.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Проверяем заполнение полей
        if not username or not email or not password:
            flash("Заполните все поля", "error")
            return redirect(url_for("auth.register"))

        # Проверяем длину пароля
        if len(password) < 8:
            flash("Пароль должен содержать минимум 8 символов", "error")
            return redirect(url_for("auth.register"))

        # Проверяем существование пользователя
        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            flash("Пользователь с такой почтой уже существует", "error")
            return redirect(url_for("auth.register"))

        # Первый пользователь становится администратором
        if User.query.count() == 0:
            role = "admin"
        else:
            role = "worker"

        # Создаём пользователя
        user = User(
            username=username,
            email=email,
            role=role
        )

        user.set_password(password)

        db.session.add(user)
        db.session.commit()

        flash("Регистрация прошла успешно! Теперь войдите.", "success")

        return redirect(url_for("auth.login"))

    return render_template("register.html")


# Авторизация
@auth.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password):

            session.clear()
            session["user_id"] = user.id

            flash("Вы успешно вошли!", "success")

            return redirect(url_for("index"))

        flash("Неверная почта или пароль", "error")

    return render_template("login.html")


# Выход из аккаунта
@auth.route("/logout")
def logout():

    session.clear()

    flash("Вы вышли из аккаунта", "success")

    return redirect(url_for("auth.login"))