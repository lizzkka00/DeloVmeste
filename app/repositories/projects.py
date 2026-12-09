from app import db
from app.models import Project, Task


def get_project_by_id(project_id):
    return db.session.get(Project, project_id)


def get_all_projects():
    return Project.query.order_by(Project.id).all()


def get_projects_for_user(user):
    if user.role == "admin":
        return get_all_projects()

    if user.role == "manager":
        return Project.query.filter_by(
            manager_id=user.id
        ).all()

    return (
        Project.query
        .join(Task)
        .filter(Task.assignee_id == user.id)
        .distinct()
        .all()
    )


def create_project(project):
    try:
        db.session.add(project)
        db.session.commit()
        return project
    except Exception:
        db.session.rollback()
        raise


def update_project(project):
    try:
        db.session.commit()
        return project
    except Exception:
        db.session.rollback()
        raise


def delete_project(project):
    try:
        db.session.delete(project)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise