"""
Сервис для управления контентом.

Содержит функции для сохранения, загрузки и управления контентом в системе.
"""
import json
import os
from datetime import datetime
from flask import current_app
from ..models.content_models import ContentVersion, ContentChange, db
from ..models.admin_user import AdminUser
from ..utils.notifications import notification_service


class ContentService:
    """Сервис для управления контентом"""
    
    @staticmethod
    def _normalize_image_paths(content_data):
        """
        Нормализация путей к изображениям - удаляем префикс 'static/' из путей
        """
        if isinstance(content_data, dict):
            normalized = {}
            for key, value in content_data.items():
                if key == 'images' and isinstance(value, list):
                    # Обрабатываем список изображений
                    normalized[key] = []
                    for img_path in value:
                        if isinstance(img_path, str) and img_path.startswith('static/'):
                            normalized[key].append(img_path[7:])  # убираем 'static/'
                        else:
                            normalized[key].append(img_path)
                elif isinstance(value, (dict, list)):
                    normalized[key] = ContentService._normalize_image_paths(value)
                else:
                    normalized[key] = value
            return normalized
        elif isinstance(content_data, list):
            normalized = []
            for item in content_data:
                if isinstance(item, (dict, list)):
                    normalized.append(ContentService._normalize_image_paths(item))
                else:
                    normalized.append(item)
            return normalized
        else:
            return content_data
    
    @staticmethod
    def save_content(content_type, content_key, content_data, admin_id, description=None):
        """
        Сохранение новой версии контента
        
        Args:
            content_type (str): Тип контента (hunt_types, season_announces и т.д.)
            content_key (str): Ключ контента (slug для hunt_types)
            content_data (dict): Данные контента
            admin_id (int): ID администратора, внесшего изменения
            description (str, optional): Описание изменений
        
        Returns:
            ContentVersion: Созданная версия контента
        """
        # Нормализуем пути к изображениям
        normalized_content_data = ContentService._normalize_image_paths(content_data)
        
        # Получаем старое значение для логирования
        old_content = None
        old_version = ContentVersion.query.filter_by(
            content_type=content_type,
            content_key=content_key,
            is_current=True
        ).first()
        if old_version:
            old_content = old_version.content_data
        
        # Создаем новую версию
        new_version = ContentVersion.create_version(
            content_type=content_type,
            content_key=content_key,
            content_data=normalized_content_data,
            admin_id=admin_id,
            description=description
        )
        
        # Логируем изменение
        ContentChange.log_change(
            content_type=content_type,
            content_key=content_key,
            action='update',
            old_value=old_content,
            new_value=content_data,
            admin_id=admin_id,
            version_id=new_version.id
        )
        
        # Отправляем уведомление о сохранении
        notification_service.notify_content_saved(content_type, content_key, admin_id, description)
        
        return new_version
    
    @staticmethod
    def load_content(content_type, content_key):
        """
        Загрузка текущей версии контента по типу и ключу
        
        Args:
            content_type (str): Тип контента
            content_key (str): Ключ контента
        
        Returns:
            dict: Данные контента или None если не найдено
        """
        version = ContentVersion.query.filter_by(
            content_type=content_type,
            content_key=content_key,
            is_current=True
        ).first()
        
        return version.content_data if version else None
    
    @staticmethod
    def load_all_content():
        """
        Загрузка всего текущего контента из базы данных
        
        Returns:
            dict: Словарь с контентом по типам
        """
        current_content = {}
        
        # Получаем все текущие версии контента
        current_versions = ContentVersion.query.filter_by(is_current=True).all()
        
        # Группируем по типам контента
        content_by_type = {}
        for version in current_versions:
            if version.content_type not in content_by_type:
                content_by_type[version.content_type] = []
            content_by_type[version.content_type].append(version)
        
        # Формируем структуру content.json
        for content_type, versions in content_by_type.items():
            if content_type in ['hunt_types', 'season_announces', 'services', 'sights']:
                current_content[content_type] = [v.content_data for v in versions]
            else:
                # Для одиночных элементов берем последнюю версию
                latest = max(versions, key=lambda x: x.created_at)
                current_content[content_type] = latest.content_data
        
        return current_content
    
    @staticmethod
    def delete_content(content_type, content_key, admin_id):
        """
        Логическое удаление контента (делает версию неактивной)
        
        Args:
            content_type (str): Тип контента
            content_key (str): Ключ контента
            admin_id (int): ID администратора
        
        Returns:
            bool: Успешность операции
        """
        # Найти текущую версию
        current_version = ContentVersion.query.filter_by(
            content_type=content_type,
            content_key=content_key,
            is_current=True
        ).first()
        
        if not current_version:
            return False
        
        # Сделать версию неактивной (soft delete)
        current_version.is_current = False
        
        # Логировать удаление
        ContentChange.log_change(
            content_type=content_type,
            content_key=content_key,
            action='delete',
            old_value=current_version.content_data,
            new_value=None,
            admin_id=admin_id,
            version_id=current_version.id
        )
        
        # Отправляем уведомление об удалении
        notification_service.notify_content_deleted(content_type, content_key, admin_id)
        
        db.session.commit()
        return True
    
    @staticmethod
    def update_content_json():
        """
        Обновление файла content.json на основе текущих версий в базе данных
        """
        # Собираем текущий контент из базы данных
        current_content = ContentService.load_all_content()
        
        # Нормализуем пути к изображениям
        normalized_content = ContentService._normalize_image_paths(current_content)
        
        # Записываем в файл
        content_file_path = os.path.join(current_app.root_path, 'content.json')
        with open(content_file_path, 'w', encoding='utf-8') as f:
            json.dump(normalized_content, f, ensure_ascii=False, indent=2)
        
        # Создаем резервную копию
        backup_path = os.path.join(current_app.root_path, f'content_backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json')
        with open(backup_path, 'w', encoding='utf-8') as f:
            json.dump(normalized_content, f, ensure_ascii=False, indent=2)
            
        # Отправляем уведомление о создании резервной копии
        notification_service.notify_backup_created(backup_path)
    
    @staticmethod
    def get_content_history(content_type=None, content_key=None, limit=None):
        """
        Получение истории изменений контента
        
        Args:
            content_type (str, optional): Тип контента для фильтрации
            content_key (str, optional): Ключ контента для фильтрации
            limit (int, optional): Ограничение количества результатов
            
        Returns:
            list: Список изменений
        """
        query = ContentChange.query.join(AdminUser)
        
        if content_type:
            query = query.filter(ContentChange.content_type == content_type)
            
        if content_key:
            query = query.filter(ContentChange.content_key == content_key)
            
        query = query.order_by(ContentChange.changed_at.desc())
            
        if limit:
            query = query.limit(limit)
            
        return query.all()
    
    @staticmethod
    def get_content_versions(content_type, content_key):
        """
        Получение всех версий для конкретного элемента контента
            
        Args:
            content_type (str): Тип контента
            content_key (str): Ключ контента
            
        Returns:
            list: Список версий
        """
        versions = ContentVersion.query.filter_by(
            content_type=content_type,
            content_key=content_key
        ).order_by(ContentVersion.version_number.desc()).all()
            
        return versions