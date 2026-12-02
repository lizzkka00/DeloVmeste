from datetime import datetime

from app import db


class Comment(db.Model):
    __tablename__ = "comments"

    id = db.Column(db.Integer, primary_key=True)

    text = db.Column(db.Text, nullable=False)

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

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Автор комментария
    author = db.relationship("User", backref="comments")

    def __repr__(self):
        return f"<Comment {self.id}>"