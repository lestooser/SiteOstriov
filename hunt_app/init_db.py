import os
import sys
# Добавляем корневую директорию проекта в путь для импорта
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from flask import Flask
from hunt_app.database.db import db # Обновлено для использования централизованной базы данных
from hunt_app.models.admin_user import AdminUser
from hunt_app.models.content_models import ContentVersion, ContentChange, File
from hunt_app.config import Config

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)
    return app

def init_db():
    app = create_app()
    with app.app_context():
        # Создаем все таблицы
        db.create_all()
        
        # Создаем первого администратора, если он не существует
        admin = AdminUser.query.filter_by(username='admin').first()
        if not admin:
            admin = AdminUser(
                username='admin',
                email='admin@hunt-app.local',
                is_active=True,
                role='admin'
            )
            admin.set_password('admin123') # В продакшене использовать более надежный пароль
            db.session.add(admin)
            db.session.commit()
            print("Создан пользователь admin с паролем admin123")
        else:
            print("Пользователь admin уже существует")

if __name__ == '__main__':
    init_db()