import threading
import time
import webbrowser

from flask import render_template, session, redirect, url_for

from app import create_app, db
from app.models import User


app = create_app()


@app.route("/")
def index():

    user_id = session.get("user_id")

    if not user_id:
        return redirect(url_for("auth.login"))

    user = db.session.get(User, user_id)

    if not user:
        session.clear()
        return redirect(url_for("auth.login"))

    return render_template("index.html", user=user)


def open_browser():
    """Автоматически открывает CRM в браузере."""
    time.sleep(2)
    webbrowser.open("http://127.0.0.1:5000")


if __name__ == "__main__":

    threading.Thread(
        target=open_browser,
        daemon=True
    ).start()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        use_reloader=False
    )