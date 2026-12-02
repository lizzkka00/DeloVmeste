from datetime import datetime, timedelta

from app import create_app, db
from app.models import User, Project, Task, Comment

app = create_app()


def get_or_create_user(username, email, role):
    user = User.query.filter_by(email=email).first()

    if user is None:
        user = User(
            username=username,
            email=email,
            role=role
        )
        user.set_password("Demo12345")
        db.session.add(user)
        db.session.flush()

    return user


with app.app_context():
    # Создаём менеджеров
    manager1 = get_or_create_user(
        "Анна Менеджер", "anna.manager@demo.com", "manager"
    )
    manager2 = get_or_create_user(
        "Иван Менеджер", "ivan.manager@demo.com", "manager"
    )

    # Создаём исполнителей
    worker1 = get_or_create_user(
        "Пётр Исполнитель", "petr.worker@demo.com", "worker"
    )
    worker2 = get_or_create_user(
        "Мария Исполнитель", "maria.worker@demo.com", "worker"
    )
    worker3 = get_or_create_user(
        "Олег Исполнитель", "oleg.worker@demo.com", "worker"
    )

    db.session.flush()

    # Создаём проекты
    project1 = Project.query.filter_by(
        name="Разработка сайта",
        manager_id=manager1.id
    ).first()

    if project1 is None:
        project1 = Project(
            name="Разработка сайта",
            description="Создание корпоративного сайта",
            manager_id=manager1.id
        )
        db.session.add(project1)

    project2 = Project.query.filter_by(
        name="Мобильное приложение",
        manager_id=manager2.id
    ).first()

    if project2 is None:
        project2 = Project(
            name="Мобильное приложение",
            description="Разработка мобильного приложения",
            manager_id=manager2.id
        )
        db.session.add(project2)

    db.session.flush()

    # Создаём задачи
    tasks_data = [
        (project1, "Создать главную страницу", "Разработать главную страницу сайта", "in_progress", "high", worker1, manager1),
        (project1, "Настроить авторизацию", "Добавить регистрацию и вход", "todo", "medium", worker2, manager1),
        (project1, "Подготовить дизайн", "Создать макеты страниц", "done", "high", worker3, manager1),
        (project2, "Создать экран профиля", "Разработать экран пользователя", "todo", "medium", worker1, manager2),
        (project2, "Настроить уведомления", "Добавить систему уведомлений", "in_progress", "low", worker2, manager2),
    ]

    for project, title, description, status, priority, worker, creator in tasks_data:
        task = Task.query.filter_by(
            title=title,
            project_id=project.id
        ).first()

        if task is None:
            task = Task(
                title=title,
                description=description,
                status=status,
                priority=priority,
                deadline=datetime.now() + timedelta(days=7),
                project_id=project.id,
                creator_id=creator.id,
                assignee_id=worker.id
            )
            db.session.add(task)
            db.session.flush()

            comment = Comment(
                text="Тестовый комментарий к задаче.",
                task_id=task.id,
                user_id=creator.id
            )
            db.session.add(comment)

    db.session.commit()

    print("Тестовые данные успешно добавлены!")
    print(f"Пользователей: {User.query.count()}")
    print(f"Проектов: {Project.query.count()}")
    print(f"Задач: {Task.query.count()}")
    print(f"Комментариев: {Comment.query.count()}")