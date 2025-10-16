from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_caching import Cache

# Инициализация расширений Flask
db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()
cache = Cache()

def init_db(app):
    """Инициализация базы данных и связанных расширений"""
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    cache.init_app(app)
    
    # Настройка Flask-Login
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Пожалуйста, войдите для доступа к этой странице.'
    
    @login_manager.user_loader
    def load_user(user_id):
        from hunt_app.models.admin_user import AdminUser
        return AdminUser.query.get(int(user_id))
    
    return db