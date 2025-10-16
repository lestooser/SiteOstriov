# wsgi.py — главный вход: "/" = Home, "/form" = приложение из app.py (форма), "/admin" = админ-панель
import os, json
from flask import Flask, render_template
from werkzeug.middleware.dispatcher import DispatcherMiddleware
from werkzeug.serving import run_simple

BASE = os.path.dirname(__file__)

# 1) Маленькое приложение для Home
home = Flask(
    __name__,
    static_folder=os.path.join("hunt_app", "static"),
    template_folder=os.path.join("hunt_app", "templates"),
)

# Импорт конфигурации
from hunt_app.config import Config

# Применение конфигурации
home.config.from_object(Config)

# Импорты и инициализация расширений для приложения home
from hunt_app.database.db import init_db
init_db(home)



@home.route("/")
def index():
    # подмешиваем контент
    c = {}
    path = os.path.join(BASE, "hunt_app", "content.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            c = json.load(f)
    # ВАЖНО: form_url указывает на префикс /form
    return render_template("home/main.html", content=c, form_url="/form/")

# 2) Импорт твоего готового приложения с формой (НЕ меняем app.py)
from hunt_app.app import app as form_app # поправь путь, если отличается

# (опционально) Временный роут, чтобы посмотреть все пути в form_app
#@home.route("/__routes")
#def show_routes():
# #    return "<pre>" + "\n".join(sorted(str(r) for r in form_app.url_map.iter_rules())) + "</pre>"
@home.route("/__routes")
def show_routes():
    # form_app — это импортированный app из hunt_app/app.py
    return "<pre>" + "\n".join(
        sorted(f"{r.rule}    {sorted(r.methods)} -> {r.endpoint}" for r in form_app.url_map.iter_rules())
    ) + "</pre>"


# 3) Склеиваем: /form/* отдаёт form_app, /admin/* отдаёт admin routes (админ-панель интегрирована в form_app)
application = DispatcherMiddleware(home, {
    "/form": form_app,
    "/admin": form_app,  # Админ-панель интегрирована в основное приложение
})


if __name__ == "__main__":
    run_simple("127.0.0.1", 5050, application, use_debugger=True, use_reloader=True)
