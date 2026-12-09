from app import db
from app.models import Task


def get_task_by_id(task_id):
    return db.session.get(Task, task_id)


def get_tasks_for_project(project_id, assignee_id=None):
    query = Task.query.filter_by(project_id=project_id)

    if assignee_id is not None:
        query = query.filter_by(assignee_id=assignee_id)

    return query.order_by(Task.id).all()


def get_tasks_for_user(user):
    if user.role == "worker":
        return Task.query.filter_by(
            assignee_id=user.id
        ).all()

    if user.role == "manager":
        return Task.query.filter_by(
            creator_id=user.id
        ).all()

    return Task.query.all()


def get_tasks_for_user_by_status(user, status):
    query = Task.query.filter_by(status=status)

    if user.role == "worker":
        query = query.filter_by(assignee_id=user.id)

    elif user.role == "manager":
        query = query.filter_by(creator_id=user.id)

    return query.all()


def user_has_tasks_in_project(user_id, project_id):
    return Task.query.filter_by(
        project_id=project_id,
        assignee_id=user_id
    ).first() is not None


def create_task(task):
    try:
        db.session.add(task)
        db.session.commit()
        return task
    except Exception:
        db.session.rollback()
        raise


def update_task(task):
    try:
        db.session.commit()
        return task
    except Exception:
        db.session.rollback()
        raise


def delete_task(task):
    try:
        db.session.delete(task)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise