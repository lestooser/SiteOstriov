"""
Утилита для кэширования контента.

Содержит функции для работы с кэшем контента и управления кэшированием.
"""
from flask import current_app
from flask_caching import Cache
import json
import os
from datetime import datetime


class ContentCache:
    """Класс для управления кэшированием контента"""
    
    def __init__(self, app=None):
        self.cache = None
        if app is not None:
            self.init_app(app)
    
    def init_app(self, app):
        """Инициализация кэша для приложения"""
        # Используем настройки из конфигурации приложения
        cache_config = {
            'CACHE_TYPE': app.config.get('CACHE_TYPE', 'simple'),
            'CACHE_DEFAULT_TIMEOUT': app.config.get('CACHE_DEFAULT_TIMEOUT', 300)  # 5 минут по умолчанию
        }
        
        if app.config.get('CACHE_REDIS_URL'):
            cache_config['CACHE_REDIS_URL'] = app.config.get('CACHE_REDIS_URL')
        
        self.cache = Cache(app, config=cache_config)
    
    def get_current_content(self):
        """Получение текущего контента с кэшированием"""
        if self.cache is None:
            # Если кэш не инициализирован, используем базовую логику
            from ..services.content_service import ContentService
            return ContentService.load_all_content()
        
        cached_content = self.cache.get('current_content')
        if cached_content is None:
            # Загружаем контент через сервис
            from ..services.content_service import ContentService
            current_content = ContentService.load_all_content()
            
            # Кэшируем на 5 минут
            self.cache.set('current_content', current_content, timeout=300)
            return current_content
        
        return cached_content
    
    def clear_content_cache(self):
        """Очистка кэша контента"""
        if self.cache:
            self.cache.delete('current_content')
    
    def invalidate_content_cache(self):
        """Инвалидация кэша контента (синоним для очистки)"""
        self.clear_content_cache()
    
    def get_content_by_type(self, content_type):
        """Получение контента определенного типа с кэшированием"""
        if self.cache is None:
            from ..services.content_service import ContentService
            all_content = ContentService.load_all_content()
            return all_content.get(content_type)
        
        cache_key = f'content_{content_type}'
        cached_content = self.cache.get(cache_key)
        
        if cached_content is None:
            from ..services.content_service import ContentService
            all_content = ContentService.load_all_content()
            content = all_content.get(content_type)
            
            # Кэшируем на 5 минут
            self.cache.set(cache_key, content, timeout=300)
            return content
        
        return cached_content
    
    def clear_content_type_cache(self, content_type):
        """Очистка кэша для определенного типа контента"""
        if self.cache:
            cache_key = f'content_{content_type}'
            self.cache.delete(cache_key)
    
    def get_cache_stats(self):
        """Получение статистики кэша"""
        if self.cache:
            # Для простого кэша возвращаем базовую информацию
            return {
                'backend': self.cache.config.get('CACHE_TYPE', 'unknown'),
                'timeout': self.cache.default_timeout
            }
        return None
    
    def clear_all_cache(self):
        """Очистка всего кэша"""
        if self.cache:
            # Для простого кэша очищаем все ключи
            # В зависимости от типа кэша может потребоваться другая логика
            try:
                self.cache.clear()
            except AttributeError:
                # Если метод clear не поддерживается, удаляем известные ключи
                self.cache.delete('current_content')
                # Удаляем кэши по типам контента
                for content_type in ['hunt_types', 'season_announces', 'services', 'sights', 'site', 'cta', 'video', 'map', 'partner', 'contacts', 'gallery']:
                    self.cache.delete(f'content_{content_type}')


# Глобальный экземпляр кэша
content_cache = ContentCache()


def init_cache(app):
    """Инициализация кэша для приложения"""
    content_cache.init_app(app)


def get_current_content():
    """Получение текущего контента с кэшированием (обертка)"""
    return content_cache.get_current_content()


def clear_content_cache():
    """Очистка кэша контента (обертка)"""
    content_cache.clear_content_cache()


def invalidate_content_cache():
    """Инвалидация кэша контента (обертка)"""
    content_cache.invalidate_content_cache()


def get_content_by_type(content_type):
    """Получение контента определенного типа с кэшированием (обертка)"""
    return content_cache.get_content_by_type(content_type)


def clear_content_type_cache(content_type):
    """Очистка кэша для определенного типа контента (обертка)"""
    content_cache.clear_content_type_cache(content_type)