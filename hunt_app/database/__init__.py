"""
Модуль инициализации базы данных для приложения hunt_app.

Этот модуль предоставляет централизованную точку доступа к расширениям Flask-SQLAlchemy,
Flask-Login, Flask-Migrate и Flask-Caching для приложения.
"""
from .db import db, login_manager, migrate, cache, init_db

__all__ = ['db', 'login_manager', 'migrate', 'cache', 'init_db']