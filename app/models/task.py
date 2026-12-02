from datetime import datetime

from app import db


class Task(db.Model):
    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(200), nullable=False)

    description = db.Column(db.Text)

    status = db.Column(
        db.String(30),
        default="todo",
        nullable=False
    )

    priority = db.Column(
        db.String(20),
        default="medium",
        nullable=False
    )

    deadline = db.Column(db.DateTime)

    project_id = db.Column(
        db.Integer,
        db.ForeignKey("projects.id"),
        nullable=False
    )

    creator_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    assignee_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id")
    )

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Пользователь, создавший задачу
    creator = db.relationship(
        "User",
        foreign_keys=[creator_id],
        backref="created_tasks"
    )

    # Пользователь, которому назначена задача
    assignee = db.relationship(
        "User",
        foreign_keys=[assignee_id],
        backref="assigned_tasks"
    )

    # Комментарии к задаче
    comments = db.relationship(
        "Comment",
        backref="task",
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Task {self.title}>"