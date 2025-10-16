from flask import Flask
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy

# Инициализация расширений
db = SQLAlchemy()
login_manager = LoginManager()

def create_auth_module(app):
    """Инициализация модуля аутентификации"""
    db.init_app(app)
    login_manager.init_app(app)
    
    # Настройка Flask-Login
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Пожалуйста, войдите для доступа к этой странице.'
    
    return db, login_manager