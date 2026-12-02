import sys
import os

from flask import Flask
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def create_app(test_config=None):
    if getattr(sys, "frozen", False):
        instance_path = os.path.join(
            os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
            "DeloVmeste"
        )
        os.makedirs(instance_path, exist_ok=True)

        app = Flask(
            __name__,
            instance_path=instance_path
        )
    else:
        app = Flask(__name__)

    # Секретный ключ
    app.config["SECRET_KEY"] = os.environ.get(
        "SECRET_KEY",
        "dev-secret-key-change-later"
    )

    # Настройки SQLite
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///delovmeste.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

    # Дополнительные настройки для тестирования
    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    # Импорт моделей
    from app.models import User, Project, Task, Comment, TaskAttachment

    # Подключение маршрутов
    from app.routes.auth import auth
    from app.routes.admin import admin
    from app.routes.workspace import workspace
    from app.routes.analytics import analytics
    from app.routes.ai import ai

    # Регистрация маршрутов
    app.register_blueprint(auth)
    app.register_blueprint(admin)
    app.register_blueprint(workspace)
    app.register_blueprint(analytics)
    app.register_blueprint(ai)

    # Создание таблиц
    with app.app_context():
        os.makedirs(app.instance_path, exist_ok=True)
        db.create_all()

    return app