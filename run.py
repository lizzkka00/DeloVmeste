from flask import Flask, render_template, session, redirect, url_for

from app import create_app, db
from app.models import User

app = create_app()


@app.route("/")
def index():

    # Проверяем, вошёл ли пользователь
    user_id = session.get("user_id")

    if not user_id:
        return redirect(url_for("auth.login"))

    # Получаем пользователя из базы данных
    user = db.session.get(User, user_id)

    if not user:
        session.clear()
        return redirect(url_for("auth.login"))

    return render_template("index.html", user=user)


if __name__ == "__main__":
    app.run(debug=True)