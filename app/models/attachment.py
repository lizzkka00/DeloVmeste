from datetime import datetime

from app import db


class TaskAttachment(db.Model):
    __tablename__ = "task_attachments"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    original_filename = db.Column(
        db.String(255),
        nullable=False
    )

    stored_filename = db.Column(
        db.String(255),
        nullable=False,
        unique=True
    )

    task_id = db.Column(
        db.Integer,
        db.ForeignKey("tasks.id"),
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    task = db.relationship(
        "Task",
        backref=db.backref(
            "attachments",
            cascade="all, delete-orphan"
        )
    )

    uploader = db.relationship(
        "User",
        backref="uploaded_attachments"
    )

    def __repr__(self):
        return f"<TaskAttachment {self.original_filename}>"