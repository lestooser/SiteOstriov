"""
Скрипт для исправления путей к изображениям в content.json
Удаляет префикс 'static/' из всех путей к изображениям
"""
import json
import os

def normalize_image_paths_recursive(obj):
    """
    Рекурсивная нормализация путей к изображениям в данных
    """
    if isinstance(obj, dict):
        normalized = {}
        for key, value in obj.items():
            if key == 'images' and isinstance(value, list):
                # Обрабатываем список изображений
                normalized[key] = []
                for img_path in value:
                    if isinstance(img_path, str) and img_path.startswith('static/'):
                        normalized[key].append(img_path[7:])  # убираем 'static/'
                    else:
                        normalized[key].append(img_path)
            elif isinstance(value, (dict, list)):
                normalized[key] = normalize_image_paths_recursive(value)
            else:
                normalized[key] = value
        return normalized
    elif isinstance(obj, list):
        normalized = []
        for item in obj:
            if isinstance(item, (dict, list)):
                normalized.append(normalize_image_paths_recursive(item))
            else:
                normalized.append(item)
        return normalized
    else:
        return obj

def fix_content_json():
    """
    Исправление content.json - нормализация путей к изображениям
    """
    content_file_path = os.path.join(os.path.dirname(__file__), 'content.json')
    
    # Читаем текущий файл
    with open(content_file_path, 'r', encoding='utf-8') as f:
        content = json.load(f)
    
    # Нормализуем пути
    normalized_content = normalize_image_paths_recursive(content)
    
    # Записываем обратно
    with open(content_file_path, 'w', encoding='utf-8') as f:
        json.dump(normalized_content, f, ensure_ascii=False, indent=2)
    
    print("Пути к изображениям в content.json успешно нормализованы")

if __name__ == "__main__":
    fix_content_json()