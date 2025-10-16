"""
Сервис для управления версиями контента.

Содержит функции для отката к предыдущим версиям и управления историей изменений.
"""
import json
import os
from datetime import datetime
from flask import current_app
from ..models.content_models import ContentVersion, ContentChange, db
from ..models.admin_user import AdminUser
from ..utils.notifications import notification_service


class VersionService:
    """Сервис для управления версиями контента"""
    
    @staticmethod
    def rollback_to_version(version_id, admin_id):
        """
        Откат к определенной версии
            
        Args:
            version_id (int): ID версии, которой нужно откатиться
            admin_id (int): ID администратора, выполняющего откат
            
        Returns:
            ContentVersion: Новая версия, созданная в результате отката
        """
        # Найти версию
        target_version = ContentVersion.query.get_or_404(version_id)
            
        # Проверить, что это не текущая версия
        if target_version.is_current:
            raise ValueError("Эта версия уже является текущей")
            
        # Снять флаг is_current с текущей версии
        current_version = ContentVersion.query.filter_by(
            content_type=target_version.content_type,
            content_key=target_version.content_key,
            is_current=True
        ).first()
            
        if current_version:
            current_version.is_current = False
            db.session.add(current_version)
            
        # Создать новую версию на основе целевой
        rollback_version = ContentVersion(
            content_type=target_version.content_type,
            content_key=target_version.content_key,
            version_number=target_version.version_number + 1,
            content_data=target_version.content_data,
            created_by=admin_id,
            is_current=True,
            change_description=f"Rollback to version {target_version.version_number} by admin {admin_id}"
        )
            
        db.session.add(rollback_version)
            
        # Логировать изменение
        ContentChange.log_change(
            content_type=target_version.content_type,
            content_key=target_version.content_key,
            action='rollback',
            old_value=current_version.content_data if current_version else None,
            new_value=target_version.content_data,
            admin_id=admin_id,
            version_id=rollback_version.id
        )
            
        db.session.commit()
            
        # Отправляем уведомление об откате
        notification_service.notify_rollback_performed(version_id, target_version.content_type, target_version.content_key, admin_id)
            
        return rollback_version
            
    @staticmethod
    def compare_versions(version1_id, version2_id):
        """
        Сравнение двух версий контента
            
        Args:
            version1_id (int): ID первой версии
            version2_id (int): ID второй версии
            
        Returns:
            dict: Словарь с различиями между версиями
        """
        version1 = ContentVersion.query.get_or_404(version1_id)
        version2 = ContentVersion.query.get_or_404(version2_id)
            
        # Простое сравнение JSON-объектов
        diff = VersionService._compare_json_objects(version1.content_data, version2.content_data)
            
        return {
            'version1_id': version1_id,
            'version2_id': version2_id,
            'differences': diff,
            'version1_data': version1.content_data,
            'version2_data': version2.content_data
        }
            
    @staticmethod
    def _compare_json_objects(obj1, obj2):
        """
        Внутренняя функция для сравнения двух JSON-объектов
            
        Args:
            obj1: Первый объект для сравнения
            obj2: Второй объект для сравнения
            
        Returns:
            dict: Словарь с различиями
        """
        def compare_recursive(o1, o2, path=""):
            result = {}
            
            if isinstance(o1, dict) and isinstance(o2, dict):
                all_keys = set(o1.keys()) | set(o2.keys())
                for key in all_keys:
                    new_path = f"{path}.{key}" if path else key
                    if key in o1 and key in o2:
                        sub_diff = compare_recursive(o1[key], o2[key], new_path)
                        if sub_diff:
                            result.update(sub_diff)
                    elif key in o1:
                        result[new_path] = {"removed": o1[key]}
                    else:
                        result[new_path] = {"added": o2[key]}
            elif isinstance(o1, list) and isinstance(o2, list):
                max_len = max(len(o1), len(o2))
                for i in range(max_len):
                    new_path = f"{path}[{i}]" if path else f"[{i}]"
                    if i < len(o1) and i < len(o2):
                        sub_diff = compare_recursive(o1[i], o2[i], new_path)
                        if sub_diff:
                            result.update(sub_diff)
                    elif i < len(o1):
                        result[new_path] = {"removed": o1[i]}
                    else:
                        result[new_path] = {"added": o2[i]}
            else:
                if o1 != o2:
                    result[path] = {"old_value": o1, "new_value": o2}
            
            return result
            
        return compare_recursive(obj1, obj2)
            
    @staticmethod
    def get_version_history(content_type=None, content_key=None, limit=None):
        """
        Получение истории версий контента
            
        Args:
            content_type (str, optional): Тип контента для фильтрации
            content_key (str, optional): Ключ контента для фильтрации
            limit (int, optional): Ограничение количества результатов
            
        Returns:
            list: Список версий
        """
        query = ContentVersion.query
            
        if content_type:
            query = query.filter(ContentVersion.content_type == content_type)
            
        if content_key:
            query = query.filter(ContentVersion.content_key == content_key)
            
        query = query.order_by(ContentVersion.created_at.desc())
            
        if limit:
            query = query.limit(limit)
            
        return query.all()
            
    @staticmethod
    def get_content_at_timestamp(content_type, content_key, timestamp):
        """
        Получение версии контента на определенную дату/время
            
        Args:
            content_type (str): Тип контента
            content_key (str): Ключ контента
            timestamp (datetime): Дата/время для получения версии
            
        Returns:
            dict: Данные контента на указанное время или None
        """
        version = ContentVersion.query.filter(
            ContentVersion.content_type == content_type,
            ContentVersion.content_key == content_key,
            ContentVersion.created_at <= timestamp
        ).order_by(ContentVersion.created_at.desc()).first()
            
        return version.content_data if version else None
            
    @staticmethod
    def restore_from_backup(backup_file_path, admin_id):
        """
        Восстановление из резервной копии
            
        Args:
            backup_file_path (str): Путь к файлу резервной копии
            admin_id (int): ID администратора, выполняющего восстановление
            
        Returns:
            bool: Успешность операции
        """
        try:
            with open(backup_file_path, 'r', encoding='utf-8') as f:
                backup_content = json.load(f)
            
            # Для каждой сущности в резервной копии создаем новую версию
            for content_type, content_data in backup_content.items():
                if isinstance(content_data, list):
                    # Для массивов (hunt_types, season_announces, services, sights)
                    for item in content_data:
                        if isinstance(item, dict):
                            content_key = item.get('slug') or item.get('title') or str(hash(str(item)))
                            ContentVersion.create_version(
                                content_type=content_type,
                                content_key=content_key,
                                content_data=item,
                                admin_id=admin_id,
                                description=f"Restored from backup by admin {admin_id}"
                            )
                else:
                    # Для одиночных элементов (site, cta, video, map, partner, contacts)
                    content_key = content_type
                    ContentVersion.create_version(
                        content_type=content_type,
                        content_key=content_key,
                        content_data=content_data,
                        admin_id=admin_id,
                        description=f"Restored from backup by admin {admin_id}"
                    )
            
            return True
        except Exception as e:
            print(f"Error during backup restoration: {str(e)}")
            return False
            
    @staticmethod
    def get_version_by_number(content_type, content_key, version_number):
        """
        Получение версии по номеру
            
        Args:
            content_type (str): Тип контента
            content_key (str): Ключ контента
            version_number (int): Номер версии
            
        Returns:
            ContentVersion: Найденная версия или None
        """
        version = ContentVersion.query.filter_by(
            content_type=content_type,
            content_key=content_key,
            version_number=version_number
        ).first()
            
        return version
            
    @staticmethod
    def get_current_version(content_type, content_key):
        """
        Получение текущей версии контента
            
        Args:
            content_type (str): Тип контента
            content_key (str): Ключ контента
            
        Returns:
            ContentVersion: Текущая версия или None
        """
        version = ContentVersion.query.filter_by(
            content_type=content_type,
            content_key=content_key,
            is_current=True
        ).first()
            
        return version