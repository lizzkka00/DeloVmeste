from datetime import datetime

from flask import Blueprint, render_template, redirect, url_for, session

from app import db
from app.models import User, Project, Task


analytics = Blueprint("analytics", __name__)


def get_current_user():
    user_id = session.get("user_id")

    if not user_id:
        return None

    return db.session.get(User, user_id)


@analytics.route("/analytics")
def dashboard():

    user = get_current_user()

    if not user:
        return redirect(url_for("auth.login"))

    # ==================================
    # ПОЛУЧЕНИЕ ЗАДАЧ С УЧЁТОМ РОЛИ
    # ==================================

    if user.role == "admin":

        tasks = Task.query.all()

        projects = Project.query.all()

    elif user.role == "manager":

        projects = Project.query.filter_by(
            manager_id=user.id
        ).all()

        project_ids = [project.id for project in projects]

        tasks = Task.query.filter(
            Task.project_id.in_(project_ids)
        ).all() if project_ids else []

    else:

        tasks = Task.query.filter_by(
            assignee_id=user.id
        ).all()

        project_ids = list({
            task.project_id for task in tasks
        })

        projects = Project.query.filter(
            Project.id.in_(project_ids)
        ).all() if project_ids else []

    # ==================================
    # ОБЩАЯ СТАТИСТИКА
    # ==================================

    total_tasks = len(tasks)

    todo_tasks = sum(
        1 for task in tasks
        if task.status == "todo"
    )

    in_progress_tasks = sum(
        1 for task in tasks
        if task.status == "in_progress"
    )

    done_tasks = sum(
        1 for task in tasks
        if task.status == "done"
    )

    # ==================================
    # ПРОСРОЧЕННЫЕ ЗАДАЧИ
    # ==================================

    now = datetime.utcnow()

    overdue_tasks = sum(
        1 for task in tasks
        if task.deadline
        and task.deadline < now
        and task.status != "done"
    )

    # ==================================
    # ПРОЦЕНТ ВЫПОЛНЕНИЯ
    # ==================================

    completion_rate = (
        round(done_tasks / total_tasks * 100)
        if total_tasks > 0
        else 0
    )

    # ==================================
    # ПРИОРИТЕТЫ
    # ==================================

    low_priority = sum(
        1 for task in tasks
        if task.priority == "low"
    )

    medium_priority = sum(
        1 for task in tasks
        if task.priority == "medium"
    )

    high_priority = sum(
        1 for task in tasks
        if task.priority == "high"
    )

    # ==================================
    # СТАТИСТИКА ПО ПРОЕКТАМ
    # ==================================

    project_statistics = []

    for project in projects:

        project_tasks = [
            task for task in tasks
            if task.project_id == project.id
        ]

        project_total = len(project_tasks)

        project_done = sum(
            1 for task in project_tasks
            if task.status == "done"
        )

        project_progress = (
            round(project_done / project_total * 100)
            if project_total > 0
            else 0
        )

        project_statistics.append({
            "name": project.name,
            "total": project_total,
            "done": project_done,
            "progress": project_progress
        })

    return render_template(
        "analytics.html",
        user=user,
        total_tasks=total_tasks,
        todo_tasks=todo_tasks,
        in_progress_tasks=in_progress_tasks,
        done_tasks=done_tasks,
        overdue_tasks=overdue_tasks,
        completion_rate=completion_rate,
        low_priority=low_priority,
        medium_priority=medium_priority,
        high_priority=high_priority,
        total_projects=len(projects),
        project_statistics=project_statistics
    )