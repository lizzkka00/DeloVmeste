from app import db
from app.models import Comment


def get_comment_by_id(comment_id):
    return db.session.get(Comment, comment_id)


def get_comments_for_task(task_id):
    return (
        Comment.query
        .filter_by(task_id=task_id)
        .order_by(Comment.created_at)
        .all()
    )


def create_comment(comment):
    try:
        db.session.add(comment)
        db.session.commit()
        return comment
    except Exception:
        db.session.rollback()
        raise


def delete_comment(comment):
    try:
        db.session.delete(comment)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise