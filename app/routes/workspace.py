import os
import uuid

from datetime import datetime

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
    jsonify
)

from werkzeug.utils import secure_filename

from app import db
from app.models import (
    User,
    Project,
    Task,
    Comment,
    TaskAttachment
)


workspace = Blueprint("workspace", __name__)


# ==========================================
# ПОЛУЧЕНИЕ ТЕКУЩЕГО ПОЛЬЗОВАТЕЛЯ
# ==========================================

def get_current_user():
    user_id = session.get("user_id")

    if not user_id:
        return None

    return db.session.get(User, user_id)


# ==========================================
# ПРОВЕРКА ДОСТУПА К ЗАДАЧЕ
# ==========================================

def can_access_task(user, task):

    if user.role == "admin":
        return True

    if user.role == "manager":
        return task.project.manager_id == user.id

    if user.role == "worker":
        return task.assignee_id == user.id

    return False


# ==========================================
# СПИСОК ПРОЕКТОВ
# ==========================================

@workspace.route("/projects")
def projects():

    user = get_current_user()

    if not user:
        return redirect(url_for("auth.login"))

    if user.role == "manager":
        projects_list = Project.query.filter_by(
            manager_id=user.id
        ).all()

    elif user.role == "admin":
        projects_list = Project.query.all()

    else:
        projects_list = Project.query.join(Task).filter(
            Task.assignee_id == user.id
        ).distinct().all()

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
        flash(
            "Создавать проекты могут только менеджеры",
            "error"
        )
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

    db.session.add(project)
    db.session.commit()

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

    project = db.session.get(Project, project_id)

    if not project:
        flash("Проект не найден", "error")
        return redirect(url_for("workspace.projects"))

    if user.role == "manager" and project.manager_id != user.id:
        flash("Нет доступа к проекту", "error")
        return redirect(url_for("workspace.projects"))

    if user.role == "worker":
        tasks = Task.query.filter_by(
            project_id=project.id,
            assignee_id=user.id
        ).all()

        employees = []

    else:
        tasks = Task.query.filter_by(
            project_id=project.id
        ).all()

        employees = User.query.filter_by(
            role="worker"
        ).all()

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
def get_project_tasks_api(project_id):

    user = get_current_user()

    if not user:
        return jsonify({
            "success": False,
            "message": "Необходимо авторизоваться"
        }), 401

    project = db.session.get(Project, project_id)

    if not project:
        return jsonify({
            "success": False,
            "message": "Проект не найден"
        }), 404

    if user.role == "manager":

        if project.manager_id != user.id:
            return jsonify({
                "success": False,
                "message": "Нет доступа к проекту"
            }), 403

        tasks = Task.query.filter_by(
            project_id=project.id
        ).all()

    elif user.role == "worker":

        tasks = Task.query.filter_by(
            project_id=project.id,
            assignee_id=user.id
        ).all()

    elif user.role == "admin":

        tasks = Task.query.filter_by(
            project_id=project.id
        ).all()

    else:
        return jsonify({
            "success": False,
            "message": "Нет доступа"
        }), 403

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
        flash(
            "Создавать задачи могут только менеджеры",
            "error"
        )
        return redirect(url_for("workspace.projects"))

    project = db.session.get(Project, project_id)

    if not project or project.manager_id != user.id:
        flash("Нет доступа к проекту", "error")
        return redirect(url_for("workspace.projects"))

    title = request.form.get("title", "").strip()

    description = request.form.get(
        "description",
        ""
    ).strip()

    assignee_id = request.form.get("assignee_id")

    priority = request.form.get(
        "priority",
        "medium"
    )

    deadline_value = request.form.get("deadline")

    if not title or not assignee_id:
        flash(
            "Заполните название и выберите исполнителя",
            "error"
        )
        return redirect(
            url_for(
                "workspace.project_tasks",
                project_id=project.id
            )
        )

    try:
        assignee_id = int(assignee_id)

    except (ValueError, TypeError):
        flash("Некорректный исполнитель", "error")
        return redirect(
            url_for(
                "workspace.project_tasks",
                project_id=project.id
            )
        )

    assignee = db.session.get(User, assignee_id)

    if not assignee or assignee.role != "worker":
        flash("Выбран некорректный исполнитель", "error")
        return redirect(
            url_for(
                "workspace.project_tasks",
                project_id=project.id
            )
        )

    if priority not in ["low", "medium", "high"]:
        flash("Некорректный приоритет", "error")
        return redirect(
            url_for(
                "workspace.project_tasks",
                project_id=project.id
            )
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
                url_for(
                    "workspace.project_tasks",
                    project_id=project.id
                )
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

    db.session.add(task)
    db.session.commit()

    flash("Задача успешно создана!", "success")

    return redirect(
        url_for(
            "workspace.project_tasks",
            project_id=project.id
        )
    )


# ==========================================
# МОИ ЗАДАЧИ
# ==========================================

@workspace.route("/my-tasks")
def my_tasks():

    user = get_current_user()

    if not user:
        return redirect(url_for("auth.login"))

    if user.role == "worker":
        tasks = Task.query.filter_by(
            assignee_id=user.id
        ).all()

    elif user.role == "manager":
        tasks = Task.query.filter_by(
            creator_id=user.id
        ).all()

    else:
        tasks = Task.query.all()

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

    task = db.session.get(Task, task_id)

    if not task:
        flash("Задача не найдена", "error")
        return redirect(url_for("workspace.my_tasks"))

    if not can_access_task(user, task):
        flash("Нет доступа к этой задаче", "error")
        return redirect(url_for("workspace.my_tasks"))

    new_status = request.form.get("status")

    allowed_statuses = [
        "todo",
        "in_progress",
        "done"
    ]

    if new_status not in allowed_statuses:
        flash("Некорректный статус", "error")
        return redirect(url_for("workspace.my_tasks"))

    task.status = new_status
    db.session.commit()

    flash("Статус задачи обновлён!", "success")

    return redirect(url_for("workspace.my_tasks"))


# ==========================================
# API: ИЗМЕНЕНИЕ СТАТУСА ЗАДАЧИ
# ==========================================

@workspace.route(
    "/api/tasks/<int:task_id>/status",
    methods=["PUT"]
)
def update_task_status_api(task_id):

    user = get_current_user()

    if not user:
        return jsonify({
            "success": False,
            "message": "Необходимо авторизоваться"
        }), 401

    task = db.session.get(Task, task_id)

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

    allowed_statuses = [
        "todo",
        "in_progress",
        "done"
    ]

    if new_status not in allowed_statuses:
        return jsonify({
            "success": False,
            "message": "Некорректный статус"
        }), 400

    task.status = new_status
    db.session.commit()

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

    task = db.session.get(Task, task_id)

    if not task:
        flash("Задача не найдена", "error")
        return redirect(url_for("workspace.projects"))

    if not can_access_task(user, task):
        flash("Нет доступа к этой задаче", "error")
        return redirect(url_for("workspace.projects"))

    if "file" not in request.files:
        flash("Файл не выбран", "error")
        return redirect(
            url_for(
                "workspace.project_tasks",
                project_id=task.project_id
            )
        )

    file = request.files["file"]

    if file.filename == "":
        flash("Выберите файл", "error")
        return redirect(
            url_for(
                "workspace.project_tasks",
                project_id=task.project_id
            )
        )

    if not allowed_file(file.filename):
        flash("Формат файла не поддерживается", "error")
        return redirect(
            url_for(
                "workspace.project_tasks",
                project_id=task.project_id
            )
        )

    original_filename = secure_filename(file.filename)

    if not original_filename:
        flash("Некорректное имя файла", "error")
        return redirect(
            url_for(
                "workspace.project_tasks",
                project_id=task.project_id
            )
        )

    extension = original_filename.rsplit(".", 1)[1].lower()
    stored_filename = f"{uuid.uuid4().hex}.{extension}"

    upload_folder = os.path.join(
        current_app.root_path,
        "uploads",
        "tasks"
    )

    os.makedirs(upload_folder, exist_ok=True)

    file_path = os.path.join(
        upload_folder,
        stored_filename
    )

    file.save(file_path)

    attachment = TaskAttachment(
        original_filename=original_filename,
        stored_filename=stored_filename,
        task_id=task.id,
        user_id=user.id
    )

    try:
        db.session.add(attachment)
        db.session.commit()

    except Exception:
        db.session.rollback()

        if os.path.exists(file_path):
            os.remove(file_path)

        current_app.logger.exception(
            "Ошибка сохранения вложения"
        )

        flash("Не удалось сохранить файл", "error")

        return redirect(
            url_for(
                "workspace.project_tasks",
                project_id=task.project_id
            )
        )

    flash("Файл успешно прикреплён!", "success")

    return redirect(
        url_for(
            "workspace.project_tasks",
            project_id=task.project_id
        )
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

    attachment = db.session.get(
        TaskAttachment,
        attachment_id
    )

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

    task = db.session.get(Task, task_id)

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
            url_for(
                "workspace.project_tasks",
                project_id=task.project_id
            )
        )

    if len(text) > 2000:
        flash(
            "Комментарий слишком длинный. Максимум 2000 символов.",
            "error"
        )
        return redirect(
            url_for(
                "workspace.project_tasks",
                project_id=task.project_id
            )
        )

    comment = Comment(
        text=text,
        task_id=task.id,
        user_id=user.id
    )

    db.session.add(comment)
    db.session.commit()

    flash("Комментарий успешно добавлен!", "success")

    return redirect(
        url_for(
            "workspace.project_tasks",
            project_id=task.project_id
        )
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

    comment = db.session.get(Comment, comment_id)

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
            url_for(
                "workspace.project_tasks",
                project_id=task.project_id
            )
        )

    project_id = task.project_id

    db.session.delete(comment)
    db.session.commit()

    flash("Комментарий удалён", "success")

    return redirect(
        url_for(
            "workspace.project_tasks",
            project_id=project_id
        )
    )