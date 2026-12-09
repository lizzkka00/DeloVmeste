import sys
import os
import logging
from logging.handlers import RotatingFileHandler

from flask import Flask
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def create_app(test_config=None):

    # ==========================================
    # ПУТИ К РЕСУРСАМ
    # ==========================================

    if getattr(sys, "frozen", False):
        # Папка с распакованными PyInstaller ресурсами
        base_path = sys._MEIPASS

        # Папка, в которой находится exe
        executable_path = os.path.dirname(sys.executable)

        app = Flask(
            __name__,
            template_folder=os.path.join(base_path, "app", "templates"),
            static_folder=os.path.join(base_path, "app", "static")
        )

        # База данных рядом с exe
        database_path = os.path.join(
            executable_path,
            "delovmeste.db"
        )

        # Логи рядом с exe
        log_path = os.path.join(
            executable_path,
            "app.log"
        )

    else:
        app = Flask(__name__)

        database_path = os.path.join(
            app.instance_path,
            "delovmeste.db"
        )

        log_path = os.path.join(
            app.instance_path,
            "app.log"
        )

    # ==========================================
    # КОНФИГУРАЦИЯ
    # ==========================================

    app.config["SECRET_KEY"] = os.environ.get(
        "SECRET_KEY",
        "dev-secret-key-change-later"
    )

    app.config["SQLALCHEMY_DATABASE_URI"] = (
        "sqlite:///" + database_path.replace("\\", "/")
    )

    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

    if test_config:
        app.config.update(test_config)

    # ==========================================
    # ЛОГИРОВАНИЕ
    # ==========================================

    app.logger.setLevel(logging.INFO)

    if not app.config.get("TESTING"):

        os.makedirs(
            os.path.dirname(log_path),
            exist_ok=True
        )

        if not any(
            isinstance(handler, RotatingFileHandler)
            and getattr(handler, "baseFilename", None) == os.path.abspath(log_path)
            for handler in app.logger.handlers
        ):

            file_handler = RotatingFileHandler(
                log_path,
                maxBytes=1024 * 1024,
                backupCount=3,
                encoding="utf-8"
            )

            file_handler.setLevel(logging.INFO)

            file_handler.setFormatter(
                logging.Formatter(
                    "%(asctime)s [%(levelname)s] %(message)s"
                )
            )

            app.logger.addHandler(file_handler)

    # ==========================================
    # БАЗА ДАННЫХ
    # ==========================================

    db.init_app(app)

    # ==========================================
    # ROUTES
    # ==========================================

    from app.models import User, Project, Task, Comment, TaskAttachment

    from app.routes.auth import auth
    from app.routes.admin import admin
    from app.routes.workspace import workspace
    from app.routes.analytics import analytics
    from app.routes.ai import ai

    app.register_blueprint(auth)
    app.register_blueprint(admin)
    app.register_blueprint(workspace)
    app.register_blueprint(analytics)
    app.register_blueprint(ai)

    # ==========================================
    # СОЗДАНИЕ БАЗЫ
    # ==========================================

    with app.app_context():
        os.makedirs(app.instance_path, exist_ok=True)
        db.create_all()

    return app