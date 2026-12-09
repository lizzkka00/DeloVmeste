from app import db
from app.models import TaskAttachment


def get_attachment_by_id(attachment_id):
    return db.session.get(TaskAttachment, attachment_id)


def get_attachments_for_task(task_id):
    return TaskAttachment.query.filter_by(
        task_id=task_id
    ).all()


def create_attachment(attachment):
    try:
        db.session.add(attachment)
        db.session.commit()
        return attachment
    except Exception:
        db.session.rollback()
        raise


def delete_attachment(attachment):
    try:
        db.session.delete(attachment)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise