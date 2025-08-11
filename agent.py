from __future__ import annotations
import logging
import os
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional

from flask import (
    Flask,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from openai_template import load_env
from openai_module import generate_product_names, extract_description_from_url


# ---------- Конфигурация приложения ----------
BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "app.db"
LOG_PATH = BASE_DIR / "app.log"


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(LOG_PATH, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def create_app() -> Flask:
    load_env()  # загружаем переменные окружения из .env
    app = Flask(__name__)

    secret_key = os.environ.get("FLASK_SECRET_KEY") or os.environ.get("SECRET_KEY")
    if not secret_key:
        # Резерв для разработки; в продакшене задайте FLASK_SECRET_KEY в .env
        secret_key = os.urandom(32).hex()
        logging.warning("FLASK_SECRET_KEY is not set; generated ephemeral key for this session.")
    app.config.update(SECRET_KEY=secret_key)

    ensure_db_initialized()
    configure_logging()

    register_routes(app)
    return app


# ---------- Вспомогательные функции работы с БД ----------
def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db  # type: ignore[return-value]


def close_db(_: Optional[BaseException] = None) -> None:
    db: Optional[sqlite3.Connection] = g.pop("db", None)
    if db is not None:
        db.close()


def ensure_db_initialized() -> None:
    conn = sqlite3.connect(DATABASE_PATH)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
            """
        )
        # создаём пользователя по умолчанию из .env, если указан и ещё не существует
        default_email = os.environ.get("DEFAULT_USER_EMAIL", "").strip()
        default_password = os.environ.get("DEFAULT_USER_PASSWORD", "")
        if default_email and default_password:
            cur = conn.execute("SELECT id FROM users WHERE username = ?", (default_email,))
            exists = cur.fetchone()
            if not exists:
                default_hash = generate_password_hash(default_password)
                conn.execute(
                    "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                    (default_email, default_hash),
                )
        conn.commit()
    finally:
        conn.close()


# ---------- Утилиты аутентификации ----------
def login_required(view_func):  # type: ignore[no-redef]
    from functools import wraps

    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped_view


def get_current_user() -> Optional[sqlite3.Row]:
    user_id = session.get("user_id")
    if not user_id:
        return None
    db = get_db()
    user = db.execute("SELECT id, username FROM users WHERE id = ?", (user_id,)).fetchone()
    return user


# ---------- Routes ----------
def register_routes(app: Flask) -> None:
    app.teardown_appcontext(close_db)

    # Регистрация отключена: используем предзаполненного пользователя

    @app.route("/auth/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = (request.form.get("username") or "").strip()
            password = (request.form.get("password") or "").strip()

            db = get_db()
            user = db.execute(
                "SELECT id, username, password_hash FROM users WHERE username = ?",
                (username,),
            ).fetchone()

            if not user or not check_password_hash(user["password_hash"], password):
                flash("Неверные имя пользователя или пароль", "error")
                return render_template("login.html")

            session.clear()
            session["user_id"] = int(user["id"])
            flash("Вы успешно вошли", "success")
            return redirect(url_for("index"))

        return render_template("login.html")

    @app.route("/logout")
    def logout():
        session.clear()
        flash("Вы вышли из системы", "info")
        return redirect(url_for("login"))

    @app.route("/", methods=["GET"])  # Главная страница доступна только после входа
    @login_required
    def index():
        user = get_current_user()
        return render_template("index.html", user=user)

    @app.route("/process", methods=["POST"])  # Приём URL и запуск обработки
    @login_required
    def process():
        url = (request.form.get("url") or "").strip()
        if not url:
            flash("Введите URL статьи", "error")
            return redirect(url_for("index"))

        try:
            description = extract_description_from_url(url)
            if not description:
                flash("Не удалось извлечь описание со страницы", "error")
                return redirect(url_for("index"))

            results = generate_product_names(description)
            session["results"] = results
            session["source_url"] = url
            return redirect(url_for("results"))
        except Exception as exc:  # noqa: BLE001
            logging.exception("Processing failed: %s", exc)
            flash("Произошла ошибка при обработке запроса. Проверьте журнал.", "error")
            return redirect(url_for("index"))

    @app.route("/results", methods=["GET"])  # Страница с результатами
    @login_required
    def results():
        results_data: List[Dict[str, str]] = session.get("results", [])
        source_url: Optional[str] = session.get("source_url")
        if not results_data:
            flash("Нет результатов для отображения", "info")
            return redirect(url_for("index"))
        return render_template("results.html", results=results_data, source_url=source_url)


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=True)


