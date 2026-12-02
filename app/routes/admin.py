from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session
)

from app import db
from app.models import User
from app.routes.decorators import admin_required


admin = Blueprint("admin", __name__)


# Страница сотрудников
@admin.route("/employees")
@admin_required
def employees():

    users = User.query.order_by(User.id).all()

    return render_template(
        "employees.html",
        users=users
    )


# Создание сотрудника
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

    existing_user = User.query.filter_by(email=email).first()

    if existing_user:
        flash("Пользователь с такой почтой уже существует", "error")
        return redirect(url_for("admin.employees"))

    user = User(
        username=username,
        email=email,
        role=role
    )

    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    flash("Сотрудник успешно создан!", "success")

    return redirect(url_for("admin.employees"))


# Изменение роли
@admin.route("/employees/<int:user_id>/role", methods=["POST"])
@admin_required
def change_role(user_id):

    user = db.session.get(User, user_id)

    if not user:
        flash("Пользователь не найден", "error")
        return redirect(url_for("admin.employees"))

    role = request.form.get("role")

    if role not in ["admin", "manager", "worker"]:
        flash("Некорректная роль", "error")
        return redirect(url_for("admin.employees"))

    user.role = role

    db.session.commit()

    flash("Роль пользователя изменена", "success")

    return redirect(url_for("admin.employees"))


# Удаление сотрудника
@admin.route("/employees/<int:user_id>/delete", methods=["POST"])
@admin_required
def delete_employee(user_id):

    user = db.session.get(User, user_id)

    if not user:
        flash("Пользователь не найден", "error")
        return redirect(url_for("admin.employees"))

    # Нельзя удалить собственный аккаунт
    if user.id == session.get("user_id"):
        flash("Нельзя удалить собственный аккаунт", "error")
        return redirect(url_for("admin.employees"))

    # Проверяем связанные данные
    has_projects = user.managed_projects
    has_created_tasks = user.created_tasks
    has_assigned_tasks = user.assigned_tasks
    has_comments = user.comments

    if has_projects or has_created_tasks or has_assigned_tasks or has_comments:
        flash(
            "Нельзя удалить сотрудника: с ним связаны проекты, задачи или комментарии",
            "error"
        )
        return redirect(url_for("admin.employees"))

    db.session.delete(user)
    db.session.commit()

    flash("Сотрудник удалён", "success")

    return redirect(url_for("admin.employees"))