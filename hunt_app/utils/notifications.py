"""
Модуль для работы с уведомлениями системы.

Содержит классы и функции для отправки уведомлений о различных событиях в системе.
"""
from flask import flash, current_app
from ..models.admin_user import AdminUser
from datetime import datetime


class NotificationService:
    """Сервис для работы с уведомлениями"""
    
    @staticmethod
    def notify_content_saved(content_type, content_key, admin_id, description=None):
        """
        Уведомление о сохранении контента
        
        Args:
            content_type (str): Тип сохраненного контента
            content_key (str): Ключ сохраненного контента
            admin_id (int): ID администратора, сохранившего контент
            description (str, optional): Описание изменений
        """
        admin = AdminUser.query.get(admin_id) if admin_id else None
        admin_name = admin.username if admin else f"ID: {admin_id}"
        
        message = f"Контент '{content_type}' с ключом '{content_key}' успешно сохранен пользователем {admin_name}"
        if description:
            message += f". Описание: {description}"
        
        # Записываем в лог
        current_app.logger.info(message)
        
        # Добавляем flash-уведомление, если возможно
        try:
            flash(message, 'success')
        except RuntimeError:
            # Если нет активного запроса, flash не сработает - просто логируем
            pass
    
    @staticmethod
    def notify_content_updated(content_type, content_key, admin_id, description=None):
        """
        Уведомление обновлении контента
        
        Args:
            content_type (str): Тип обновленного контента
            content_key (str): Ключ обновленного контента
            admin_id (int): ID администратора, обновившего контент
            description (str, optional): Описание изменений
        """
        admin = AdminUser.query.get(admin_id) if admin_id else None
        admin_name = admin.username if admin else f"ID: {admin_id}"
        
        message = f"Контент '{content_type}' с ключом '{content_key}' обновлен пользователем {admin_name}"
        if description:
            message += f". Описание: {description}"
        
        # Записываем в лог
        current_app.logger.info(message)
        
        # Добавляем flash-уведомление, если возможно
        try:
            flash(message, 'info')
        except RuntimeError:
            # Если нет активного запроса, flash не сработает - просто логируем
            pass
    
    @staticmethod
    def notify_content_deleted(content_type, content_key, admin_id):
        """
        Уведомление об удалении контента
        
        Args:
            content_type (str): Тип удаленного контента
            content_key (str): Ключ удаленного контента
            admin_id (int): ID администратора, удалившего контент
        """
        admin = AdminUser.query.get(admin_id) if admin_id else None
        admin_name = admin.username if admin else f"ID: {admin_id}"
        
        message = f"Контент '{content_type}' с ключом '{content_key}' удален пользователем {admin_name}"
        
        # Записываем в лог
        current_app.logger.warning(message)
        
        # Добавляем flash-уведомление, если возможно
        try:
            flash(message, 'warning')
        except RuntimeError:
            # Если нет активного запроса, flash не сработает - просто логируем
            pass
    
    @staticmethod
    def notify_rollback_performed(version_id, content_type, content_key, admin_id):
        """
        Уведомление о выполнении отката к предыдущей версии
        
        Args:
            version_id (int): ID версии, которой выполнен откат
            content_type (str): Тип контента
            content_key (str): Ключ контента
            admin_id (int): ID администратора, выполнившего откат
        """
        admin = AdminUser.query.get(admin_id) if admin_id else None
        admin_name = admin.username if admin else f"ID: {admin_id}"
        
        message = f"Выполнен откат к версии {version_id} контента '{content_type}' с ключом '{content_key}' пользователем {admin_name}"
        
        # Записываем в лог
        current_app.logger.info(message)
        
        # Добавляем flash-уведомление, если возможно
        try:
            flash(message, 'info')
        except RuntimeError:
            # Если нет активного запроса, flash не сработает - просто логируем
            pass
    
    @staticmethod
    def notify_backup_created(backup_path):
        """
        Уведомление о создании резервной копии
        
        Args:
            backup_path (str): Путь к созданной резервной копии
        """
        message = f"Создана резервная копия контента: {backup_path}"
        
        # Записываем в лог
        current_app.logger.info(message)
        
        # Добавляем flash-уведомление, если возможно
        try:
            flash(message, 'info')
        except RuntimeError:
            # Если нет активного запроса, flash не сработает - просто логируем
            pass

    @staticmethod
    def notify_system_error(error_message, context=None):
        """
        Уведомление об ошибке в системе
        
        Args:
            error_message (str): Сообщение об ошибке
            context (str, optional): Контекст ошибки
        """
        message = f"Ошибка в системе: {error_message}"
        if context:
            message += f" (Контекст: {context})"
        
        # Записываем в лог
        current_app.logger.error(message)
        
        # Добавляем flash-уведомление, если возможно
        try:
            flash(message, 'error')
        except RuntimeError:
            # Если нет активного запроса, flash не сработает - просто логируем
            pass


# Глобальный экземпляр сервиса уведомлений
notification_service = NotificationService()