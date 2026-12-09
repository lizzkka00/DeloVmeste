from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session
)

from app.models import User
from app.repositories import (
    get_all_users,
    get_user_by_email,
    get_user_by_id,
    create_user,
    update_user,
    delete_user,
    user_has_related_records
)
from app.routes.decorators import admin_required


admin = Blueprint("admin", __name__)


@admin.route("/employees")
@admin_required
def employees():

    users = get_all_users()

    return render_template(
        "employees.html",
        users=users
    )


@admin.route("/employees/create", methods=["POST"])
@admin_required
def create_employee():

    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    role = request.form.get("role", "worker")

    if not username or not email or not password:
        flash("Заполните все поля", "error")
        return redirect(url_for("admin.employees"))

    if len(password) < 8:
        flash("Пароль должен содержать минимум 8 символов", "error")
        return redirect(url_for("admin.employees"))

    if role not in ["admin", "manager", "worker"]:
        flash("Некорректная роль", "error")
        return redirect(url_for("admin.employees"))

    if get_user_by_email(email):
        flash("Пользователь с такой почтой уже существует", "error")
        return redirect(url_for("admin.employees"))

    user = User(
        username=username,
        email=email,
        role=role
    )

    user.set_password(password)
    create_user(user)

    flash("Сотрудник успешно создан!", "success")

    return redirect(url_for("admin.employees"))


@admin.route("/employees/<int:user_id>/role", methods=["POST"])
@admin_required
def change_role(user_id):

    user = get_user_by_id(user_id)

    if not user:
        flash("Пользователь не найден", "error")
        return redirect(url_for("admin.employees"))

    role = request.form.get("role")

    if role not in ["admin", "manager", "worker"]:
        flash("Некорректная роль", "error")
        return redirect(url_for("admin.employees"))

    user.role = role
    update_user(user)

    flash("Роль пользователя изменена", "success")

    return redirect(url_for("admin.employees"))


@admin.route("/employees/<int:user_id>/delete", methods=["POST"])
@admin_required
def delete_employee(user_id):

    user = get_user_by_id(user_id)

    if not user:
        flash("Пользователь не найден", "error")
        return redirect(url_for("admin.employees"))

    if user.id == session.get("user_id"):
        flash("Нельзя удалить собственный аккаунт", "error")
        return redirect(url_for("admin.employees"))

    if user_has_related_records(user):
        flash(
            "Нельзя удалить сотрудника: с ним связаны проекты, задачи или комментарии",
            "error"
        )
        return redirect(url_for("admin.employees"))

    delete_user(user)

    flash("Сотрудник удалён", "success")

    return redirect(url_for("admin.employees"))