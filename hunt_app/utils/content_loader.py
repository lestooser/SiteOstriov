"""
Модуль для загрузки контента в лендинг.

Содержит функции для загрузки контента из базы данных с учетом системы версионирования.
"""
from ..services.content_service import ContentService
from ..utils.cache import get_current_content


def load_content_for_landing():
    """
    Загрузка текущего контента для лендинга
    
    Returns:
        dict: Словарь с контентом для отображения на лендинге
    """
    # Получаем контент через сервис кэширования
    return get_current_content()


def get_content_by_type(content_type):
    """
    Получение контента определенного типа
    
    Args:
        content_type (str): Тип контента (hunt_types, season_announces и т.д.)
        
    Returns:
        list/dict: Контент указанного типа
    """
    all_content = load_content_for_landing()
    return all_content.get(content_type)


def get_hunt_types():
    """
    Получение всех видов охоты
    
    Returns:
        list: Список видов охоты
    """
    return get_content_by_type('hunt_types') or []


def get_season_announces():
    """
    Получение сезонных анонсов
    
    Returns:
        list: Список сезонных анонсов
    """
    return get_content_by_type('season_announces') or []


def get_services():
    """
    Получение услуг
    
    Returns:
        list: Список услуг
    """
    return get_content_by_type('services') or []


def get_sights():
    """
    Получение достопримечательностей
    
    Returns:
        list: Список достопримечательностей
    """
    return get_content_by_type('sights') or []


def get_site_info():
    """
    Получение информации о сайте
    
    Returns:
        dict: Информация о сайте
    """
    return get_content_by_type('site') or {}


def get_cta_info():
    """
    Получение информации для призыва к действию
    
    Returns:
        dict: Информация для призыва к действию
    """
    return get_content_by_type('cta') or {}


def get_gallery():
    """
    Получение галереи
    
    Returns:
        dict: Информация о галерее
    """
    return get_content_by_type('gallery') or {}


def get_video():
    """
    Получение видео
    
    Returns:
        dict: Информация о видео
    """
    return get_content_by_type('video') or {}


def get_map():
    """
    Получение карты
    
    Returns:
        dict: Информация о карте
    """
    return get_content_by_type('map') or {}


def get_partner():
    """
    Получение партнера
    
    Returns:
        dict: Информация о партнере
    """
    return get_content_by_type('partner') or {}


def get_contacts():
    """
    Получение контактов
    
    Returns:
        dict: Контактная информация
    """
    return get_content_by_type('contacts') or {}