import os  # модуль для работы с операционной системой (пути, переменные окружения)
from flask import Flask, render_template, request, send_file, flash, redirect, url_for  # Flask + вспомогательные функции для веб-приложения
from docx import Document  # python-docx — работа с .docx документами
from io import BytesIO  # in-memory байтовый буфер, используется для хранения сгенерированного docx
import smtplib  # модуль для отправки почты по SMTP
from email.message import EmailMessage  # удобный класс для построения MIME-сообщений
from dotenv import load_dotenv  # загрузка переменных окружения из .env
import zipfile  # работа с zip-архивами (docx — это zip)

# Импорты для аутентификации
from flask_login import LoginManager, login_required, current_user
from flask_caching import Cache

# Импорт централизованных расширений
from .database.db import db, login_manager, cache

load_dotenv()  # загрузить переменные окружения из файла .env (если есть)

app = Flask(__name__)  # создать экземпляр Flask приложения
app.secret_key = os.getenv('FLASK_SECRET', 'dev-secret')  # секретный ключ для сессий/flash сообщений (берётся из окружения)

# Импорт конфигурации
from .config import Config

# Применение конфигурации
app.config.from_object(Config)

# Инициализация расширений
from .database.db import init_db
init_db(app)

login_manager.login_view = 'auth.login'
login_manager.login_message = 'Пожалуйста, войдите для доступа к админ-панели.'

# Инициализация кэша (уже инициализирован в init_db)

# Импорт моделей после инициализации db
from .models.admin_user import AdminUser
from .models.content_models import ContentVersion, ContentChange, File
from .utils.cache import init_cache, get_current_content
from .services.content_service import ContentService
from .services.version_service import VersionService
from .utils.notifications import notification_service

@login_manager.user_loader
def load_user(user_id):
    try:
        return AdminUser.query.get(int(user_id))
    except (TypeError, ValueError):
        return None

from .auth.routes import bp as auth_bp
from .admin.routes import bp as admin_bp

app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp)

# Инициализация кэша после создания приложения
init_cache(app)

# Middleware для проверки срока действия сессии
@app.before_request
def check_session_validity():
    """Проверка валидности сессии"""
    from flask import session
    from flask_login import logout_user
    from flask import redirect, url_for, flash
    from datetime import datetime, timedelta
    
    if current_user.is_authenticated:
        # Проверка, не истекла ли сессия (например, через 8 часов)
        session_start = session.get('login_time')
        if session_start:
            elapsed = datetime.utcnow() - datetime.fromisoformat(session_start)
            if elapsed.total_seconds() > 8 * 3600: # 8 часов
                logout_user()
                flash('Время сессии истекло. Пожалуйста, войдите снова.', 'info')
                return redirect(url_for('auth.login'))
            
        # Проверка времени последней активности
        last_activity = session.get('last_activity')
        if last_activity:
            last_activity_time = datetime.fromisoformat(last_activity)
            if datetime.utcnow() - last_activity_time > timedelta(minutes=30):  # 30 минут бездействия
                logout_user()
                flash('Сессия истекла из-за неактивности', 'info')
                return redirect(url_for('auth.login'))
            
        # Обновление времени последней активности
        session['last_activity'] = datetime.utcnow().isoformat()

# Middleware для автоматического сохранения изменений (при необходимости)
@app.before_request
def initialize_app():
    """Инициализация приложения при первом запросе"""
    # Проверка наличия content.json и создание из базы данных если отсутствует
    import json
    import os
    
    content_file_path = os.path.join(app.root_path, 'content.json')
    if not os.path.exists(content_file_path):
        # Создание content.json из базы данных
        try:
            ContentService.update_content_json()
            notification_service.notify_backup_created(content_file_path)
        except Exception as e:
            notification_service.notify_system_error(f"Ошибка при инициализации content.json: {str(e)}", "app.initialize_app")
            
# Обработка ошибок аутентификации
@app.errorhandler(401)
def unauthorized(error):
    return redirect(url_for('auth.login'))

# Конфигурация для генерации документов
TEMPLATE_PATH = os.getenv('TEMPLATE_DOCX_PATH') or os.path.join(os.path.dirname(__file__), 'templates_docx', 'zayavlenie_template.docx')  # путь к шаблону .docx

FIELD_MAP = {  # сопоставление имён полей формы -> токены-заполнители в шаблоне .docx
    'name': 'NAME',
    'secondn': 'SECONDN',
    'thirdn': 'THIRDN',
    'currentadress': 'CURRENTADRESS',
    'phone_number': 'PHONE_NUMBER',
    'zone_number': 'ZONE_NUMBER',
    'obSERIAL': 'obSERIAL',
    'obNUMBER': 'obNUMBER',
    'obDATE': 'obDATE',
    'inn_number': 'INN_NUMBER',
    'persDATE': 'persDATE',
    'persSERIAL': 'persSERIAL',
    'persNUMBER': 'persNUMBER',
    'persADRESS': 'persADRESS',
    'cNAME': 'cNAME',
    'cTHIRDN': 'cTHIRDN',
    'CURRENTDATE': 'CURRENTDATE',
    # общие поля для таблицы охоты
    'huntStart': 'huntStart',
    'huntEnd': 'huntEnd',
}

# Обновление контента в файле при изменениях в базе данных
@app.route('/admin/sync-content', methods=['POST'])
@login_required
def sync_content():
    """Синхронизация контента из базы данных в content.json"""
    try:
        ContentService.update_content_json()
        flash('Контент успешно синхронизирован', 'success')
        return {'success': True}
    except Exception as e:
        notification_service.notify_system_error(f"Ошибка при синхронизации контента: {str(e)}", "app.sync_content")
        flash(f'Ошибка при синхронизации контента: {str(e)}', 'error')
        return {'success': False, 'error': str(e)}, 500

# Middleware для очистки кеша после изменений контента
@app.after_request
def clear_content_cache(response):
    """Очистка кеша контента после изменений"""
    if request.endpoint and 'admin' in request.endpoint and request.method in ['POST', 'PUT', 'PATCH', 'DELETE']:
        from .utils.cache import invalidate_content_cache
        invalidate_content_cache()
    return response
            
            
def generate_docx(data: dict) -> BytesIO:
    """Сгенерировать .docx на основе шаблона, заменяя токены значениями из data.
            
    data: словарь с ключами, соответствующими ключам FIELD_MAP.
    Возвращает BytesIO с содержимым готового .docx.
    """
    if not os.path.exists(TEMPLATE_PATH):
        # если шаблона нет — выбрасываем явную ошибку с подсказкой
        raise FileNotFoundError(f"DOCX template not found at {TEMPLATE_PATH}. Set TEMPLATE_DOCX_PATH or place the template in templates_docx/")
            
    doc = Document(TEMPLATE_PATH)  # открыть шаблон .docx
    # Построить карту заполнителей: токен -> значение и отсортировать токены по длине (длинные первым)
    placeholder_map = {}
    for key, placeholder in FIELD_MAP.items():
        val = data.get(key, '')
        if val is None:
            val = ''
        placeholder_map[placeholder] = val
    sorted_placeholders = sorted(placeholder_map.keys(), key=lambda s: len(s), reverse=True)
            
    # Первый проход — замена в уровнях runs (лучше для форматированного текста),
    # затем как запасной вариант — в paragraph.text
    for paragraph in doc.paragraphs:
        for ph in sorted_placeholders:
            value = placeholder_map.get(ph, '')
            if not value:
                continue
            for run in paragraph.runs:
                if ph in run.text:
                    run.text = run.text.replace(ph, value)
            if ph in paragraph.text:
                paragraph.text = paragraph.text.replace(ph, value)
            
    # Также обработать таблицы — текст в ячейках хранится отдельно
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    for ph in sorted_placeholders:
                        value = placeholder_map.get(ph, '')
                        if not value:
                            continue
                        for run in paragraph.runs:
                            if ph in run.text:
                                run.text = run.text.replace(ph, value)
                        if ph in paragraph.text:
                            paragraph.text = paragraph.text.replace(ph, value)
            
    # Обработка таблиц с перечнем животных: найти строку-шаблон, содержащую плейсхолдер ANIMALS
    animals_list = data.get('animals', []) or []
    hunt_start_val = data.get('huntStart', '')
    hunt_end_val = data.get('huntEnd', '')
            
    for table in doc.tables:
        template_row_idx = None
        # Найти индекс строки, где есть плейсхолдер ANIMALS или normaInDay
        for idx, row in enumerate(table.rows):
            row_text = ' '.join([c.text for c in row.cells])
            if 'ANIMALS' in row_text or 'normaInDay' in row_text:
                template_row_idx = idx
                break
            
        if template_row_idx is None:
            continue
            
        # Сохранить оригинальный текст шаблонной строки до модификации
        template_row = table.rows[template_row_idx]
        template_cells_text = []
        token_cols = {
            'animal': None,
            'norma': None,
            'period': []  # period may occupy one or more cols
        }
        for ci in range(len(template_row.cells)):
            src_text = '\n'.join([p.text for p in template_row.cells[ci].paragraphs])
            template_cells_text.append(src_text)
            # определить, какие колонки содержат какие токены
            low = src_text.lower()
            if 'animals' in low and token_cols['animal'] is None:
                token_cols['animal'] = ci
            if 'normainday' in low or 'normainday'.lower() in low or 'normainday' in src_text.replace(' ', '').lower() or 'norma' in low:
                # heuristic: содержит слово 'norma' или 'normaInDay'
                if token_cols['norma'] is None:
                    token_cols['norma'] = ci
            if 'huntstart' in low or 'huntend' in low or 'с ' in low or 'по ' in low:
                token_cols['period'].append(ci)
            
        # Если нет животных — НЕ удаляем плейсхолдеры ANIMALS/normaInDay,
        # но подставляем общие даты (huntStart/huntEnd) если они есть
        if not animals_list:
            for ci, cell in enumerate(template_row.cells):
                replaced = template_cells_text[ci]
                if hunt_start_val:
                    replaced = replaced.replace('huntStart', hunt_start_val)
                if hunt_end_val:
                    replaced = replaced.replace('huntEnd', hunt_end_val)
                cell.text = replaced
            continue
            
        def _replace_tokens_in_text(text: str, animal_item: dict) -> str:
            # Заменить в произвольном тексте токены на значения
            res = text.replace('ANIMALS', animal_item.get('animal', ''))
            res = res.replace('normaInDay', animal_item.get('norma', ''))
            res = res.replace('huntStart', hunt_start_val or '')
            res = res.replace('huntEnd', hunt_end_val or '')
            return res
            
        # Заполнить строки подряд: template_row_idx + i. Если строки кончились — добавлять новые
        for i, animal_item in enumerate(animals_list):
            target_idx = template_row_idx + i
            if target_idx < len(table.rows):
                target_row = table.rows[target_idx]
            else:
                target_row = table.add_row()
            # Заполнить каждую ячейку
            # Записываем заменённый текст только в колонки, содержащие токены
            # Сначала animal column
            if token_cols.get('animal') is not None:
                ci = token_cols['animal']
                base_text = template_cells_text[ci] if ci < len(template_cells_text) else ''
                target_row.cells[ci].text = _replace_tokens_in_text(base_text, animal_item)
            # norma column
            if token_cols.get('norma') is not None:
                ci = token_cols['norma']
                base_text = template_cells_text[ci] if ci < len(template_cells_text) else ''
                target_row.cells[ci].text = _replace_tokens_in_text(base_text, animal_item)
            # period columns (could be one merged cell or multiple)
            for ci in token_cols.get('period', []):
                if ci < len(target_row.cells):
                    base_text = template_cells_text[ci] if ci < len(template_cells_text) else ''
                    target_row.cells[ci].text = _replace_tokens_in_text(base_text, animal_item)
            
    # Очистка на уровне runs: исправлять случаи, когда Word разделил один логический текст на несколько runs
    def cleanup_paragraph_runs(paragraph):
        runs = paragraph.runs
        i = 0
        while i < len(runs) - 1:
            a = runs[i].text or ''
            b = runs[i+1].text or ''
            a_strip = a.rstrip()
            b_strip = b.lstrip()
            
            # Если a заканчивается на 'г.' и b начинается с 'г.' или 'g.' — удалить повтор из b
            if a_strip.endswith('г.') and (b_strip.startswith('г.') or b_strip.lower().startswith('g.')):
                # убрать первые два символа (г.) у следующего run
                if b_strip.lower().startswith('g.'):
                    runs[i+1].text = b.lstrip()[2:]
                else:
                    runs[i+1].text = b.lstrip()[2:]
                i += 1
                continue
            
            # Если a заканчивается на 'г.' и b начинается с '.' — убрать точку в начале b
            if a_strip.endswith('г.') and b_strip.startswith('.'):
                runs[i+1].text = b.lstrip()[1:]
                i += 1
                continue
            
            # Если точки подряд — оставить одну
            if a_strip.endswith('.') and b_strip.startswith('.'):
                runs[i+1].text = b.lstrip()[1:]
                i += 1
                continue
            
            i += 1
            
    for paragraph in doc.paragraphs:
        cleanup_paragraph_runs(paragraph)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    cleanup_paragraph_runs(paragraph)
            
    bio = BytesIO()  # подготовить in-memory буфер
    doc.save(bio)  # сохранить в буфер
    bio.seek(0)
            
    # Второй проход — открыть .docx как zip и заменить токены в XML-частях
    in_bytes = bio.getvalue()
    in_z = zipfile.ZipFile(BytesIO(in_bytes), 'r')
    out_bio = BytesIO()
    out_z = zipfile.ZipFile(out_bio, 'w', zipfile.ZIP_DEFLATED)
            
    for item in in_z.infolist():
        data_bytes = in_z.read(item.filename)
        # Обрабатывать xml файлы: в них может быть текст из текстбоксов, хедеров и т.д.
        if item.filename.endswith('.xml'):
            try:
                text = data_bytes.decode('utf-8')
            except Exception:
                try:
                    text = data_bytes.decode('cp1251')
                except Exception:
                    text = None
            if text is not None:
                for ph in sorted_placeholders:
                    val = placeholder_map.get(ph, '')
                    # only replace when we actually have a non-empty value
                    if ph in text and val:
                        text = text.replace(ph, val)
                # Очистка повторных пунктуаций (например 'г. г.' -> 'г.')
                try:
                    import re
                    # заменить повторы 'г.' или 'g.' после даты на одно 'г.'
                    text = re.sub(r'([0-9]{1,2}\s+[а-яёА-ЯЁ]+\s+[0-9]{4})(?:\s*[гg]\.)+', r"\1 г.", text, flags=re.IGNORECASE)
                    text = re.sub(r'(?:[гg]\.)\s*(?:[гg]\.)+', 'г.', text, flags=re.IGNORECASE)
                    text = re.sub(r'г\.\s*\.+', 'г.', text)
                    text = re.sub(r'\.\s*\.+', '.', text)
                except Exception:
                    pass
                data_bytes = text.encode('utf-8')
        out_z.writestr(item, data_bytes)
            
    in_z.close()
    out_z.close()
    out_bio.seek(0)
    return out_bio
            
            
def _format_russian_date_from_iso(iso_date: str) -> str:
    """(deprecated) старый формат — заменён на специализированные функции.
            
    Оставлен для обратной совместимости.
    """
    # сохранить поведение — вернуть длинный формат с названием месяца
    return _format_russian_date_long(iso_date)
            
            
def _format_russian_date_short(iso_date: str) -> str:
    """Преобразовать ISO-дату в краткий формат 'DD.MM.YYYY г.'
            
    Если iso_date пустой или нераспознан — используется сегодняшняя дата.
    """
    import datetime
    if not iso_date:
        d = datetime.date.today()
    else:
        try:
            d = datetime.datetime.strptime(iso_date, '%Y-%m-%d').date()
        except Exception:
            try:
                d = datetime.datetime.fromisoformat(iso_date).date()
            except Exception:
                d = datetime.date.today()
    return f"{d.day:02d}.{d.month:02d}.{d.year} г."
            
            
def _format_russian_date_long(iso_date: str) -> str:
    """Преобразовать ISO-дату в длинный формат с полностью написанным месяцем и кавычками у дня:
    пример: «01» февраля 2024 г.
    """
    import datetime
    months = ['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря']
    if not iso_date:
        d = datetime.date.today()
    else:
        try:
            d = datetime.datetime.strptime(iso_date, '%Y-%m-%d').date()
        except Exception:
            try:
                d = datetime.datetime.fromisoformat(iso_date).date()
            except Exception:
                d = datetime.date.today()
    return f'«{d.day:02d}» {months[d.month-1]} {d.year} г.'
            
            
def _prepare_form_data(form) -> dict:
    """Собрать и нормализовать данные из request.form в структуру для подстановки в шаблон.
            
    Возвращает словарь с ключами, соответствующими FIELD_MAP.
    """
    data = {}
    # Копируем сырые значения полей формы в словарь, значения по умолчанию — пустая строка
    for key in FIELD_MAP.keys():
        data[key] = form.get(key, '')
            
    # ФИО и сокращения (инициалы) — берем из полей name и thirdn
    name = (form.get('name') or '').strip()
    thirdn = (form.get('thirdn') or '').strip()
    data['cNAME'] = (name[0].upper() + '.') if name else ''
    data['cTHIRDN'] = (thirdn[0].upper() + '.') if thirdn else ''
            
    # Нормализация obSERIAL — удалить ведущие 'OB' или кириллические 'ОБ'
    obserial = data.get('obSERIAL', '') or ''
    if obserial.upper().startswith('OB'):
        obserial = obserial[2:]
    if obserial.upper().startswith('\u041E\u0411'):
        obserial = obserial[2:]
    data['obSERIAL'] = obserial.strip()
            
    # CURRENTDATE: всегда устанавливаем сегодняшнюю дату в длинном формате
    # (функция `_format_russian_date_long` при пустом аргументе возвращает сегодня)
    data['CURRENTDATE'] = _format_russian_date_long('')
            
    # Форматируем persDATE и obDATE в человекочитаемую русскую форму если есть
    pers = form.get('persDATE', '')
    ob = form.get('obDATE', '')
    if pers:
        data['persDATE'] = _format_russian_date_short(pers)
    else:
        data['persDATE'] = ''
    if ob:
        data['obDATE'] = _format_russian_date_short(ob)
    else:
        data['obDATE'] = ''
            
    # ----- обработка списка животных (animals / animals[] / comma-separated) и норм (norma / norma[])
    # Поддерживаем несколько форм представления массива в форме, т.к. разные фронтенды
    animals_list = []
    # try getlist('animals') and getlist('norma') first (typical Flask usage)
    if hasattr(form, 'getlist'):
        animals_vals = form.getlist('animals') or []
        normas_vals = form.getlist('norma') or []
        # fallback: some clients may send 'animals[]' name
        if not animals_vals:
            animals_vals = form.getlist('animals[]') or []
        if not normas_vals:
            normas_vals = form.getlist('norma[]') or []
    else:
        animals_vals = []
        normas_vals = []
            
    # If still empty, try a single comma-separated field 'animals' and 'norma'
    if not animals_vals:
        raw = form.get('animals') or ''
        if raw:
            animals_vals = [s.strip() for s in raw.split(',') if s.strip()]
    if not normas_vals:
        rawn = form.get('norma') or ''
        if rawn and ',' in rawn:
            normas_vals = [s.strip() for s in rawn.split(',')]
            
    # Собираем пары animal/norma
    for i, a in enumerate(animals_vals):
        name_a = (a or '').strip()
        norma_a = ''
        if i < len(normas_vals):
            norma_a = (normas_vals[i] or '').strip()
        if name_a:
            animals_list.append({'animal': name_a, 'norma': norma_a})
    data['animals'] = animals_list
            
    # Дата начала охоты — общая для списка
    hunt_start_raw = form.get('huntStart') or ''
    data['huntStart'] = _format_russian_date_short(hunt_start_raw) if hunt_start_raw else ''
            
    # Дата окончания — последний день текущего года (формат без 'г.')
    import datetime as _dt
    today = _dt.date.today()
    last_day = _dt.date(today.year, 12, 31)
    months = ['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря']
    # huntEnd в кратком формате
    data['huntEnd'] = f"{last_day.day:02d}.{last_day.month:02d}.{last_day.year} г."
            
    return data
            
            
def send_email_with_attachment(subject: str, body: str, attachment_bytes: BytesIO, filename: str, mail_to: str = None):
    """Отправить письмо с прикреплённым .docx файлом.
            
    Параметры берутся из окружения: SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, MAIL_TO.
    """
    smtp_host = os.getenv('SMTP_HOST')  # SMTP хост
    smtp_port = int(os.getenv('SMTP_PORT', '587'))  # порт (по умолчанию 587)
    smtp_user = os.getenv('SMTP_USER')  # логин пользователя SMTP
    smtp_pass = os.getenv('SMTP_PASS')  # пароль
    env_mail_to = os.getenv('MAIL_TO')  # дефолтный получатель
            
    if mail_to is None:
        mail_to = env_mail_to
            
    # Если настройки SMTP не полные — fallback: сохранить письмо и вложение в локальную папку outbox
    if not smtp_host or not smtp_user or not smtp_pass or not mail_to:
        try:
            import datetime as _dt
            outdir = os.path.join(os.path.dirname(__file__), 'outbox')
            os.makedirs(outdir, exist_ok=True)
            ts = _dt.datetime.now().strftime('%Y%m%d%H%M%S')
            out_base = os.path.join(outdir, f"email_{ts}_{filename}")
            # сохранить attachment
            attachment_bytes.seek(0)
            with open(out_base, 'wb') as f:
                f.write(attachment_bytes.read())
            # сохранить мета-информацию
            meta_path = out_base + '.txt'
            with open(meta_path, 'w', encoding='utf-8') as f:
                f.write(f"Subject: {subject}\nTo: {mail_to}\n\n{body}\n")
            print(f'INFO: SMTP not configured; saved email and attachment to {out_base}(.txt)')
            # вернуть кортеж (sent=False, path)
            return False, out_base
        except Exception as _e:
            raise RuntimeError(f'Failed to save email to outbox: {_e}')
            
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = smtp_user
    msg['To'] = mail_to
    msg.set_content(body)
            
    attachment_bytes.seek(0)
    msg.add_attachment(attachment_bytes.read(), maintype='application', subtype='vnd.openxmlformats-officedocument.wordprocessingml.document', filename=filename)
            
    # Открыть соединение с SMTP сервером, переключиться на TLS, залогиниться и отправить сообщение
    with smtplib.SMTP(smtp_host, smtp_port) as s:
        s.starttls()
        s.login(smtp_user, smtp_pass)
        s.send_message(msg)
    return True, None
            
            
@app.route('/', methods=['GET', 'POST'])
def index():
    # Главная страница — форма и обработчик её отправки
    if request.method == 'POST':
        form = request.form # данные формы
        # Серверная валидация полей
        errors = []
        name = (form.get('name') or '').strip()
        secondn = (form.get('secondn') or '').strip()
        persDATE = (form.get('persDATE') or '').strip()
        phone = (form.get('phone_number') or '').strip()
        inn = (form.get('inn_number') or '').strip()
        persSERIAL = (form.get('persSERIAL') or '').strip()
        persNUMBER = (form.get('persNUMBER') or '').strip()
            
        if not name:
            errors.append('Поле "Имя" обязательно')
        if not secondn:
            errors.append('Поле "Фамилия" желательно заполнить (используется для имени файла)')
        if not persDATE:
            errors.append('Поле "Дата рождения" обязательно')
            
        # Простые проверки по регулярным выражениям
        import re
        if phone and not re.match(r'^\+?[0-9\s\-()]{7,20}$', phone):
            errors.append('Неверный формат телефона')
        if inn and not re.match(r'^(?:\d{10}|\d{12})$', inn):
            errors.append('ИНН должен содержать 10 или 12 цифр')
        if persSERIAL and not re.match(r'^\d{4}$', persSERIAL):
            errors.append('Серия паспорта должна быть 4 цифры')
        if persNUMBER and not re.match(r'^\d{6}$', persNUMBER):
            errors.append('Номер паспорта должен быть 6 цифр')
            
        if errors:
            for e in errors:
                flash(e, 'danger')  # показать ошибки пользователю
            return render_template('index.html', old=form)  # вернуть форму с ранее введёнными данными
            
        data = _prepare_form_data(form)  # подготовить значения для подстановки в шаблон
            
        # Отладочная информация: вывести, какие животные распарсились
        try:
            animals_debug = data.get('animals', [])
            print('DEBUG: parsed animals:', animals_debug)
            # короткое сообщение для UI (видно после редиректа/рендера)
            if animals_debug:
                flash(f"Животных в заявлении: {len(animals_debug)}", 'success')
            else:
                flash('Животных не найдено в данных формы', 'warning')
        except Exception as _e:
            print('DEBUG: error dumping animals', _e)
            
        # Определяем, нужно ли отправлять на почту и куда (используем поле из формы, если оно указано)
        send_email_flag = form.get('send_email') is not None
        form_mail_to_raw = (form.get('mail_to') or '').strip()
        form_mail_to = form_mail_to_raw or None
            
        # Если пользователь хочет отправить письмо и указал e-mail — валидируем адрес
        if send_email_flag and form_mail_to:
            import re
            # простая валидация email (подойдёт для большинства случаев)
            if not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', form_mail_to):
                flash('Неверный формат e-mail адреса для отправки.', 'danger')
                return render_template('index.html', old=form)
            
        # сгенерировать docx после валидации (чтобы не генерировать напрасно)
        docx_io = generate_docx(data)  # сгенерировать docx в памяти
        surname = data.get('secondn') or 'no_surname'
        filename = f"{surname}-заявление.docx"  # имя файла для скачивания
            
        if send_email_flag:
            try:
                # Убедиться, что курсор attachment в начале
                docx_io.seek(0)
                sent, outpath = send_email_with_attachment('Заявление на охоту', 'Сформированное заявление во вложении.', docx_io, filename, mail_to=form_mail_to)
                if sent:
                    flash('Документ отправлен на почту для печати.', 'success')
                else:
                    flash(f'SMTP не настроен — файл сохранён локально: {outpath}', 'warning')
            except Exception as e:
                flash(f'Ошибка при отправке почты: {e}', 'warning')
            
        # В любом случае предлагаем скачивание сформированного файла
        docx_io.seek(0)
        return send_file(docx_io, as_attachment=True, download_name=filename)
            
    # Получаем контент для отображения на главной странице
    content = get_current_content()
    return render_template('index.html', content=content)  # GET — показать форму
            
            
#if __name__ == '__main__':
 #   # Запуск в отладочном режиме при запуске скрипта напрямую
  #  app.run(debug=True)
