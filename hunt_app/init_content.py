"""
Скрипт для инициализации базового контента в системе.
"""
import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
from hunt_app.config import Config
from hunt_app.database.db import init_db, db
from hunt_app.models.admin_user import AdminUser
from hunt_app.models.content_models import ContentVersion, ContentChange, File
from hunt_app.services.content_service import ContentService


def init_content():
    """
    Инициализация базового контента
    """
    # Создаем Flask-приложение
    app = Flask(__name__)
    app.config.from_object(Config)
    
    # Инициализируем расширения
    init_db(app)
    
    with app.app_context():
        # Проверяем, есть ли уже какие-то данные в системе
        existing_versions = ContentVersion.query.count()
        if existing_versions > 0:
            print("Контент уже существует, пропускаем инициализацию")
            return
        
        # Получаем администратора для создания контента
        admin = AdminUser.query.filter_by(username='admin').first()
        if not admin:
            print("Администратор 'admin' не найден, инициализация прервана")
            return
        
        admin_id = admin.id
        
        # Базовый контент для сайта
        base_content = {
            'site': {
                'title': 'Охотничье хозяйство «Энергия»',
                'tagline': 'Организация охоты в Московской области'
            },
            'cta': {
                'button_text': 'Заполнить заявление'
            },
            'services': [
                {
                    'icon': 'icon-hunt',
                    'title': 'Организация охоты',
                    'text': 'Полный комплекс услуг по организации охоты'
                },
                {
                    'icon': 'icon-fish',
                    'title': 'Рыболовный туризм',
                    'text': 'Организация рыболовных поездок'
                },
                {
                    'icon': 'icon-lodge',
                    'title': 'Проживание',
                    'text': 'Уютные домики для комфортного проживания'
                }
            ],
            'hunt_types': [
                {
                    'title': 'Охота на кабана',
                    'price': 'от 8000 руб./сутки',
                    'slug': 'boar-hunt',
                    'images': ['static/image/Изображение WhatsApp 2025-09-03 в 11.50.33_8c4f5fa1.jpg']
                },
                {
                    'title': 'Охота на лося',
                    'price': 'от 10000 руб./сутки',
                    'slug': 'moose-hunt',
                    'images': ['static/image/Изображение WhatsApp 2025-09-03 в 11.50.33_122fd094.jpg']
                }
            ],
            'season_announces': [
                {
                    'title': 'Сезон охоты на лося',
                    'period': '1 июня - 31 августа',
                    'note': 'Специальные условия для постоянных клиентов'
                }
            ],
            'sights': [
                {
                    'name': 'Озеро Белое',
                    'images': ['static/image/Изображение WhatsApp 2025-10-08 в 20.37.37_c9bcd33d.jpg']
                },
                {
                    'name': 'Река Сестра',
                    'images': ['static/image/Изображение WhatsApp 2025-10-13 в 08:49.51_d9f6db2a.jpg']
                }
            ],
            'gallery': {
                'enabled': True,
                'images': [
                    'static/image/Изображение WhatsApp 2025-09-03 в 11.50.33_8c4f5fa1.jpg',
                    'static/image/Изображение WhatsApp 2025-09-03 в 11.50.33_122fd094.jpg',
                    'static/image/Изображение WhatsApp 2025-10-08 в 20.37.37_c9bcd33d.jpg',
                    'static/image/Изображение WhatsApp 2025-10-13 в 08:49.51_d9f6db2a.jpg'
                ]
            },
            'video': {
                'enabled': False,
                'embed_html': ''
            },
            'map': {
                'enabled': True,
                'embed_html': '<iframe src="https://yandex.ru/map-widget/v1/?um=constructor%3A..."></iframe>'
            },
            'partner': {
                'name': 'ООО "Рыболов-Тур"',
                'url': 'https://fish-tour.example.com'
            },
            'contacts': {
                'email': 'info@hunt-energy.ru',
                'address': 'Московская обл., Наро-Фоминский р-н, д. Охотничье',
                'copyright': '© 2025 Охотничье хозяйство «Энергия». Все права защищены.'
            }
        }
        
        # Сохраняем каждый тип контента
        for content_type, content_data in base_content.items():
            if isinstance(content_data, list):
                # Для списковых типов создаем отдельные записи
                if content_type in ['hunt_types', 'season_announces', 'services', 'sights']:
                    for item in content_data:
                        if isinstance(item, dict) and 'slug' in item:
                            content_key = item['slug']
                        elif isinstance(item, dict) and 'title' in item:
                            content_key = item['title'].lower().replace(' ', '-').replace('/', '-')
                        else:
                            content_key = f"{content_type}_{len(content_data)}"
                        
                        ContentService.save_content(
                            content_type=content_type,
                            content_key=content_key,
                            content_data=item,
                            admin_id=admin_id,
                            description=f"Базовая инициализация {content_type}"
                        )
                else:
                    # Для других списков создаем одну запись
                    content_key = content_type
                    ContentService.save_content(
                        content_type=content_type,
                        content_key=content_key,
                        content_data=content_data,
                        admin_id=admin_id,
                        description=f"Базовая инициализация {content_type}"
                    )
            else:
                # Для одиночных элементов
                content_key = content_type
                ContentService.save_content(
                    content_type=content_type,
                    content_key=content_key,
                    content_data=content_data,
                    admin_id=admin_id,
                    description=f"Базовая инициализация {content_type}"
                )
        
        print("Базовый контент успешно инициализирован")
        
        # Обновляем content.json
        ContentService.update_content_json()


if __name__ == '__main__':
    init_content()