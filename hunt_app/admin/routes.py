from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, jsonify
from flask_login import login_required, current_user
from datetime import datetime
import json
import os

# Импортируем модели
from ..models.admin_user import AdminUser, db
from ..models.content_models import ContentVersion, ContentChange, File

# Импортируем сервисы
from ..services.content_service import ContentService
from ..services.version_service import VersionService
from ..utils.cache import clear_content_cache
from ..utils.notifications import notification_service

# Создаем Blueprint для админ-панели
bp = Blueprint('admin', __name__)

@bp.route("/")
def admin_index():
    """Главная страница админ-панели - перенаправление в зависимости от статуса авторизации"""
    from flask_login import current_user
    from flask import redirect, url_for
    if current_user.is_authenticated:
        return redirect(url_for('admin.dashboard'))
    else:
        return redirect(url_for('auth.login'))

@bp.route("/dashboard")
@login_required
def dashboard():
    """Главная страница админ-панели"""
    # Получаем статистику
    total_changes = ContentChange.query.count()
    total_admins = AdminUser.query.count()
    recent_changes = ContentChange.query.order_by(ContentChange.changed_at.desc()).limit(10).all()
    
    # Статистика по типам контента
    content_stats = {}
    for content_type in ['hunt_types', 'season_announces', 'services', 'sights']:
        count = ContentVersion.query.filter_by(
            content_type=content_type,
            is_current=True
        ).count()
        content_stats[content_type] = count
    
    return render_template('admin/dashboard.html',
                          total_changes=total_changes,
                          total_admins=total_admins,
                          recent_changes=recent_changes,
                          content_stats=content_stats)

@bp.route("/content")
@login_required
def content():
    """Страница редактирования контента"""
    # Загружаем текущий контент из базы данных через сервис
    content = ContentService.load_all_content()
    return render_template('admin/content.html', content=content)


@bp.route("/gallery")
@login_required
def gallery():
    """Страница управления галереей"""
    # Загружаем текущий контент из базы данных через сервис
    content = ContentService.load_all_content()
    return render_template('admin/gallery.html', content=content)
@bp.route("/content/edit", methods=['POST'])
@login_required
def edit_content():
    """Обновление контента"""
    try:
        content_type = request.form.get('content_type')
        content_key = request.form.get('content_key')
        content_data = json.loads(request.form.get('content_data', '{}'))
        
        # Сохраняем контент через сервис
        new_version = ContentService.save_content(
            content_type=content_type,
            content_key=content_key,
            content_data=content_data,
            admin_id=current_user.id,
            description=f"Updated via admin panel by {current_user.username}"
        )
        
        # Обновляем content.json
        ContentService.update_content_json()
        
        # Инвалидируем кэш
        clear_content_cache()
        
        # Уведомление об обновлении контента (уже отправляется в сервисе)
        return redirect(url_for('admin.content'))
    
    except Exception as e:
        notification_service.notify_system_error(f'Ошибка при обновлении контента: {str(e)}', 'admin.edit_content')
        return redirect(url_for('admin.content'))

@bp.route("/content/delete", methods=['POST'])
@login_required
def delete_content():
    """Удаление контента"""
    try:
        content_type = request.form.get('content_type')
        content_key = request.form.get('content_key')
        
        if not content_type or not content_key:
            return jsonify({'success': False, 'error': 'Тип контента и ключ обязательны'})
        
        # Удаляем контент через сервис
        success = ContentService.delete_content(
            content_type=content_type,
            content_key=content_key,
            admin_id=current_user.id
        )
        
        if not success:
            return jsonify({'success': False, 'error': 'Контент не найден'})
        
        # Обновить content.json
        ContentService.update_content_json()
        
        # Инвалидируем кэш
        clear_content_cache()
        
        return jsonify({'success': True})
    
    except Exception as e:
        db.session.rollback()
        notification_service.notify_system_error(f'Ошибка при удалении контента: {str(e)}', 'admin.delete_content')
        return jsonify({'success': False, 'error': str(e)})


@bp.route("/content/history")
@login_required
def content_history():
    """История изменений контента"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    # Получить фильтры
    content_type = request.args.get('content_type')
    content_key = request.args.get('content_key')
    
    # Получить историю изменений через сервис
    changes = ContentService.get_content_history(content_type, content_key, limit=per_page*(page+1))  # Получаем больше для пагинации
    
    # Применить пагинацию вручную, так как сервис возвращает список
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    paginated_changes = changes[start_idx:end_idx]
    
    # Создаем объект пагинации вручную
    class Pagination:
        def __init__(self, items, page, per_page, total):
            self.items = items
            self.page = page
            self.per_page = per_page
            self.total = total
            self.pages = (total + per_page - 1) // per_page
            self.has_prev = page > 1
            self.has_next = page < self.pages
            self.prev_num = page - 1
            self.next_num = page + 1
            
    changes_pagination = Pagination(paginated_changes, page, per_page, len(changes))
            
    return render_template('admin/history.html', changes=changes_pagination)
            
@bp.route("/files")
@login_required
def files():
    """Управление файлами"""
    files = File.query.filter_by(is_active=True).all()
    return render_template('admin/files.html', files=files)
            
            
@bp.route("/changes/<int:change_id>/details")
@login_required
def change_details(change_id):
    """Детали изменения"""
    change = ContentChange.query.get_or_404(change_id)
    return jsonify({
        'old_value': change.old_value,
        'new_value': change.new_value
    })
            
            
@bp.route("/versions/<int:version_id>/rollback", methods=['POST'])
@login_required
def rollback_version(version_id):
    """Откат к версии"""
    try:
        # Выполнить откат через сервис
        rollback_version_obj = VersionService.rollback_to_version(version_id, current_user.id)
            
        # Обновить content.json
        ContentService.update_content_json()
            
        # Инвалидируем кэш
        clear_content_cache()
            
        return jsonify({'success': True})
            
    except ValueError as e:
        notification_service.notify_system_error(f'Ошибка при откате версии: {str(e)}', 'admin.rollback_version')
        return jsonify({'success': False, 'error': str(e)})
    except Exception as e:
        db.session.rollback()
        notification_service.notify_system_error(f'Ошибка при откате версии: {str(e)}', 'admin.rollback_version')
        return jsonify({'success': False, 'error': str(e)})
            
            
@bp.route("/files/upload", methods=['POST'])
@login_required
def upload_file():
    """Загрузка файла"""
    from werkzeug.utils import secure_filename
    import os
    from datetime import datetime
    import time
            
    if 'files' not in request.files and 'file' not in request.files:
        return jsonify({'success': False, 'error': 'Файл не выбран'})
            
    # Обработка нескольких файлов
    files = request.files.getlist('files') if 'files' in request.files else [request.files['file']]
            
    uploaded_files = []
    for file in files:
        if file.filename == '':
            continue
            
        if file and allowed_file(file.filename):
            # Создаем безопасное имя файла
            filename = secure_filename(file.filename)
            unique_filename = f"{int(time.time())}_{current_user.id}_{filename}"
            
            # Определяем путь загрузки из конфигурации приложения
            upload_folder = current_app.config.get('UPLOAD_FOLDER', os.path.join(current_app.root_path, 'static', 'uploads'))
            os.makedirs(upload_folder, exist_ok=True)
            
            filepath = os.path.join(upload_folder, unique_filename)
            file.save(filepath)
            
            # Сохраняем в базе данных
            db_file = File(
                filename=filename,
                file_type=get_file_type_by_extension(filename),
                size=os.path.getsize(filepath),
                uploaded_by=current_user.id
            )
            
            # Сохраняем путь к файлу относительно папки static
            relative_path = os.path.relpath(filepath, start=current_app.root_path)
            # Убираем 'static/' из начала пути, если он там есть
            if relative_path.startswith('static/'):
                db_file.filepath = relative_path[7:] # убираем 'static/'
            else:
                db_file.filepath = relative_path
            
            db.session.add(db_file)
            uploaded_files.append(db_file)
            
    db.session.commit()
            
    return jsonify({
        'success': True,
        'message': f'Загружено файлов: {len(uploaded_files)}',
        'files': [{'id': f.id, 'filepath': f.filepath} for f in uploaded_files]
    })
            
            
@bp.route("/files/delete", methods=['POST'])
@login_required
def delete_file():
    """Удаление файла"""
    filepath = request.form.get('filepath')
            
    if not filepath:
        return jsonify({'success': False, 'error': 'Путь к файлу не указан'})
            
    try:
        # Найти файл в базе данных
        file_record = File.query.filter_by(filepath=filepath).first()
        if file_record:
            # Удалить физически
            full_path = os.path.join(current_app.root_path, filepath)
            if os.path.exists(full_path):
                os.remove(full_path)
            
            # Удалить запись из базы данных
            db.session.delete(file_record)
            db.session.commit()
            
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': 'Файл не найден в базе данных'})
    except Exception as e:
        notification_service.notify_system_error(f'Ошибка при удалении файла: {str(e)}', 'admin.delete_file')
        return jsonify({'success': False, 'error': str(e)})
            
            
def allowed_file(filename):
    """Проверка разрешенного расширения файла"""
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'doc', 'docx'}
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS
            
            
def get_file_type_by_extension(filename):
    """Определение типа файла по расширению"""
    ext = filename.rsplit('.', 1)[1].lower()
    if ext in ['png', 'jpg', 'jpeg', 'gif']:
        return 'image'
    elif ext == 'pdf':
        return 'document'
    elif ext in ['doc', 'docx']:
        return 'document'
    else:
        return 'other'