from app import db
from app.models import User


def get_user_by_email(email):
    return User.query.filter_by(email=email).first()


def get_user_by_id(user_id):
    return db.session.get(User, user_id)


def get_all_users():
    return User.query.order_by(User.id).all()


def count_users():
    return User.query.count()


# Создание пользователя для регистрации
def create_user_account(username, email, password, role="worker"):
    user = User(
        username=username,
        email=email,
        role=role
    )

    user.set_password(password)

    try:
        db.session.add(user)
        db.session.commit()
        return user
    except Exception:
        db.session.rollback()
        raise


# Создание пользователя для панели администратора
def create_user(user):
    try:
        db.session.add(user)
        db.session.commit()
        return user
    except Exception:
        db.session.rollback()
        raise


def update_user(user):
    try:
        db.session.commit()
        return user
    except Exception:
        db.session.rollback()
        raise


def delete_user(user):
    try:
        db.session.delete(user)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise


def user_has_related_records(user):
    return bool(
        user.managed_projects
        or user.created_tasks
        or user.assigned_tasks
        or user.comments
    )