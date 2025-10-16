from flask import Flask, render_template
import json, os

# Импорты для аутентификации
from flask_login import LoginManager

BASE = os.path.dirname(__file__)

app = Flask(
    __name__,
    static_folder=os.path.join("hunt_app", "static"),
    template_folder=os.path.join("hunt_app", "templates"),
)

# Загрузка конфигурации
from hunt_app.config import Config
app.config.from_object(Config)

# Импорт и инициализация расширений из централизованного модуля
from hunt_app.database.db import init_db, db, login_manager
init_db(app)

# Импорт моделей после инициализации db
from hunt_app.models.admin_user import AdminUser

@login_manager.user_loader
def load_user(user_id):
    return AdminUser.query.get(int(user_id))

# Используем новый способ загрузки контента
from hunt_app.utils.content_loader import load_content_for_landing

# Регистрация блюпринтов аутентификации и админ-панели
from hunt_app.auth.routes import bp as auth_bp
from hunt_app.admin.routes import bp as admin_bp

app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp)

@app.route("/")
def home():
    # Загружаем контент через новый сервис
    content = load_content_for_landing()
    # ВАЖНО: путь без "public/". Он относителен к template_folder
    return render_template("home/main.html", content=content)

if __name__ == "__main__":
    # Инициализация базы данных при запуске
    from hunt_app.init_db import init_db
    init_db()
    app.run(debug=True, port=5050)
