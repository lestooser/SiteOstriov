from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from ..database.db import db  # Используем централизованный экземпляр db

class AdminUser(db.Model, UserMixin):
    __tablename__ = 'admin_user'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    role = db.Column(db.String(50), default='admin')  # Для возможного расширения с ролями
    
    # Связи с другими моделями
    content_versions = db.relationship('ContentVersion', backref='admin', lazy=True)
    content_changes = db.relationship('ContentChange', backref='admin', lazy=True)
    files = db.relationship('File', backref='admin', lazy=True)
    
    def set_password(self, password):
        """Установка хеша пароля с использованием PBKDF2"""
        self.password_hash = generate_password_hash(password, method='pbkdf2:sha256', salt_length=12)
    
    def check_password(self, password):
        """Проверка пароля"""
        return check_password_hash(self.password_hash, password)
    
    def is_active(self):
        # Проверка активности пользователя
        return self.is_active