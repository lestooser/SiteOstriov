from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from ..database.db import db  # Изменено для использования централизованной базы данных

class ContentVersion(db.Model):
    __tablename__ = 'content_version'
    
    id = db.Column(db.Integer, primary_key=True)
    content_type = db.Column(db.String(50), nullable=False)  # 'hunt_types', 'season_announces', 'gallery', etc.
    content_key = db.Column(db.String(100))  # Ключ конкретного элемента (slug для hunt_types)
    version_number = db.Column(db.Integer, nullable=False)
    content_data = db.Column(db.JSON, nullable=False)  # JSON-представление измененного контента
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('admin_user.id'), nullable=False)
    is_current = db.Column(db.Boolean, default=True)  # Является ли текущей версией
    change_description = db.Column(db.Text)  # Описание изменений (опционально)
    
    # Связь с пользователем уже определена в модели AdminUser через backref
    
    @classmethod
    def create_version(cls, content_type, content_key, content_data, admin_id, description=None):
        """Создание новой версии контента"""
        # Сначала снимаем флаг is_current с текущей версии
        current_version = cls.query.filter_by(
            content_type=content_type, 
            content_key=content_key, 
            is_current=True
        ).first()
        
        if current_version:
            current_version.is_current = False
            db.session.add(current_version)
        
        # Определяем следующий номер версии
        max_version = db.session.query(db.func.max(cls.version_number)).filter_by(
            content_type=content_type,
            content_key=content_key
        ).scalar()
        next_version = (max_version or 0) + 1
        
        # Создаем новую версию
        new_version = cls(
            content_type=content_type,
            content_key=content_key,
            version_number=next_version,
            content_data=content_data,
            created_by=admin_id,
            is_current=True,
            change_description=description
        )
        
        db.session.add(new_version)
        db.session.commit()
        
        return new_version


class ContentChange(db.Model):
    __tablename__ = 'content_change'
    
    id = db.Column(db.Integer, primary_key=True)
    content_type = db.Column(db.String(50), nullable=False)
    content_key = db.Column(db.String(100))
    action = db.Column(db.String(20), nullable=False)  # 'create', 'update', 'delete'
    old_value = db.Column(db.JSON)  # Значение до изменения
    new_value = db.Column(db.JSON)  # Значение после изменения
    changed_at = db.Column(db.DateTime, default=datetime.utcnow)
    changed_by = db.Column(db.Integer, db.ForeignKey('admin_user.id'), nullable=False)
    version_id = db.Column(db.Integer, db.ForeignKey('content_version.id'))  # Связь с версией
    
    # Связь с пользователем уже определена в модели AdminUser через backref
    version = db.relationship('ContentVersion', backref='changes')
    
    @classmethod
    def log_change(cls, content_type, content_key, action, old_value, new_value, admin_id, version_id=None):
        """Логирование изменения контента"""
        change = cls(
            content_type=content_type,
            content_key=content_key,
            action=action,
            old_value=old_value,
            new_value=new_value,
            changed_by=admin_id,
            version_id=version_id
        )
        db.session.add(change)
        db.session.commit()
        return change


class File(db.Model):
    __tablename__ = 'file'
    
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)  # Оригинальное имя файла
    filepath = db.Column(db.String(500), nullable=False)  # Путь к файлу в системе
    file_type = db.Column(db.String(50), nullable=False)  # 'image', 'document', etc.
    size = db.Column(db.Integer) # Размер файла в байтах
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('admin_user.id'), nullable=False)
    is_active = db.Column(db.Boolean, default=True)  # Для soft delete
    
    # Связь с пользователем уже определена в модели AdminUser через backref