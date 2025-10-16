from flask import Flask
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy

def create_admin_module(app):
    """Инициализация модуля админ-панели"""
    # Модуль админ-панели не требует дополнительной инициализации,
    # так как использует те же расширения, что и модуль аутентификации
    pass