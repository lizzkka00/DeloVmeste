import os
import uuid

from datetime import datetime

from threading import Thread

from flask import (
    Blueprint,
    current_app,
    send_from_directory,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
    jsonify,
    g
)

from werkzeug.utils import secure_filename

from app import db

from app.models import (
    Project,
    Task,
    Comment,
    TaskAttachment
)

from app.repositories import (
    get_user_by_id,
    get_project_by_id,
    get_projects_for_user,
    get_task_by_id,
    get_tasks_for_project,
    get_tasks_for_user,
    get_all_users,
    user_has_tasks_in_project,
    create_task as repository_create_task,
    update_task,
    get_comment_by_id,
    create_comment,
    delete_comment,
    get_attachment_by_id,
    create_attachment
)

from app.repositories.projects import (
    create_project as repository_create_project
)

from app.security.jwt import token_required


workspace = Blueprint("workspace", __name__)

def send_task_notification(
    app,
    event,
    task_title,
    recipient,
    actor,
    status=None
):
    """Фоновая запись уведомления в лог приложения."""

    with app.app_context():
        try:
            message = (
                f"Уведомление: {event}. "
                f"Задача: '{task_title}'. "
                f"Получатель: {recipient}. "
                f"Действие выполнил: {actor}."
            )

            if status:
                message += f" Новый статус: {status}."

            app.logger.info(message)

        except Exception:
            app.logger.exception(
                "Ошибка отправки фонового уведомления"
            )


def start_task_notification(
    event,
    task_title,
    recipient,
    actor,
    status=None
):
    """Запускает уведомление в отдельном потоке."""

    app = current_app._get_current_object()

    thread = Thread(
        target=send_task_notification,
        args=(
            app,
            event,
            task_title,
            recipient,
            actor,
            status
        ),
        daemon=True
    )

    thread.start()


# ==========================================
# ПОЛУЧЕНИЕ ТЕКУЩЕГО ПОЛЬЗОВАТЕЛЯ
# ==========================================

def get_current_user():
    user_id = session.get("user_id")

    if not user_id:
        return None

    return get_user_by_id(user_id)


# ==========================================
# ПРОВЕРКА ДОСТУПА К ЗАДАЧЕ
# ==========================================

def can_access_task(user, task):
    if not user or not task:
        return False

    if user.role == "admin":
        return True

    if user.role == "manager":
        return task.project.manager_id == user.id

    if user.role == "worker":
        return task.assignee_id == user.id

    return False


def can_access_project(user, project):
    if not user or not project:
        return False

    if user.role == "admin":
        return True

    if user.role == "manager":
        return project.manager_id == user.id

    if user.role == "worker":
        return user_has_tasks_in_project(
            user.id,
            project.id
        )

    return False


# ==========================================
# СПИСОК ПРОЕКТОВ
# ==========================================

@workspace.route("/projects")
def projects():
    user = get_current_user()

    if not user:
        return redirect(url_for("auth.login"))

    projects_list = get_projects_for_user(user)

    return render_template(
        "projects.html",
        projects=projects_list,
        user=user
    )


# ==========================================
# СОЗДАНИЕ ПРОЕКТА
# ==========================================

@workspace.route("/projects/create", methods=["POST"])
def create_project():
    user = get_current_user()

    if not user:
        return redirect(url_for("auth.login"))

    if user.role != "manager":
        flash("Создавать проекты могут только менеджеры", "error")
        return redirect(url_for("workspace.projects"))

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()

    if not name:
        flash("Введите название проекта", "error")
        return redirect(url_for("workspace.projects"))

    project = Project(
        name=name,
        description=description,
        manager_id=user.id
    )

    repository_create_project(project)

    flash("Проект успешно создан!", "success")

    return redirect(url_for("workspace.projects"))


# ==========================================
# СТРАНИЦА ПРОЕКТА И KANBAN-ДОСКА
# ==========================================

@workspace.route("/projects/<int:project_id>/tasks")
def project_tasks(project_id):
    user = get_current_user()

    if not user:
        return redirect(url_for("auth.login"))

    project = get_project_by_id(project_id)

    if not project:
        flash("Проект не найден", "error")
        return redirect(url_for("workspace.projects"))

    if not can_access_project(user, project):
        flash("Нет доступа к проекту", "error")
        return redirect(url_for("workspace.projects"))

    if user.role == "worker":
        tasks = get_tasks_for_project(
            project.id,
            assignee_id=user.id
        )
        employees = []
    else:
        tasks = get_tasks_for_project(project.id)
        employees = [
            employee
            for employee in get_all_users()
            if employee.role == "worker"
        ]

    return render_template(
        "project_tasks.html",
        project=project,
        tasks=tasks,
        employees=employees,
        user=user
    )


# ==========================================
# API: ПОЛУЧЕНИЕ ЗАДАЧ ПРОЕКТА
# ==========================================

@workspace.route(
    "/api/projects/<int:project_id>/tasks",
    methods=["GET"]
)
@token_required
def get_project_tasks_api(project_id):
    user = g.jwt_user

    project = get_project_by_id(project_id)

    if not project:
        return jsonify({
            "success": False,
            "message": "Проект не найден"
        }), 404

    if not can_access_project(user, project):
        return jsonify({
            "success": False,
            "message": "Нет доступа к проекту"
        }), 403

    if user.role == "worker":
        tasks = get_tasks_for_project(
            project.id,
            assignee_id=user.id
        )
    else:
        tasks = get_tasks_for_project(project.id)

    tasks_data = []

    for task in tasks:
        attachments_data = []

        for attachment in task.attachments:
            attachments_data.append({
                "id": attachment.id,
                "original_filename": attachment.original_filename,
                "download_url": url_for(
                    "workspace.download_task_attachment",
                    attachment_id=attachment.id
                )
            })

        comments_data = []

        for comment in sorted(
            task.comments,
            key=lambda item: item.created_at or datetime.min
        ):
            can_delete = (
                comment.user_id == user.id
                or user.role == "admin"
                or (
                    user.role == "manager"
                    and task.project.manager_id == user.id
                )
            )

            comments_data.append({
                "id": comment.id,
                "text": comment.text,
                "author": comment.author.username,
                "created_at": (
                    comment.created_at.strftime("%d.%m.%Y %H:%M")
                    if comment.created_at else ""
                ),
                "can_delete": can_delete,
                "delete_url": url_for(
                    "workspace.delete_task_comment",
                    comment_id=comment.id
                )
            })

        tasks_data.append({
            "id": task.id,
            "title": task.title,
            "description": task.description or "",
            "status": task.status,
            "priority": task.priority,
            "deadline": (
                task.deadline.isoformat()
                if task.deadline else None
            ),
            "assignee": (
                task.assignee.username
                if task.assignee else "Не назначен"
            ),
            "attachments": attachments_data,
            "comments": comments_data,
            "upload_url": url_for(
                "workspace.upload_task_attachment",
                task_id=task.id
            ),
            "add_comment_url": url_for(
                "workspace.add_task_comment",
                task_id=task.id
            )
        })

    return jsonify({
        "success": True,
        "tasks": tasks_data
    })


# ==========================================
# СОЗДАНИЕ ЗАДАЧИ
# ==========================================

@workspace.route(
    "/projects/<int:project_id>/tasks/create",
    methods=["POST"]
)
def create_task(project_id):
    user = get_current_user()

    if not user:
        return redirect(url_for("auth.login"))

    if user.role != "manager":
        flash("Создавать задачи могут только менеджеры", "error")
        return redirect(url_for("workspace.projects"))

    project = get_project_by_id(project_id)

    if not project or project.manager_id != user.id:
        flash("Нет доступа к проекту", "error")
        return redirect(url_for("workspace.projects"))

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    assignee_id = request.form.get("assignee_id")
    priority = request.form.get("priority", "medium")
    deadline_value = request.form.get("deadline")

    if not title or not assignee_id:
        flash("Заполните название и выберите исполнителя", "error")
        return redirect(
            url_for("workspace.project_tasks", project_id=project.id)
        )

    try:
        assignee_id = int(assignee_id)
    except (ValueError, TypeError):
        flash("Некорректный исполнитель", "error")
        return redirect(
            url_for("workspace.project_tasks", project_id=project.id)
        )

    assignee = get_user_by_id(assignee_id)

    if not assignee or assignee.role != "worker":
        flash("Выбран некорректный исполнитель", "error")
        return redirect(
            url_for("workspace.project_tasks", project_id=project.id)
        )

    if priority not in ["low", "medium", "high"]:
        flash("Некорректный приоритет", "error")
        return redirect(
            url_for("workspace.project_tasks", project_id=project.id)
        )

    deadline = None

    if deadline_value:
        try:
            deadline = datetime.strptime(
                deadline_value,
                "%Y-%m-%dT%H:%M"
            )
        except ValueError:
            flash("Некорректная дата", "error")
            return redirect(
                url_for("workspace.project_tasks", project_id=project.id)
            )

    task = Task(
        title=title,
        description=description,
        project_id=project.id,
        creator_id=user.id,
        assignee_id=assignee.id,
        priority=priority,
        deadline=deadline,
        status="todo"
    )

    repository_create_task(task)

    start_task_notification(
        event="создание задачи",
        task_title=task.title,
        recipient=assignee.username,
        actor=user.username
    )

    flash("Задача успешно создана!", "success")

    return redirect(
        url_for("workspace.project_tasks", project_id=project.id)
    )


# ==========================================
# МОИ ЗАДАЧИ
# ==========================================

@workspace.route("/my-tasks")
def my_tasks():
    user = get_current_user()

    if not user:
        return redirect(url_for("auth.login"))

    tasks = get_tasks_for_user(user)

    return render_template(
        "my_tasks.html",
        tasks=tasks,
        user=user
    )


# ==========================================
# ИЗМЕНЕНИЕ СТАТУСА ЧЕРЕЗ ФОРМУ
# ==========================================

@workspace.route(
    "/tasks/<int:task_id>/status",
    methods=["POST"]
)
def change_task_status(task_id):
    user = get_current_user()

    if not user:
        return redirect(url_for("auth.login"))

    task = get_task_by_id(task_id)

    if not task:
        flash("Задача не найдена", "error")
        return redirect(url_for("workspace.my_tasks"))

    if not can_access_task(user, task):
        flash("Нет доступа к этой задаче", "error")
        return redirect(url_for("workspace.my_tasks"))

    new_status = request.form.get("status")

    allowed_statuses = ["todo", "in_progress", "done"]

    if new_status not in allowed_statuses:
        flash("Некорректный статус", "error")
        return redirect(url_for("workspace.my_tasks"))

    task.status = new_status
    update_task(task)

    start_task_notification(
        event="изменение статуса задачи",
        task_title=task.title,
        recipient=(
            task.assignee.username
            if task.assignee
            else "Не назначен"
        ),
        actor=user.username,
        status=new_status
    )

    flash("Статус задачи обновлён!", "success")

    return redirect(url_for("workspace.my_tasks"))


# ==========================================
# API: ИЗМЕНЕНИЕ СТАТУСА ЗАДАЧИ
# ==========================================

@workspace.route(
    "/api/tasks/<int:task_id>/status",
    methods=["PUT"]
)
@token_required
def update_task_status_api(task_id):
    user = g.jwt_user

    task = get_task_by_id(task_id)

    if not task:
        return jsonify({
            "success": False,
            "message": "Задача не найдена"
        }), 404

    if not can_access_task(user, task):
        return jsonify({
            "success": False,
            "message": "Нет доступа к задаче"
        }), 403

    data = request.get_json(silent=True) or {}
    new_status = data.get("status")

    allowed_statuses = ["todo", "in_progress", "done"]

    if new_status not in allowed_statuses:
        return jsonify({
            "success": False,
            "message": "Некорректный статус"
        }), 400

    task.status = new_status
    update_task(task)
    
    start_task_notification(
        event="изменение статуса задачи через API",
        task_title=task.title,
        recipient=(
            task.assignee.username
            if task.assignee
            else "Не назначен"
        ),
        actor=user.username,
        status=new_status
    )

    return jsonify({
        "success": True,
        "message": "Статус успешно изменён",
        "status": task.status
    })


# ==========================================
# ЗАГРУЗКА ФАЙЛОВ К ЗАДАЧАМ
# ==========================================

ALLOWED_EXTENSIONS = {
    "pdf",
    "png",
    "jpg",
    "jpeg",
    "gif",
    "doc",
    "docx",
    "xls",
    "xlsx",
    "txt",
    "csv",
    "zip"
}


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


@workspace.route(
    "/tasks/<int:task_id>/attachments",
    methods=["POST"]
)
def upload_task_attachment(task_id):
    user = get_current_user()

    if not user:
        return redirect(url_for("auth.login"))

    task = get_task_by_id(task_id)

    if not task:
        flash("Задача не найдена", "error")
        return redirect(url_for("workspace.projects"))

    if not can_access_task(user, task):
        flash("Нет доступа к этой задаче", "error")
        return redirect(url_for("workspace.projects"))

    if "file" not in request.files:
        flash("Файл не выбран", "error")
        return redirect(
            url_for("workspace.project_tasks", project_id=task.project_id)
        )

    file = request.files["file"]

    if file.filename == "":
        flash("Выберите файл", "error")
        return redirect(
            url_for("workspace.project_tasks", project_id=task.project_id)
        )

    if not allowed_file(file.filename):
        flash("Формат файла не поддерживается", "error")
        return redirect(
            url_for("workspace.project_tasks", project_id=task.project_id)
        )

    original_filename = secure_filename(file.filename)

    if not original_filename:
        flash("Некорректное имя файла", "error")
        return redirect(
            url_for("workspace.project_tasks", project_id=task.project_id)
        )

    extension = original_filename.rsplit(".", 1)[1].lower()
    stored_filename = f"{uuid.uuid4().hex}.{extension}"

    upload_folder = os.path.join(
        current_app.root_path,
        "uploads",
        "tasks"
    )

    os.makedirs(upload_folder, exist_ok=True)

    file_path = os.path.join(upload_folder, stored_filename)

    try:
        file.save(file_path)

        attachment = TaskAttachment(
            original_filename=original_filename,
            stored_filename=stored_filename,
            task_id=task.id,
            user_id=user.id
        )

        create_attachment(attachment)

    except Exception:
        db.session.rollback()

        if os.path.exists(file_path):
            os.remove(file_path)

        current_app.logger.exception("Ошибка сохранения вложения")

        flash("Не удалось сохранить файл", "error")

        return redirect(
            url_for("workspace.project_tasks", project_id=task.project_id)
        )

    flash("Файл успешно прикреплён!", "success")

    return redirect(
        url_for("workspace.project_tasks", project_id=task.project_id)
    )


# ==========================================
# СКАЧИВАНИЕ ВЛОЖЕНИЙ
# ==========================================

@workspace.route(
    "/attachments/<int:attachment_id>/download"
)
def download_task_attachment(attachment_id):
    user = get_current_user()

    if not user:
        return redirect(url_for("auth.login"))

    attachment = get_attachment_by_id(attachment_id)

    if not attachment:
        flash("Файл не найден", "error")
        return redirect(url_for("workspace.projects"))

    task = attachment.task

    if not can_access_task(user, task):
        flash("Нет доступа к этому файлу", "error")
        return redirect(url_for("workspace.projects"))

    upload_folder = os.path.join(
        current_app.root_path,
        "uploads",
        "tasks"
    )

    if not os.path.isfile(
        os.path.join(upload_folder, attachment.stored_filename)
    ):
        flash("Файл отсутствует на сервере", "error")
        return redirect(
            url_for("workspace.project_tasks", project_id=task.project_id)
        )

    return send_from_directory(
        upload_folder,
        attachment.stored_filename,
        as_attachment=True,
        download_name=attachment.original_filename
    )


# ==========================================
# ДОБАВЛЕНИЕ КОММЕНТАРИЕВ К ЗАДАЧАМ
# ==========================================

@workspace.route(
    "/tasks/<int:task_id>/comments",
    methods=["POST"]
)
def add_task_comment(task_id):
    user = get_current_user()

    if not user:
        return redirect(url_for("auth.login"))

    task = get_task_by_id(task_id)

    if not task:
        flash("Задача не найдена", "error")
        return redirect(url_for("workspace.projects"))

    if not can_access_task(user, task):
        flash("Нет доступа к этой задаче", "error")
        return redirect(url_for("workspace.projects"))

    text = request.form.get("text", "").strip()

    if not text:
        flash("Комментарий не может быть пустым", "error")
        return redirect(
            url_for("workspace.project_tasks", project_id=task.project_id)
        )

    if len(text) > 2000:
        flash(
            "Комментарий слишком длинный. Максимум 2000 символов.",
            "error"
        )
        return redirect(
            url_for("workspace.project_tasks", project_id=task.project_id)
        )

    comment = Comment(
        text=text,
        task_id=task.id,
        user_id=user.id
    )

    try:
        create_comment(comment)

    except Exception:
        db.session.rollback()
        current_app.logger.exception("Ошибка добавления комментария")

        flash("Не удалось добавить комментарий", "error")

        return redirect(
            url_for("workspace.project_tasks", project_id=task.project_id)
        )

    flash("Комментарий успешно добавлен!", "success")

    return redirect(
        url_for("workspace.project_tasks", project_id=task.project_id)
    )


# ==========================================
# УДАЛЕНИЕ КОММЕНТАРИЕВ
# ==========================================

@workspace.route(
    "/comments/<int:comment_id>/delete",
    methods=["POST"]
)
def delete_task_comment(comment_id):
    user = get_current_user()

    if not user:
        return redirect(url_for("auth.login"))

    comment = get_comment_by_id(comment_id)

    if not comment:
        flash("Комментарий не найден", "error")
        return redirect(url_for("workspace.projects"))

    task = comment.task

    if not can_access_task(user, task):
        flash("Нет доступа к комментарию", "error")
        return redirect(url_for("workspace.projects"))

    can_delete = (
        comment.user_id == user.id
        or user.role == "admin"
        or (
            user.role == "manager"
            and task.project.manager_id == user.id
        )
    )

    if not can_delete:
        flash(
            "У вас нет прав на удаление этого комментария",
            "error"
        )
        return redirect(
            url_for("workspace.project_tasks", project_id=task.project_id)
        )

    project_id = task.project_id

    try:
        delete_comment(comment)

    except Exception:
        db.session.rollback()
        current_app.logger.exception("Ошибка удаления комментария")

        flash("Не удалось удалить комментарий", "error")

        return redirect(
            url_for("workspace.project_tasks", project_id=project_id)
        )

    flash("Комментарий удалён", "success")

    return redirect(
        url_for("workspace.project_tasks", project_id=project_id)
    )