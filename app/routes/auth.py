from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    current_app
)

from app.repositories.users import (
    get_user_by_email,
    count_users,
    create_user_account
)

from app.security.jwt import create_access_token


auth = Blueprint("auth", __name__)


# ==========================================
# РЕГИСТРАЦИЯ
# ==========================================

@auth.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not username or not email or not password:
            flash("Заполните все поля", "error")
            return redirect(url_for("auth.register"))

        if len(password) < 8:
            flash(
                "Пароль должен содержать минимум 8 символов",
                "error"
            )
            return redirect(url_for("auth.register"))

        try:
            existing_user = get_user_by_email(email)

            if existing_user:
                flash(
                    "Пользователь с такой почтой уже существует",
                    "error"
                )
                return redirect(url_for("auth.register"))

            role = "admin" if count_users() == 0 else "worker"

            create_user_account(
                username=username,
                email=email,
                password=password,
                role=role
            )

            current_app.logger.info(
                "Зарегистрирован новый пользователь: %s",
                email
            )

        except Exception:
            current_app.logger.exception(
                "Ошибка регистрации пользователя: %s",
                email
            )

            flash(
                "Ошибка регистрации пользователя",
                "error"
            )
            return redirect(url_for("auth.register"))

        flash(
            "Регистрация прошла успешно! Теперь войдите.",
            "success"
        )

        return redirect(url_for("auth.login"))

    return render_template("register.html")


# ==========================================
# АВТОРИЗАЦИЯ
# ==========================================

@auth.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        try:
            user = get_user_by_email(email)

            if user and user.check_password(password):

                token = create_access_token(user)

                session.clear()
                session["user_id"] = user.id
                session["api_token"] = token

                current_app.logger.info(
                    "Успешный вход пользователя: %s",
                    user.email
                )

                flash("Вы успешно вошли!", "success")

                return redirect("/")

            current_app.logger.warning(
                "Неудачная попытка входа: %s",
                email
            )

        except Exception:
            current_app.logger.exception(
                "Ошибка при авторизации пользователя: %s",
                email
            )

            flash(
                "Ошибка авторизации. Попробуйте позже.",
                "error"
            )

            return render_template("login.html")

        flash("Неверная почта или пароль", "error")

    return render_template("login.html")


# ==========================================
# ВЫХОД
# ==========================================

@auth.route("/logout")
def logout():

    user_id = session.get("user_id")

    if user_id:
        current_app.logger.info(
            "Выход пользователя с ID: %s",
            user_id
        )

    session.clear()

    flash("Вы вышли из аккаунта", "success")

    return redirect(url_for("auth.login"))