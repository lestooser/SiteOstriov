# Архитектура системы аутентификации администратора

## Обзор

В этом документе описывается архитектура системы аутентификации администратора для приложения охотничьего хозяйства. Система позволит авторизованным администраторам редактировать контент сайта и обеспечивать автоматическое сохранение изменений.

## Текущая архитектура

### Структура приложения
- Основное Flask-приложение в `hunt_app/app.py`
- Сайт-лендинг использует `content.json` для хранения контента
- `wsgi.py` объединяет лендинг и форму в одно приложение
- Шаблоны в `hunt_app/templates/`
- Статические файлы в `hunt_app/static/`

### Требования к системе авторизации

1. Добавить возможность авторизации как "админ" для редактирования блоков на сайте
2. Обеспечить автоматическое сохранение изменений
3. Предоставить заказчику возможность авторизоваться и вносить изменения в:
   - Новости (season_announces)
   - Цены на услуги (hunt_types.price)
   - Добавление/изменение животных (hunt_types)
   - Расписание охоты (season_announces)
   - Фотографии (все изображения в системе)

## Структура базы данных

Для реализации системы аутентификации и управления контентом я предлагаю следующую структуру базы данных:

### 1. Таблица пользователей (AdminUser)

```python
class AdminUser(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    role = db.Column(db.String(50), default='admin')  # Для возможного расширения с ролями
    
    # Методы для проверки пароля
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
```

### 2. Таблица версий контента (ContentVersion)

```python
class ContentVersion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content_type = db.Column(db.String(50), nullable=False)  # 'hunt_types', 'season_announces', 'gallery', etc.
    content_key = db.Column(db.String(100))  # Ключ конкретного элемента (slug для hunt_types)
    version_number = db.Column(db.Integer, nullable=False)
    content_data = db.Column(db.JSON, nullable=False)  # JSON-представление измененного контента
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('admin_user.id'), nullable=False)
    is_current = db.Column(db.Boolean, default=True)  # Является ли текущей версией
    
    # Связь с пользователем
    admin = db.relationship('AdminUser', backref=db.backref('content_versions', lazy=True))
```

### 3. Таблица изменений (ContentChange)

```python
class ContentChange(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content_type = db.Column(db.String(50), nullable=False)
    content_key = db.Column(db.String(100))
    action = db.Column(db.String(20), nullable=False)  # 'create', 'update', 'delete'
    old_value = db.Column(db.JSON)  # Значение до изменения
    new_value = db.Column(db.JSON)  # Значение после изменения
    changed_at = db.Column(db.DateTime, default=datetime.utcnow)
    changed_by = db.Column(db.Integer, db.ForeignKey('admin_user.id'), nullable=False)
    
    # Связь с пользователем
    admin = db.relationship('AdminUser', backref=db.backref('content_changes', lazy=True))
```

### 4. Таблица файлов (File)

```python
class File(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)  # Оригинальное имя файла
    filepath = db.Column(db.String(500), nullable=False)  # Путь к файлу в системе
    file_type = db.Column(db.String(50), nullable=False)  # 'image', 'document', etc.
    size = db.Column(db.Integer)  # Размер файла в байтах
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('admin_user.id'), nullable=False)
    is_active = db.Column(db.Boolean, default=True)  # Для soft delete
    
    # Связь с пользователем
    admin = db.relationship('AdminUser', backref=db.backref('files', lazy=True))
```

## Механизм аутентификации

Для аутентификации буду использовать Flask-Login, который предоставляет удобные инструменты для управления сессиями пользователей.

### Основные компоненты:

1. **User Loader** - для загрузки пользователя из сессии
2. **Login Manager** - для управления процессом аутентификации
3. **Декораторы** - для защиты маршрутов, требующих аутентификации

### Поток аутентификации:
1. Пользователь вводит логин и пароль на странице входа
2. Система проверяет учетные данные в базе данных
3. При успешной аутентификации создается сессия
4. Пользователь получает доступ к административной панели

## Система хранения и версионирования контента

### Подход к версионированию:

1. **Автоматическое сохранение** - при каждом изменении создается новая версия
2. **Отслеживание изменений** - сохраняется история всех изменений
3. **Возможность отката** - можно вернуться к предыдущей версии

### Механизм сохранения:

1. При изменении контента в админке:
   - Система создает запись в ContentChange с информацией о старом и новом значении
   - Создается новая версия в ContentVersion
   - Обновляется файл content.json
   - Устанавливается флаг is_current=False для предыдущей версии

2. При откате к предыдущей версии:
   - Создается новая запись в ContentChange
   - Создается новая версия на основе старой
   - Обновляется файл content.json

## Интеграция с существующим приложением

### Маршруты:

1. `/admin/login` - страница входа для администраторов
2. `/admin/dashboard` - главная страница админ-панели
3. `/admin/content/edit` - редактирование контента
4. `/admin/history` - история изменений
5. `/admin/files/upload` - загрузка файлов

### Модификации существующего кода:

1. В `wsgi.py` добавлю проверку аутентификации для админ-маршрутов
2. В `content.json` буду использовать версионированный контент из базы данных
3. В шаблонах добавлю элементы управления для администраторов (если они авторизованы)

### Middleware:

Создам промежуточное ПО для:
- Проверки аутентификации для защищенных маршрутов
- Обновления информации о последнем входе пользователя
- Логирования действий администратора

## Безопасность и разграничение доступа

### Меры безопасности:

1. **Хеширование паролей** - использование bcrypt или аналогичного алгоритма
2. **CSRF-защита** - защита от подделки межсайтовых запросов
3. **Валидация ввода** - проверка всех данных, вводимых администратором
4. **Ограничение доступа** - только авторизованные пользователи могут изменять контент
5. **Логирование** - все действия администратора записываются в журнал

### Разграничение доступа:

1. **Единая роль администратора** - в текущей реализации все администраторы имеют равные права
2. **Возможность расширения** - в будущем можно добавить разные уровни доступа
3. **Сессионное управление** - автоматический выход при неактивности

## Технические требования

### Зависимости:
- Flask-Login для аутентификации
- Flask-SQLAlchemy для работы с базой данных
- Flask-WTF для CSRF-защиты и форм
- Werkzeug для хеширования паролей

### Настройка базы данных:
- Поддержка SQLite для простоты развертывания
- Возможность переключения на PostgreSQL или MySQL в продакшене

## Резервное копирование и восстановление

### Автоматическое резервное копирование:
- Регулярное создание резервных копий content.json
- Хранение предыдущих версий в базе данных
- Возможность восстановления до любой точки

## Рекомендации по развертыванию

1. Использовать HTTPS для защиты передаваемых данных
2. Настроить надежные пароли для администраторов
3. Регулярно обновлять зависимости для устранения уязвимостей
4. Настроить мониторинг аутентификации и попыток несанкционированного доступа
## Механизм аутентификации

Для реализации системы аутентификации администратора буду использовать Flask-Login, который предоставляет удобные инструменты для управления сессиями пользователей. Ниже приведена архитектура аутентификационного компонента:

### 1. Настройка Flask-Login

```python
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user

# Инициализация LoginManager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'admin.login'  # Маршрут для входа
login_manager.login_message = 'Пожалуйста, войдите для доступа к этой странице.'
```

### 2. Реализация UserMixin

Класс AdminUser будет наследоваться от UserMixin, чтобы обеспечить необходимые методы для Flask-Login:

```python
from flask_login import UserMixin

class AdminUser(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    role = db.Column(db.String(50), default='admin')
    
    def is_active(self):
        # Проверка активности пользователя
        return self.is_active
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
```

### 3. User Loader

```python
@login_manager.user_loader
def load_user(user_id):
    try:
        return AdminUser.query.get(int(user_id))
    except (TypeError, ValueError):
        return None
```

### 4. Маршруты аутентификации

#### Страница входа
```python
@app.route('/admin/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        remember_me = bool(request.form.get('remember_me'))
        
        user = AdminUser.query.filter_by(username=username).first()
        
        if user and user.check_password(password) and user.is_active:
            login_user(user, remember=remember_me)
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('admin.dashboard'))
        else:
            flash('Неверное имя пользователя или пароль', 'error')
    
    return render_template('admin/login.html')
```

#### Выход из системы
```python
@app.route('/admin/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('home.index'))
```

### 5. Защита маршрутов

Для защиты администраторских маршрутов буду использовать декоратор `@login_required`:

```python
@app.route('/admin/dashboard')
@login_required
def dashboard():
    return render_template('admin/dashboard.html')

@app.route('/admin/content/edit', methods=['GET', 'POST'])
@login_required
def edit_content():
    # Логика редактирования контента
    pass
```

### 6. Дополнительные возможности безопасности

#### Проверка сессии
```python
# Middleware для проверки срока действия сессии
@app.before_request
def check_session():
    if current_user.is_authenticated:
        # Проверка, не истекла ли сессия (например, через 8 часов)
        session_start = session.get('login_time')
        if session_start:
            elapsed = datetime.utcnow() - datetime.fromisoformat(session_start)
            if elapsed.total_seconds() > 8 * 3600: # 8 часов
                logout_user()
                flash('Время сессии истекло. Пожалуйста, войдите снова.', 'info')
```

#### CSRF-защита
```python
from flask_wtf.csrf import CSRFProtect

csrf = CSRFProtect(app)

# Использование в формах
from flask_wtf import FlaskForm

class AdminLoginForm(FlaskForm):
    username = StringField('Имя пользователя', validators=[DataRequired()])
    password = PasswordField('Пароль', validators=[DataRequired()])
    remember_me = BooleanField('Запомнить меня')
    submit = SubmitField('Войти')
```

### 7. Обработка ошибок аутентификации

```python
@app.errorhandler(401)
def unauthorized(error):
    return redirect(url_for('admin.login'))

# Или возврат JSON для API
@app.errorhandler(401)
def unauthorized(error):
    if request.is_json:
        return jsonify({'error': 'Authentication required'}), 401
    return redirect(url_for('admin.login'))
```

### 8. Дополнительные функции

#### Восстановление пароля
```python
@app.route('/admin/reset_password_request', methods=['GET', 'POST'])
def reset_password_request():
    # Логика запроса сброса пароля
    pass

@app.route('/admin/reset_password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    # Логика сброса пароля
    pass
```

#### Регистрация администратора (если требуется)
```python
@app.route('/admin/register', methods=['GET', 'POST'])
def register():
    # Только если есть администратор с правами приглашать других
    pass
```

### 9. Сессионные настройки

В файле конфигурации:
```python
# Конфигурация сессий
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=8)
app.config['SESSION_COOKIE_SECURE'] = True  # Только через HTTPS
app.config['SESSION_COOKIE_HTTPONLY'] = True  # Недоступна через JavaScript
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'  # Защита от CSRF
```

Этот механизм аутентификации обеспечит безопасный и надежный способ управления доступом администраторов к функциям редактирования контента.
## Система хранения и версионирования контента

Для обеспечения надежного управления контентом и возможности отката изменений я разработаю систему хранения и версионирования контента. Система будет включать в себя:

### 1. Архитектура хранения

#### Центральный файл контента
- Основной файл `content.json` остается для совместимости с текущей системой
- Все изменения будут происходить через базу данных, а `content.json` будет обновляться автоматически
- При запуске приложения, если `content.json` существует, его содержимое может быть импортировано как первоначальная версия

#### Структура версионирования
- Каждое изменение сохраняется как новая версия в базе данных
- Поддерживается полная история изменений для каждого типа контента
- Возможность отката к любой предыдущей версии

### 2. Модель данных для версионирования

#### ContentVersion
```python
class ContentVersion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content_type = db.Column(db.String(50), nullable=False)  # 'hunt_types', 'season_announces', 'gallery', etc.
    content_key = db.Column(db.String(100))  # Ключ конкретного элемента (slug для hunt_types)
    version_number = db.Column(db.Integer, nullable=False)
    content_data = db.Column(db.JSON, nullable=False)  # JSON-представление измененного контента
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('admin_user.id'), nullable=False)
    is_current = db.Column(db.Boolean, default=True)  # Является ли текущей версией
    change_description = db.Column(db.Text)  # Описание изменений (опционально)
    
    # Связь с пользователем
    admin = db.relationship('AdminUser', backref=db.backref('content_versions', lazy=True))
    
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
```

#### ContentChange (для отслеживания изменений)
```python
class ContentChange(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content_type = db.Column(db.String(50), nullable=False)
    content_key = db.Column(db.String(100))
    action = db.Column(db.String(20), nullable=False)  # 'create', 'update', 'delete'
    old_value = db.Column(db.JSON)  # Значение до изменения
    new_value = db.Column(db.JSON)  # Значение после изменения
    changed_at = db.Column(db.DateTime, default=datetime.utcnow)
    changed_by = db.Column(db.Integer, db.ForeignKey('admin_user.id'), nullable=False)
    version_id = db.Column(db.Integer, db.ForeignKey('content_version.id'))  # Связь с версией
    
    # Связь с пользователем
    admin = db.relationship('AdminUser', backref=db.backref('content_changes', lazy=True))
    version = db.relationship('ContentVersion', backref=db.backref('changes', lazy=True))
    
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
```

### 3. Механизмы автоматического сохранения

#### Middleware для отслеживания изменений
```python
from functools import wraps

def track_content_changes(content_type, content_key_field='id'):
    """Декоратор для отслеживания изменений контента"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Получаем старое значение перед изменением
            old_value = None
            if request.method in ['POST', 'PUT', 'PATCH', 'DELETE']:
                content_key = request.form.get(content_key_field) or kwargs.get(content_key_field)
                if content_key:
                    old_value = get_content_item(content_type, content_key)
            
            # Выполняем основную функцию
            result = f(*args, **kwargs)
            
            # Если это изменение, логируем
            if request.method in ['POST', 'PUT', 'PATCH', 'DELETE'] and current_user.is_authenticated:
                new_value = get_content_item(content_type, content_key)
                action = get_action_from_method(request.method)
                
                ContentChange.log_change(
                    content_type=content_type,
                    content_key=content_key,
                    action=action,
                    old_value=old_value,
                    new_value=new_value,
                    admin_id=current_user.id
                )
                
                # Создаем новую версию
                ContentVersion.create_version(
                    content_type=content_type,
                    content_key=content_key,
                    content_data=new_value,
                    admin_id=current_user.id,
                    description=f"{action} operation by {current_user.username}"
                )
                
                # Обновляем content.json
                update_content_json()
            
            return result
        return decorated_function
    return decorator
```

#### Обновление content.json
```python
def update_content_json():
    """Обновление файла content.json на основе текущих версий в базе данных"""
    import json
    import os
    from datetime import datetime
    
    # Собираем текущий контент из базы данных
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
        if content_type == 'hunt_types':
            current_content[content_type] = [v.content_data for v in versions]
        elif content_type == 'season_announces':
            current_content[content_type] = [v.content_data for v in versions]
        elif content_type in ['site', 'cta', 'video', 'map', 'partner', 'contacts']:
            # Для одиночных элементов берем последнюю версию
            latest = max(versions, key=lambda x: x.created_at)
            current_content[content_type] = latest.content_data
        elif content_type == 'gallery':
            current_content[content_type] = latest.content_data if versions else {"enabled": True, "images": []}
        elif content_type == 'services':
            current_content[content_type] = [v.content_data for v in versions]
        elif content_type == 'sights':
            current_content[content_type] = [v.content_data for v in versions]
    
    # Записываем в файл
    content_file_path = os.path.join(app.root_path, 'content.json')
    with open(content_file_path, 'w', encoding='utf-8') as f:
        json.dump(current_content, f, ensure_ascii=False, indent=2)
    
    # Создаем резервную копию
    backup_path = os.path.join(app.root_path, f'content_backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json')
    with open(backup_path, 'w', encoding='utf-8') as f:
        json.dump(current_content, f, ensure_ascii=False, indent=2)
```

### 4. Механизмы восстановления

#### Откат к предыдущей версии
```python
def rollback_to_version(version_id):
    """Откат к определенной версии"""
    target_version = ContentVersion.query.get(version_id)
    if not target_version:
        raise ValueError("Version not found")
    
    # Проверяем, что это не текущая версия
    if target_version.is_current:
        return target_version
    
    # Снимаем флаг is_current с текущей версии
    current_version = ContentVersion.query.filter_by(
        content_type=target_version.content_type,
        content_key=target_version.content_key,
        is_current=True
    ).first()
    
    if current_version:
        current_version.is_current = False
        db.session.add(current_version)
    
    # Создаем новую версию на основе целевой
    rollback_version = ContentVersion(
        content_type=target_version.content_type,
        content_key=target_version.content_key,
        version_number=target_version.version_number + 1,
        content_data=target_version.content_data,
        created_by=current_user.id,
        is_current=True,
        change_description=f"Rollback to version {target_version.version_number} by {current_user.username}"
    )
    
    db.session.add(rollback_version)
    
    # Логируем изменение
    ContentChange.log_change(
        content_type=target_version.content_type,
        content_key=target_version.content_key,
        action='rollback',
        old_value=current_version.content_data if current_version else None,
        new_value=target_version.content_data,
        admin_id=current_user.id,
        version_id=rollback_version.id
    )
    
    db.session.commit()
    
    # Обновляем content.json
    update_content_json()
    
    return rollback_version
```

#### Восстановление из резервной копии
```python
def restore_from_backup(backup_file_path):
    """Восстановление из резервной копии"""
    import json
    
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
                        admin_id=current_user.id,
                        description=f"Restored from backup by {current_user.username}"
                    )
        else:
            # Для одиночных элементов (site, cta, video, map, partner, contacts)
            content_key = content_type
            ContentVersion.create_version(
                content_type=content_type,
                content_key=content_key,
                content_data=content_data,
                admin_id=current_user.id,
                description=f"Restored from backup by {current_user.username}"
            )
    
    # Обновляем content.json
    update_content_json()
```

### 5. Оптимизация производительности

#### Кеширование текущего контента
```python
from flask_caching import Cache

cache = Cache(app, config={'CACHE_TYPE': 'simple'})

def get_current_content():
    """Получение текущего контента с кешированием"""
    cached_content = cache.get('current_content')
    if cached_content is None:
        # Собираем текущий контент из базы данных
        current_versions = ContentVersion.query.filter_by(is_current=True).all()
        
        # Группируем по типам контента
        content_by_type = {}
        for version in current_versions:
            if version.content_type not in content_by_type:
                content_by_type[version.content_type] = []
            content_by_type[version.content_type].append(version)
        
        # Формируем структуру
        current_content = {}
        for content_type, versions in content_by_type.items():
            if content_type in ['hunt_types', 'season_announces', 'services', 'sights']:
                current_content[content_type] = [v.content_data for v in versions]
            else:
                # Для одиночных элементов берем последнюю версию
                latest = max(versions, key=lambda x: x.created_at)
                current_content[content_type] = latest.content_data
        
        # Кешируем на 5 минут
        cache.set('current_content', current_content, timeout=300)
        return current_content
    
    return cached_content

@app.after_request
def clear_content_cache(response):
    """Очистка кеша контента после изменений"""
    if request.endpoint and 'admin' in request.endpoint and request.method in ['POST', 'PUT', 'PATCH', 'DELETE']:
        cache.delete('current_content')
    return response
```

### 6. API для работы с версиями

#### Получение истории изменений
```python
@app.route('/admin/content/history/<content_type>')
@login_required
def content_history(content_type):
    """Получение истории изменений для типа контента"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    # Получаем изменения с пагинацией
    changes = ContentChange.query.filter_by(content_type=content_type)\
        .order_by(ContentChange.changed_at.desc())\
        .paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('admin/content_history.html', 
                         changes=changes, 
                         content_type=content_type)

@app.route('/admin/content/versions/<content_type>/<content_key>')
@login_required
def content_versions(content_type, content_key):
    """Получение всех версий для конкретного элемента"""
    versions = ContentVersion.query.filter_by(
        content_type=content_type,
        content_key=content_key
    ).order_by(ContentVersion.version_number.desc()).all()
    
    return render_template('admin/content_versions.html', 
                         versions=versions, 
                         content_type=content_type, 
                         content_key=content_key)
```

#### Сравнение версий
```python
@app.route('/admin/content/compare/<int:version1_id>/<int:version2_id>')
@login_required
def compare_versions(version1_id, version2_id):
    """Сравнение двух версий контента"""
    version1 = ContentVersion.query.get_or_404(version1_id)
    version2 = ContentVersion.query.get_or_404(version2_id)
    
    # Используем библиотеку для сравнения JSON
    import jsondiff
    
    diff = jsondiff.diff(version1.content_data, version2.content_data)
    
    return render_template('admin/compare_versions.html', 
                         version1=version1, 
                         version2=version2, 
                         diff=diff)
```

Эта система версионирования обеспечит полный контроль над изменениями контента, возможность отката к предыдущим версиям и надежное хранение всех изменений.
## Интеграция с существующим приложением

Для успешной интеграции системы аутентификации администратора с существующим приложением необходимо учитывать текущую архитектуру и внести минимально необходимые изменения. Ниже описан план интеграции:

### 1. Модификация основного приложения (hunt_app/app.py)

#### Добавление маршрутов для администратора
```python
# В файле hunt_app/app.py
from flask import Flask, render_template, request, send_file, flash, redirect, url_for
from flask_login import login_required

# Существующие импорты и настройки...

# Админ-панель (доступна только авторизованным администраторам)
@app.route('/admin/')
@login_required
def admin_dashboard():
    """Главная страница админ-панели"""
    return render_template('admin/dashboard.html')

@app.route('/admin/content/')
@login_required
def admin_content():
    """Страница редактирования контента"""
    # Загружаем текущий контент из базы данных
    content = get_current_content()
    return render_template('admin/content.html', content=content)

@app.route('/admin/content/edit', methods=['POST'])
@login_required
def admin_content_edit():
    """Обновление контента"""
    import json
    
    # Получаем данные из формы
    content_type = request.form.get('content_type')
    content_key = request.form.get('content_key')
    content_data = json.loads(request.form.get('content_data', '{}'))
    
    # Сохраняем новую версию
    ContentVersion.create_version(
        content_type=content_type,
        content_key=content_key,
        content_data=content_data,
        admin_id=current_user.id,
        description=f"Updated via admin panel by {current_user.username}"
    )
    
    # Логируем изменение
    ContentChange.log_change(
        content_type=content_type,
        content_key=content_key,
        action='update',
        old_value=None,  # Можно получить старое значение перед обновлением
        new_value=content_data,
        admin_id=current_user.id
    )
    
    # Обновляем content.json
    update_content_json()
    
    flash('Контент успешно обновлен', 'success')
    return redirect(url_for('admin_content'))

# Добавляем маршруты аутентификации
from .auth import bp as auth_bp
app.register_blueprint(auth_bp, url_prefix='/admin')
```

### 2. Создание модуля аутентификации (hunt_app/auth.py)

```python
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import check_password_hash
from .models import db, AdminUser
import os

bp = Blueprint('auth', __name__)

@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        remember_me = bool(request.form.get('remember_me'))
        
        user = AdminUser.query.filter_by(username=username).first()
        
        if user and user.check_password(password) and user.is_active:
            login_user(user, remember=remember_me)
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('admin_dashboard'))
        else:
            flash('Неверное имя пользователя или пароль', 'error')
    
    return render_template('admin/login.html')

@bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('home.index'))
```

### 3. Модификация файла wsgi.py для интеграции

```python
# wsgi.py — главный вход: "/" = Home, "/form" = приложение из app.py (форма), "/admin" = админ-панель
import os, json
from flask import Flask, render_template
from werkzeug.middleware.dispatcher import DispatcherMiddleware
from werkzeug.serving import run_simple

BASE = os.path.dirname(__file__)

# 1) Маленькое приложение для Home
home = Flask(
    __name__,
    static_folder=os.path.join("hunt_app", "static"),
    template_folder=os.path.join("hunt_app", "templates"),
)

# Настройка секретного ключа и базы данных
home.secret_key = os.getenv('FLASK_SECRET', 'dev-secret')
from flask_sqlalchemy import SQLAlchemy
home.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///hunt_app.db')
home.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(home)

# Импорты моделей и инициализация Flask-Login
from flask_login import LoginManager
login_manager = LoginManager()
login_manager.init_app(home)
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Пожалуйста, войдите для доступа к админ-панели.'

@login_manager.user_loader
def load_user(user_id):
    from hunt_app.models import AdminUser
    return AdminUser.query.get(int(user_id))

@home.route("/")
def index():
    # подмешиваем контент
    c = {}
    path = os.path.join(BASE, "hunt_app", "content.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            c = json.load(f)
    # ВАЖНО: form_url указывает на префикс /form
    return render_template("home/main.html", content=c, form_url="/form/")

# 2) Импорт твоего готового приложения с формой (НЕ меняем app.py)
from hunt_app.app import app as form_app # поправь путь, если отличается

# 3) Импорт админ-приложения
from hunt_app.admin_app import admin_app as admin_app_instance

# 4) Склеиваем: /form/* отдаёт form_app, /admin/* отдаёт admin_app, всё остальное — home
application = DispatcherMiddleware(
    home, 
    {
        "/form": form_app,
        "/admin": admin_app_instance
    }
)

if __name__ == "__main__":
    run_simple("127.0.0.1", 5050, application, use_debugger=True, use_reloader=True)
```

### 4. Создание админ-приложения (hunt_app/admin_app.py)

```python
from flask import Flask
from flask_login import LoginManager
import os

# Создание Flask-приложения для админ-панели
admin_app = Flask(
    __name__,
    static_folder=os.path.join(os.path.dirname(__file__), "static"),
    template_folder=os.path.join(os.path.dirname(__file__), "templates"),
)

# Настройка приложения
admin_app.secret_key = os.getenv('FLASK_SECRET', 'dev-secret')
admin_app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///hunt_app.db')
admin_app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Инициализация расширений
from flask_sqlalchemy import SQLAlchemy
db = SQLAlchemy(admin_app)

from flask_login import LoginManager
login_manager = LoginManager()
login_manager.init_app(admin_app)
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Пожалуйста, войдите для доступа к админ-панели.'

@login_manager.user_loader
def load_user(user_id):
    from .models import AdminUser
    return AdminUser.query.get(int(user_id))

# Регистрация блюпринтов
from .auth import bp as auth_bp
admin_app.register_blueprint(auth_bp, url_prefix='')

from .admin_routes import bp as admin_bp
admin_app.register_blueprint(admin_bp, url_prefix='')

# Обработчики ошибок
@admin_app.errorhandler(401)
def unauthorized(error):
    return redirect(url_for('auth.login'))
```

### 5. Создание маршрутов админ-панели (hunt_app/admin_routes.py)

```python
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, jsonify
from flask_login import login_required, current_user
from .models import db, ContentVersion, ContentChange, AdminUser
import json

bp = Blueprint('admin_routes', __name__)

@bp.route("/")
@login_required
def dashboard():
    """Главная страница админ-панели"""
    # Получаем статистику
    total_changes = ContentChange.query.count()
    total_admins = AdminUser.query.count()
    recent_changes = ContentChange.query.order_by(ContentChange.changed_at.desc()).limit(10).all()
    
    return render_template('admin/dashboard.html', 
                          total_changes=total_changes, 
                          total_admins=total_admins, 
                          recent_changes=recent_changes)

@bp.route("/content")
@login_required
def content():
    """Страница редактирования контента"""
    from .utils import get_current_content
    content = get_current_content()
    return render_template('admin/content.html', content=content)

@bp.route("/content/edit", methods=['POST'])
@login_required
def edit_content():
    """Обновление контента"""
    try:
        content_type = request.form.get('content_type')
        content_key = request.form.get('content_key')
        content_data = json.loads(request.form.get('content_data', '{}'))
        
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
        from .utils import update_content_json
        new_version = ContentVersion.create_version(
            content_type=content_type,
            content_key=content_key,
            content_data=content_data,
            admin_id=current_user.id,
            description=f"Updated via admin panel by {current_user.username}"
        )
        
        # Логируем изменение
        ContentChange.log_change(
            content_type=content_type,
            content_key=content_key,
            action='update',
            old_value=old_content,
            new_value=content_data,
            admin_id=current_user.id,
            version_id=new_version.id
        )
        
        # Обновляем content.json
        update_content_json()
        
        flash('Контент успешно обновлен', 'success')
        return redirect(url_for('admin_routes.content'))
    
    except Exception as e:
        flash(f'Ошибка при обновлении контента: {str(e)}', 'error')
        return redirect(url_for('admin_routes.content'))

@bp.route("/content/history")
@login_required
def content_history():
    """История изменений контента"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    changes = ContentChange.query.join(AdminUser)\
        .order_by(ContentChange.changed_at.desc())\
        .paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('admin/history.html', changes=changes)

@bp.route("/files")
@login_required
def files():
    """Управление файлами"""
    from .models import File
    files = File.query.filter_by(is_active=True).all()
    return render_template('admin/files.html', files=files)

@bp.route("/users")
@login_required
def users():
    """Управление пользователями (только для суперадминистраторов)"""
    if current_user.role != 'super_admin':
        flash('Недостаточно прав для просмотра пользователей', 'error')
        return redirect(url_for('admin_routes.dashboard'))
    
    users = AdminUser.query.all()
    return render_template('admin/users.html', users=users)
```

### 6. Модификация шаблонов для поддержки администратора

#### Добавление элементов управления в основной шаблон
```html
<!-- В файле hunt_app/templates/home/main.html (в шапке документа) -->
{% if current_user and current_user.is_authenticated %}
<div class="admin-panel">
  <a href="/admin/" class="admin-link">Админ-панель</a>
  <a href="/admin/logout" class="admin-link">Выйти</a>
</div>
{% endif %}
```

#### Создание админ-шаблонов
```html
<!-- hunt_app/templates/admin/base.html -->
<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <title>Админ-панель - Охотничье хозяйство</title>
  <link href="{{ url_for('static', filename='css/admin.css') }}" rel="stylesheet">
</head>
<body>
  <nav class="admin-nav">
    <div class="nav-brand">Админ-панель</div>
    <ul class="nav-menu">
      <li><a href="{{ url_for('admin_routes.dashboard') }}">Дашборд</a></li>
      <li><a href="{{ url_for('admin_routes.content') }}">Контент</a></li>
      <li><a href="{{ url_for('admin_routes.content_history') }}">История</a></li>
      <li><a href="{{ url_for('auth.logout') }}">Выйти</a></li>
    </ul>
  </nav>
  
  <main class="admin-main">
    {% with messages = get_flashed_messages(with_categories=true) %}
      {% if messages %}
        <div class="flash-messages">
          {% for category, message in messages %}
            <div class="flash-message {{ category }}">{{ message }}</div>
          {% endfor %}
        </div>
      {% endif %}
    {% endwith %}
    
    {% block content %}{% endblock %}
  </main>
</body>
</html>
```

### 7. Обновление файла конфигурации

#### Создание конфигурационного файла (hunt_app/config.py)
```python
import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.getenv('FLASK_SECRET', 'dev-secret-key-change-in-production')
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'sqlite:///hunt_app.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    SESSION_COOKIE_SECURE = os.getenv('FLASK_ENV') == 'production'
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # Настройки для загрузки файлов
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png', 'gif', 'pdf', 'doc', 'docx'}
    
    # Настройки кеширования
    CACHE_TYPE = 'simple'
    CACHE_DEFAULT_TIMEOUT = 300
```

### 8. Обновление зависимостей

#### Добавление новых зависимостей в requirements.txt
```
Flask==2.3.4
python-docx==0.8.11
python-dotenv==1.0.0
email-validator==1.3.1
Flask-Login==0.6.3
Flask-SQLAlchemy==3.0.5
Flask-WTF==1.1.1
Flask-Migrate==4.0.5
Werkzeug==2.3.7
WTForms==3.0.1
jsondiff==2.0.0
Flask-Caching==2.1.0
```

### 9. Миграции базы данных

#### Создание скрипта инициализации базы данных (hunt_app/init_db.py)
```python
import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app
from models import db, AdminUser

def init_db():
    with app.app_context():
        # Создаем все таблицы
        db.create_all()
        
        # Создаем первого администратора, если он не существует
        admin = AdminUser.query.filter_by(username='admin').first()
        if not admin:
            admin = AdminUser(
                username='admin',
                email='admin@hunt-app.local',
                is_active=True,
                role='admin'
            )
            admin.set_password('admin123')  # В продакшене использовать более надежный пароль
            db.session.add(admin)
            db.session.commit()
            print("Создан пользователь admin с паролем admin123")
        else:
            print("Пользователь admin уже существует")

if __name__ == '__main__':
    init_db()
```

### 10. Обновление запуска приложения

#### Модификация run_home.py для поддержки новой архитектуры
```python
# run_home.py
import os
from site import application

if __name__ == "__main__":
    # Инициализация базы данных при запуске
    from hunt_app.init_db import init_db
    init_db()
    
    # Запуск приложения
    application.run(host='127.0.0.1', port=5050, debug=True)
```

Такая интеграция обеспечит плавный переход к новой системе аутентификации и управления контентом с минимальными изменениями в существующую архитектуру.
## Обеспечение безопасности и разграничения доступа

Для защиты системы администрирования и обеспечения безопасности данных необходимо реализовать комплекс мер по обеспечению безопасности и разграничению доступа. Ниже описаны ключевые аспекты безопасности:

### 1. Аутентификация и авторизация

#### Защита паролей
```python
from werkzeug.security import generate_password_hash, check_password_hash

class AdminUser(db.Model, UserMixin):
    # ... другие поля ...
    
    def set_password(self, password):
        """Установка хеша пароля с использованием PBKDF2"""
        self.password_hash = generate_password_hash(password, method='pbkdf2:sha256', salt_length=12)
    
    def check_password(self, password):
        """Проверка пароля"""
        return check_password_hash(self.password_hash, password)
```

#### Сложность паролей
```python
import re

def validate_password_strength(password):
    """Проверка сложности пароля"""
    if len(password) < 8:
        return False, "Пароль должен содержать не менее 8 символов"
    
    if not re.search(r"[A-Z]", password):
        return False, "Пароль должен содержать хотя бы одну заглавную букву"
    
    if not re.search(r"[a-z]", password):
        return False, "Пароль должен содержать хотя бы одну строчную букву"
    
    if not re.search(r"\d", password):
        return False, "Пароль должен содержать хотя бы одну цифру"
    
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
        return False, "Пароль должен содержать хотя бы один специальный символ"
    
    return True, "Пароль соответствует требованиям безопасности"
```

### 2. Сессионная безопасность

#### Настройки сессии
```python
# В конфигурации приложения
app.config.update(
    SECRET_KEY=os.getenv('FLASK_SECRET', 'dev-secret-change-in-production'),
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=480),  # 8 часов
    SESSION_COOKIE_SECURE=True,  # Только через HTTPS в продакшене
    SESSION_COOKIE_HTTPONLY=True,  # Недоступна через JavaScript
    SESSION_COOKIE_SAMESITE='Lax',  # Защита от CSRF
    REMEMBER_COOKIE_SECURE=True,  # Только через HTTPS
    REMEMBER_COOKIE_HTTPONLY=True
)
```

#### Проверка сессии
```python
from flask import session
from datetime import datetime, timedelta

@app.before_request
def check_session_validity():
    """Проверка валидности сессии"""
    if current_user.is_authenticated:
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
```

### 3. Защита от атак

#### CSRF-защита
```python
from flask_wtf.csrf import CSRFProtect, generate_csrf

csrf = CSRFProtect(app)

# В шаблонах нужно добавить токен CSRF
# {{ form.hidden_tag() }} или <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
```

#### Защита от брутфорса
```python
from flask import request
from datetime import datetime, timedelta
import time

# Хранилище попыток входа (в реальном приложении использовать Redis или базу данных)
login_attempts = {}

def check_login_attempts(ip_address):
    """Проверка числа попыток входа с IP-адреса"""
    now = datetime.utcnow()
    if ip_address in login_attempts:
        attempts, last_attempt = login_attempts[ip_address]
        
        # Сброс попыток каждые 15 минут
        if now - last_attempt > timedelta(minutes=15):
            del login_attempts[ip_address]
            return True
        
        # Блокировка после 5 неудачных попыток
        if attempts >= 5:
            if now - last_attempt < timedelta(minutes=15):
                return False # Заблокирован
            else:
                del login_attempts[ip_address]  # Сброс после 15 минут
                return True
    
    return True

def record_failed_login_attempt(ip_address):
    """Запись неудачной попытки входа"""
    now = datetime.utcnow()
    if ip_address in login_attempts:
        attempts, _ = login_attempts[ip_address]
        login_attempts[ip_address] = (attempts + 1, now)
    else:
        login_attempts[ip_address] = (1, now)

# В маршрут входа
@app.route('/admin/login', methods=['GET', 'POST'])
def login():
    ip_address = request.remote_addr
    
    # Проверка числа попыток
    if not check_login_attempts(ip_address):
        flash('Слишком много неудачных попыток входа. Попробуйте позже.', 'error')
        return render_template('admin/login.html')
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = AdminUser.query.filter_by(username=username).first()
        
        if user and user.check_password(password) and user.is_active:
            login_user(user)
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            # Очистка попыток после успешного входа
            if ip_address in login_attempts:
                del login_attempts[ip_address]
            
            return redirect(url_for('admin.dashboard'))
        else:
            record_failed_login_attempt(ip_address)
            flash('Неверное имя пользователя или пароль', 'error')
    
    return render_template('admin/login.html')
```

### 4. Разграничение доступа

#### Ролевая система
```python
from functools import wraps
from flask import abort

def admin_required(f):
    """Декоратор для требований администраторских прав"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

def super_admin_required(f):
    """Декоратор для требований прав супер-администратора"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'super_admin':
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

# Использование
@app.route('/admin/users')
@login_required
@super_admin_required
def manage_users():
    """Только супер-администратор может управлять пользователями"""
    users = AdminUser.query.all()
    return render_template('admin/users.html', users=users)
```

#### Ограничение доступа к контенту
```python
def check_content_access(content_type, user):
    """Проверка прав доступа к типу контента"""
    # В простом случае все администраторы имеют доступ ко всему контенту
    # В более сложной системе можно добавить права на основе ролей
    allowed_content_types = {
        'super_admin': ['hunt_types', 'season_announces', 'gallery', 'services', 'sights', 'site', 'contacts', 'video', 'map', 'partner', 'cta'],
        'admin': ['hunt_types', 'season_announces', 'gallery', 'services', 'sights']
    }
    
    if user.role in allowed_content_types:
        return content_type in allowed_content_types[user.role]
    return False

@app.route('/admin/content/edit', methods=['POST'])
@login_required
def edit_content():
    content_type = request.form.get('content_type')
    
    if not check_content_access(content_type, current_user):
        abort(403)
    
    # Обработка изменения контента
    # ...
```

### 5. Логирование безопасности

#### Логирование действий
```python
import logging
from logging.handlers import RotatingFileHandler
import os

# Настройка логирования безопасности
security_logger = logging.getLogger('security')
security_logger.setLevel(logging.INFO)

# Создание обработчика для файлов безопасности
if not os.path.exists('logs'):
    os.mkdir('logs')

file_handler = RotatingFileHandler('logs/security.log', maxBytes=10240000, backupCount=10)
file_handler.setFormatter(logging.Formatter(
    '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
))
file_handler.setLevel(logging.INFO)
security_logger.addHandler(file_handler)

def log_security_event(event_type, user_id, ip_address, details):
    """Логирование событий безопасности"""
    security_logger.info(
        f"EVENT: {event_type} | USER: {user_id} | IP: {ip_address} | DETAILS: {details}"
    )

# Использование в аутентификации
@app.route('/admin/login', methods=['GET', 'POST'])
def login():
    ip_address = request.remote_addr
    
    if request.method == 'POST':
        username = request.form['username']
        
        user = AdminUser.query.filter_by(username=username).first()
        
        if user and user.check_password(request.form['password']) and user.is_active:
            login_user(user)
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            log_security_event('LOGIN_SUCCESS', user.id, ip_address, f"User {username} logged in successfully")
            return redirect(url_for('admin.dashboard'))
        else:
            log_security_event('LOGIN_FAILED', None, ip_address, f"Failed login attempt for username: {username}")
            flash('Неверное имя пользователя или пароль', 'error')
    
    return render_template('admin/login.html')
```

### 6. Защита файлов

#### Безопасная загрузка файлов
```python
import os
from werkzeug.utils import secure_filename
import magic  # python-magic для определения типа файла

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'doc', 'docx'}
MAX_FILE_SIZE = 16 * 1024 * 1024  # 16MB

def allowed_file(filename):
    """Проверка разрешенного расширения файла"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def validate_file_type(file_path):
    """Проверка MIME-типа файла"""
    mime_type = magic.from_file(file_path, mime=True)
    allowed_mime_types = [
        'image/jpeg', 'image/png', 'image/gif',  # Изображения
        'application/pdf',  # PDF
        'application/msword',  # DOC
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document'  # DOCX
    ]
    return mime_type in allowed_mime_types

@app.route('/admin/files/upload', methods=['POST'])
@login_required
def upload_file():
    if 'file' not in request.files:
        flash('Файл не выбран', 'error')
        return redirect(request.url)
    
    file = request.files['file']
    
    if file.filename == '':
        flash('Файл не выбран', 'error')
        return redirect(request.url)
    
    if file and allowed_file(file.filename):
        # Проверка размера файла
        file.seek(0, os.SEEK_END)  # Перемещаемся в конец файла
        file_length = file.tell()
        if file_length > MAX_FILE_SIZE:
            flash('Файл слишком большой', 'error')
            return redirect(request.url)
        
        file.seek(0)  # Возвращаемся в начало файла
        
        # Создаем безопасное имя файла
        filename = secure_filename(file.filename)
        unique_filename = f"{int(time.time())}_{current_user.id}_{filename}"
        
        # Сохраняем во временный файл для проверки типа
        temp_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(temp_path)
        
        # Проверяем тип файла
        if not validate_file_type(temp_path):
            os.remove(temp_path)
            flash('Недопустимый тип файла', 'error')
            return redirect(request.url)
        
        # Сохраняем файл в базе данных
        db_file = File(
            filename=filename,
            filepath=os.path.join(app.config['UPLOAD_FOLDER'], unique_filename),
            file_type=get_file_type_by_extension(filename),
            size=file_length,
            uploaded_by=current_user.id
        )
        
        db.session.add(db_file)
        db.session.commit()
        
        flash('Файл успешно загружен', 'success')
        return redirect(url_for('admin_routes.files'))
    
    flash('Недопустимый тип файла', 'error')
    return redirect(request.url)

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
```

### 7. HTTPS и безопасность передачи данных

#### Редирект на HTTPS
```python
@app.before_request
def force_https():
    """Принудительный редирект на HTTPS в продакшене"""
    if not request.is_secure and os.getenv('FLASK_ENV') == 'production':
        return redirect(request.url.replace('http://', 'https://'))
```

#### Заголовки безопасности
```python
@app.after_request
def apply_security_headers(response):
    """Применение заголовков безопасности"""
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Content-Security-Policy'] = "default-src 'self'"
    return response
```

### 8. Регулярные проверки безопасности

#### Проверка уязвимостей
```python
def run_security_audit():
    """Проверка безопасности системы"""
    issues = []
    
    # Проверка на наличие администраторов с простыми паролями
    admins = AdminUser.query.all()
    for admin in admins:
        # В реальном приложении использовать более сложные проверки
        if admin.check_password('admin') or admin.check_password('123456') or admin.check_password('password'):
            issues.append(f"User {admin.username} has a weak password")
    
    # Проверка прав доступа к файлам
    import stat
    upload_dir = app.config['UPLOAD_FOLDER']
    if os.path.exists(upload_dir):
        dir_stat = os.stat(upload_dir)
        if dir_stat.st_mode & stat.S_IROTH or dir_stat.st_mode & stat.S_IWOTH:
            issues.append("Upload directory has world permissions")
    
    return issues
```

Эти меры безопасности обеспечат защиту системы администрирования от различных типов атак и обеспечат надежное разграничение доступа к функциям редактирования контента.
## Проектирование интерфейса администратора

Интерфейс администратора должен быть интуитивно понятным, функциональным и обеспечивать удобное управление контентом сайта. Ниже описаны ключевые аспекты проектирования интерфейса администратора:

### 1. Структура интерфейса

#### Общая архитектура
- Адаптивный дизайн для работы с различных устройств
- Четкая навигация с боковым меню
- Централизованная панель управления
- Интеграция с существующим стилем сайта для согласованности

#### Основные страницы админ-панели:
1. Дашборд (главная страница)
2. Редактирование контента
3. История изменений
4. Управление файлами
5. Настройки пользователя
6. Управление пользователями (для супер-администраторов)

### 2. Дашборд администратора

#### Структура дашборда
```html
<!-- templates/admin/dashboard.html -->
{% extends "admin/base.html" %}

{% block content %}
<div class="dashboard">
  <h1>Дашборд администратора</h1>
  
  <div class="dashboard-stats">
    <div class="stat-card">
      <h3>Всего изменений</h3>
      <p class="stat-number">{{ total_changes }}</p>
    </div>
    <div class="stat-card">
      <h3>Администраторов</h3>
      <p class="stat-number">{{ total_admins }}</p>
    </div>
    <div class="stat-card">
      <h3>Последние изменения</h3>
      <p class="stat-number">{{ recent_changes|length }}</p>
    </div>
  
  <div class="dashboard-content">
    <div class="recent-activity">
      <h2>Последние изменения</h2>
      <table class="activity-table">
        <thead>
          <tr>
            <th>Дата</th>
            <th>Пользователь</th>
            <th>Тип контента</th>
            <th>Действие</th>
            <th>Описание</th>
          </tr>
        </thead>
        <tbody>
          {% for change in recent_changes %}
          <tr>
            <td>{{ change.changed_at.strftime('%d.%m.%Y %H:%M') }}</td>
            <td>{{ change.admin.username }}</td>
            <td>{{ change.content_type }}</td>
            <td>{{ change.action }}</td>
            <td>{{ change.version.change_description if change.version and change.version.change_description else 'Без описания' }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
    
    <div class="quick-actions">
      <h2>Быстрые действия</h2>
      <div class="action-buttons">
        <a href="{{ url_for('admin_routes.content') }}" class="btn btn-primary">Редактировать контент</a>
        <a href="{{ url_for('admin_routes.content_history') }}" class="btn btn-secondary">История изменений</a>
        <a href="{{ url_for('admin_routes.files') }}" class="btn btn-secondary">Управление файлами</a>
      </div>
    </div>
  </div>
</div>
{% endblock %}
```

#### Стили дашборда
```css
/* static/css/admin.css */
.dashboard {
  padding: 20px;
}

.dashboard-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 20px;
  margin-bottom: 30px;
}

.stat-card {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 20px;
  text-align: center;
}

.stat-number {
  font-size: 2em;
 font-weight: bold;
  color: #2d3748;
}

.dashboard-content {
 display: grid;
 grid-template-columns: 2fr 1fr;
  gap: 30px;
}

.activity-table {
  width: 100%;
  border-collapse: collapse;
}

.activity-table th,
.activity-table td {
  padding: 10px;
  text-align: left;
  border-bottom: 1px solid #e2e8f0;
}

.action-buttons {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
```

### 3. Интерфейс редактирования контента

#### Структура страницы редактирования
```html
<!-- templates/admin/content.html -->
{% extends "admin/base.html" %}

{% block content %}
<div class="content-editor">
  <h1>Редактирование контента</h1>
  
  <div class="content-nav">
    <button class="nav-tab active" data-tab="hunt_types">Виды охоты</button>
    <button class="nav-tab" data-tab="season_announces">Сезонные анонсы</button>
    <button class="nav-tab" data-tab="services">Услуги</button>
    <button class="nav-tab" data-tab="sights">Достопримечательности</button>
    <button class="nav-tab" data-tab="site">Настройки сайта</button>
 </div>
  
  <div class="content-sections">
    <!-- Раздел "Виды охоты" -->
    <div class="content-section active" id="hunt_types-section">
      <div class="section-header">
        <h2>Виды охоты</h2>
        <button class="btn btn-primary" onclick="addHuntType()">Добавить вид охоты</button>
      </div>
      
      <div class="content-items" id="hunt_types-container">
        {% for hunt_type in content.hunt_types|default([]) %}
        <div class="content-item" data-key="{{ hunt_type.slug }}">
          <div class="item-header">
            <h3>{{ hunt_type.title }}</h3>
            <div class="item-actions">
              <button class="btn btn-sm btn-secondary" onclick="editHuntType(this)">Редактировать</button>
              <button class="btn btn-sm btn-danger" onclick="deleteHuntType(this)">Удалить</button>
            </div>
          </div>
          
          <div class="item-content" style="display: none;">
            <form class="edit-form">
              <input type="hidden" name="content_type" value="hunt_types">
              <input type="hidden" name="content_key" value="{{ hunt_type.slug }}">
              
              <div class="form-group">
                <label>Название:</label>
                <input type="text" name="title" value="{{ hunt_type.title }}" required>
              </div>
              
              <div class="form-group">
                <label>Цена:</label>
                <input type="text" name="price" value="{{ hunt_type.price }}" required>
              </div>
              
              <div class="form-group">
                <label>Slug:</label>
                <input type="text" name="slug" value="{{ hunt_type.slug }}" required>
              </div>
              
              <div class="form-group">
                <label>Изображения:</label>
                <div class="image-uploader">
                  {% for img in hunt_type.images|default([]) %}
                  <div class="image-item">
                    <img src="{{ url_for('static', filename=img) }}" alt="" style="width: 100px; height: 100px; object-fit: cover;">
                    <input type="text" name="images" value="{{ img }}" readonly>
                    <button type="button" class="btn btn-sm btn-danger" onclick="removeImage(this)">Удалить</button>
                  </div>
                  {% endfor %}
                  <button type="button" class="btn btn-sm btn-secondary" onclick="addImage(this)">Добавить изображение</button>
                </div>
              </div>
              
              <div class="form-actions">
                <button type="button" class="btn btn-secondary" onclick="cancelEdit(this)">Отмена</button>
                <button type="submit" class="btn btn-primary">Сохранить</button>
              </div>
            </form>
          </div>
        </div>
        {% endfor %}
      </div>
    </div>
    
    <!-- Остальные разделы будут аналогично -->
  </div>
</div>

<script>
// JavaScript для управления интерфейсом редактирования
document.addEventListener('DOMContentLoaded', function() {
    // Переключение вкладок
    const navTabs = document.querySelectorAll('.nav-tab');
    navTabs.forEach(tab => {
        tab.addEventListener('click', function() {
            // Удалить активный класс со всех вкладок
            navTabs.forEach(t => t.classList.remove('active'));
            // Добавить активный класс к текущей вкладке
            this.classList.add('active');
            
            // Скрыть все секции
            document.querySelectorAll('.content-section').forEach(section => {
                section.classList.remove('active');
            });
            
            // Показать соответствующую секцию
            const sectionId = this.getAttribute('data-tab') + '-section';
            document.getElementById(sectionId).classList.add('active');
        });
    });
    
    // Обработчики форм
    document.querySelectorAll('.edit-form').forEach(form => {
        form.addEventListener('submit', function(e) {
            e.preventDefault();
            
            const formData = new FormData(this);
            const contentData = {};
            
            // Сбор данных формы
            for (let [key, value] of formData.entries()) {
                if (key === 'images') {
                    if (!contentData[key]) contentData[key] = [];
                    contentData[key].push(value);
                } else {
                    contentData[key] = value;
                }
            }
            
            // Отправка данных на сервер
            fetch('/admin/content/edit', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'X-CSRFToken': '{{ csrf_token() }}'
                },
                body: new URLSearchParams({
                    content_type: contentData.content_type,
                    content_key: contentData.content_key,
                    content_data: JSON.stringify(contentData)
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    showMessage('Контент успешно обновлен', 'success');
                } else {
                    showMessage('Ошибка при обновлении контента', 'error');
                }
            })
            .catch(error => {
                showMessage('Ошибка при отправке данных', 'error');
            });
        });
    });
});

function editHuntType(button) {
    const item = button.closest('.content-item');
    const contentDiv = item.querySelector('.item-content');
    const header = item.querySelector('.item-header');
    
    if (contentDiv.style.display === 'none') {
        contentDiv.style.display = 'block';
        header.style.display = 'none';
        button.textContent = 'Сохранить';
    } else {
        // Сохранить изменения
        const form = contentDiv.querySelector('.edit-form');
        form.dispatchEvent(new Event('submit'));
    }
}

function cancelEdit(button) {
    const item = button.closest('.content-item');
    const contentDiv = item.querySelector('.item-content');
    const header = item.querySelector('.item-header');
    
    contentDiv.style.display = 'none';
    header.style.display = 'flex';
}

function addHuntType() {
    const container = document.getElementById('hunt_types-container');
    const newItem = document.createElement('div');
    newItem.className = 'content-item';
    newItem.innerHTML = `
        <div class="item-header">
            <h3>Новый вид охоты</h3>
            <div class="item-actions">
                <button class="btn btn-sm btn-secondary" onclick="editHuntType(this)">Редактировать</button>
                <button class="btn btn-sm btn-danger" onclick="deleteHuntType(this)">Удалить</button>
            </div>
        </div>
        
        <div class="item-content" style="display: none;">
            <form class="edit-form">
                <input type="hidden" name="content_type" value="hunt_types">
                <input type="hidden" name="content_key" value="new">
                
                <div class="form-group">
                    <label>Название:</label>
                    <input type="text" name="title" required>
                </div>
                
                <div class="form-group">
                    <label>Цена:</label>
                    <input type="text" name="price" required>
                </div>
                
                <div class="form-group">
                    <label>Slug:</label>
                    <input type="text" name="slug" required>
                </div>
                
                <div class="form-group">
                    <label>Изображения:</label>
                    <div class="image-uploader">
                        <button type="button" class="btn btn-sm btn-secondary" onclick="addImage(this)">Добавить изображение</button>
                    </div>
                
                <div class="form-actions">
                    <button type="button" class="btn btn-secondary" onclick="cancelEdit(this)">Отмена</button>
                    <button type="submit" class="btn btn-primary">Создать</button>
                </div>
            </form>
        </div>
    `;
    container.appendChild(newItem);
}

function showMessage(message, type) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message message-${type}`;
    messageDiv.textContent = message;
    document.body.appendChild(messageDiv);
    
    setTimeout(() => {
        messageDiv.remove();
    }, 3000);
}
</script>
```

### 4. Интерфейс истории изменений

#### Страница истории изменений
```html
<!-- templates/admin/history.html -->
{% extends "admin/base.html" %}

{% block content %}
<div class="history-page">
  <h1>История изменений</h1>
  
  <div class="filters">
    <select id="content-type-filter">
      <option value="">Все типы контента</option>
      <option value="hunt_types">Виды охоты</option>
      <option value="season_announces">Сезонные анонсы</option>
      <option value="services">Услуги</option>
      <option value="sights">Достопримечательности</option>
    </select>
    
    <input type="date" id="date-from" placeholder="С">
    <input type="date" id="date-to" placeholder="По">
    
    <button class="btn btn-primary" onclick="applyFilters()">Применить</button>
  </div>
  
  <div class="history-table-container">
    <table class="history-table">
      <thead>
        <tr>
          <th>Дата</th>
          <th>Пользователь</th>
          <th>Тип контента</th>
          <th>Ключ</th>
          <th>Действие</th>
          <th>Описание</th>
          <th>Действия</th>
        </tr>
      </thead>
      <tbody>
        {% for change in changes.items %}
        <tr>
          <td>{{ change.changed_at.strftime('%d.%m.%Y %H:%M') }}</td>
          <td>{{ change.admin.username }}</td>
          <td>{{ change.content_type }}</td>
          <td>{{ change.content_key }}</td>
          <td>{{ change.action }}</td>
          <td>{{ change.version.change_description if change.version and change.version.change_description else 'Без описания' }}</td>
          <td>
            <button class="btn btn-sm btn-info" onclick="viewChange({{ change.id }})">Просмотр</button>
            {% if change.action != 'delete' %}
            <button class="btn btn-sm btn-warning" onclick="rollbackToVersion({{ change.version_id if change.version_id else change.id }})">Откатить</button>
            {% endif %}
          </td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
  
  <div class="pagination">
    {% if changes.has_prev %}
      <a href="{{ url_for('admin_routes.content_history', page=changes.prev_num) }}" class="btn btn-secondary">Предыдущая</a>
    {% endif %}
    
    <span>Страница {{ changes.page }} из {{ changes.pages }}</span>
    
    {% if changes.has_next %}
      <a href="{{ url_for('admin_routes.content_history', page=changes.next_num) }}" class="btn btn-secondary">Следующая</a>
    {% endif %}
  </div>
</div>

<script>
function viewChange(changeId) {
    // Открытие модального окна с деталями изменения
    fetch(`/admin/changes/${changeId}/details`)
    .then(response => response.json())
    .then(data => {
        // Отображение деталей в модальном окне
        showModal('Детали изменения', `
            <h3>Старое значение:</h3>
            <pre>${JSON.stringify(data.old_value, null, 2)}</pre>
            <h3>Новое значение:</h3>
            <pre>${JSON.stringify(data.new_value, null, 2)}</pre>
        `);
    });
}

function rollbackToVersion(versionId) {
    if (confirm('Вы уверены, что хотите откатить к этой версии?')) {
        fetch(`/admin/versions/${versionId}/rollback`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
                'X-CSRFToken': '{{ csrf_token() }}'
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                showMessage('Версия успешно восстановлена', 'success');
                setTimeout(() => location.reload(), 1000);
            } else {
                showMessage('Ошибка при восстановлении версии', 'error');
            }
        });
    }
}

function applyFilters() {
    const contentType = document.getElementById('content-type-filter').value;
    const dateFrom = document.getElementById('date-from').value;
    const dateTo = document.getElementById('date-to').value;
    
    let url = '/admin/content/history';
    const params = [];
    
    if (contentType) params.push(`content_type=${contentType}`);
    if (dateFrom) params.push(`date_from=${dateFrom}`);
    if (dateTo) params.push(`date_to=${dateTo}`);
    
    if (params.length > 0) {
        url += '?' + params.join('&');
    }
    
    window.location.href = url;
}
</script>
```

### 5. Интерфейс управления файлами

#### Страница управления файлами
```html
<!-- templates/admin/files.html -->
{% extends "admin/base.html" %}

{% block content %}
<div class="files-page">
  <h1>Управление файлами</h1>
  
  <div class="upload-section">
    <h2>Загрузить файл</h2>
    <form id="upload-form" enctype="multipart/form-data">
      <div class="file-upload-area" id="drop-zone">
        <p>Перетащите файлы сюда или нажмите для выбора</p>
        <input type="file" id="file-input" name="file" multiple>
        <button type="button" class="btn btn-primary" onclick="document.getElementById('file-input').click()">Выбрать файлы</button>
      </div>
      <button type="submit" class="btn btn-success">Загрузить</button>
    </form>
  </div>
  
  <div class="files-grid">
    <h2>Загруженные файлы</h2>
    <div class="file-grid-container">
      {% for file in files %}
      <div class="file-item">
        {% if file.file_type == 'image' %}
        <img src="{{ url_for('static', filename=file.filepath.replace('hunt_app/static/', '')) }}" alt="{{ file.filename }}" class="file-preview">
        {% else %}
        <div class="file-icon">{{ file.filename.split('.')[-1].upper() }}</div>
        {% endif %}
        
        <div class="file-info">
          <div class="file-name">{{ file.filename }}</div>
          <div class="file-meta">
            <span class="file-size">{{ "%.2f"|format(file.size/1024/1024) }} MB</span>
            <span class="file-uploaded">Загружен: {{ file.uploaded_at.strftime('%d.%m.%Y') }}</span>
          </div>
        </div>
        
        <div class="file-actions">
          <a href="{{ url_for('static', filename=file.filepath.replace('hunt_app/static/', '')) }}" target="_blank" class="btn btn-sm btn-secondary">Просмотр</a>
          <button class="btn btn-sm btn-danger" onclick="deleteFile({{ file.id }})">Удалить</button>
        </div>
      </div>
      {% endfor %}
    </div>
 </div>
</div>

<script>
document.getElementById('upload-form').addEventListener('submit', function(e) {
    e.preventDefault();
    
    const formData = new FormData();
    const files = document.getElementById('file-input').files;
    
    for (let i = 0; i < files.length; i++) {
        formData.append('file', files[i]);
    }
    
    fetch('/admin/files/upload', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showMessage('Файлы успешно загружены', 'success');
            setTimeout(() => location.reload(), 1000);
        } else {
            showMessage('Ошибка при загрузке файлов: ' + data.error, 'error');
        }
    });
});

// Обработка drag and drop
const dropZone = document.getElementById('drop-zone');
dropZone.addEventListener('dragover', function(e) {
    e.preventDefault();
    this.classList.add('drag-over');
});

dropZone.addEventListener('dragleave', function() {
    this.classList.remove('drag-over');
});

dropZone.addEventListener('drop', function(e) {
    e.preventDefault();
    this.classList.remove('drag-over');
    
    const files = e.dataTransfer.files;
    document.getElementById('file-input').files = files;
});

function deleteFile(fileId) {
    if (confirm('Вы уверены, что хотите удалить этот файл?')) {
        fetch(`/admin/files/${fileId}/delete`, {
            method: 'POST',
            headers: {
                'X-CSRFToken': '{{ csrf_token() }}'
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                showMessage('Файл успешно удален', 'success');
                setTimeout(() => location.reload(), 1000);
            } else {
                showMessage('Ошибка при удалении файла', 'error');
            }
        });
    }
}
</script>

<style>
.file-upload-area {
    border: 2px dashed #ccc;
    border-radius: 8px;
    padding: 40px;
    text-align: center;
    cursor: pointer;
    transition: border-color 0.3s;
}

.file-upload-area.drag-over {
    border-color: #007bff;
    background-color: #f8f9fa;
}

.files-grid {
    margin-top: 30px;
}

.file-grid-container {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
    gap: 20px;
}

.file-item {
    border: 1px solid #ddd;
    border-radius: 8px;
    padding: 15px;
    display: flex;
    flex-direction: column;
}

.file-preview {
    width: 100%;
    height: 150px;
    object-fit: cover;
    border-radius: 4px;
    margin-bottom: 10px;
}

.file-icon {
    width: 100%;
    height: 150px;
    display: flex;
    align-items: center;
    justify-content: center;
    background-color: #f0f0f0;
    border-radius: 4px;
    margin-bottom: 10px;
    font-weight: bold;
    text-transform: uppercase;
}

.file-info {
    flex-grow: 1;
}

.file-name {
    font-weight: bold;
    margin-bottom: 5px;
    word-break: break-all;
}

.file-meta {
    font-size: 0.8em;
    color: #666;
    display: flex;
    flex-direction: column;
    gap: 3px;
}

.file-actions {
    margin-top: 10px;
    display: flex;
    gap: 5px;
}
</style>
{% endblock %}
```

### 6. Адаптивность и UX

#### Адаптивный дизайн
```css
/* Адаптивность для админ-панели */
@media (max-width: 768px) {
    .admin-nav {
        flex-direction: column;
        align-items: flex-start;
    }
    
    .nav-menu {
        width: 100%;
        margin-top: 10px;
    }
    
    .nav-menu li {
        width: 10%;
    }
    
    .dashboard-content {
        grid-template-columns: 1fr;
    }
    
    .content-nav {
        overflow-x: auto;
        white-space: nowrap;
        padding: 10px 0;
    }
    
    .content-nav .nav-tab {
        min-width: 120px;
        margin-right: 5px;
    }
    
    .history-table {
        display: block;
        overflow-x: auto;
    }
    
    .file-grid-container {
        grid-template-columns: 1fr;
    }
}

/* Модальные окна */
.modal {
    position: fixed;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    background: rgba(0, 0, 0, 0.5);
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 1000;
}

.modal-content {
    background: white;
    padding: 20px;
    border-radius: 8px;
    max-width: 80%;
    max-height: 80%;
    overflow-y: auto;
}
```

### 7. Интеграция существующим интерфейсом

Для обеспечения согласованности существующим дизайном сайта, админ-панель будет использовать схожую цветовую схему и стили, но с более функциональной ориентацией:

```css
/* Использование цветов из существующего дизайна */
:root {
    --admin-bg: #0b0f14;
    --admin-ink: #e7edf3;
    --admin-muted: #a9b3bd;
    --admin-brand: #2b6cb0;
    --admin-card: #121821;
    --admin-ring: rgba(43,108,176,.3);
    --admin-success: #48bb78;
    --admin-warning: #ecc94b;
    --admin-danger: #f56565;
    --admin-info: #4299e1;
}

.admin-main {
    background-color: var(--admin-bg);
    color: var(--admin-ink);
    min-height: 100vh;
}

.btn {
    appearance: none;
    border: 1px solid #234d80;
    background: #1d3d67;
    color: #fff;
    border-radius: 10px;
    padding: 8px 16px;
    cursor: pointer;
    text-decoration: none;
    display: inline-block;
}

.btn-primary { background: var(--admin-brand); border-color: var(--admin-brand); }
.btn-success { background: var(--admin-success); border-color: var(--admin-success); }
.btn-warning { background: var(--admin-warning); border-color: var(--admin-warning); }
.btn-danger { background: var(--admin-danger); border-color: var(--admin-danger); }
.btn-info { background: var(--admin-info); border-color: var(--admin-info); }
.btn-secondary { background: #4a5568; border-color: #4a5568; }

.btn-sm { padding: 4px 8px; font-size: 0.875em; }
```

Этот интерфейс администратора обеспечит удобное и безопасное управление контентом сайта с возможностью отслеживания изменений и восстановления предыдущих версий.
## Документирование архитектурных решений

Для обеспечения понимания, поддержки и дальнейшего развития системы авторизации администратора, важно зафиксировать ключевые архитектурные решения и принципы. Ниже представлены основные аспекты архитектуры:

### 1. Общая архитектурная схема

```mermaid
graph TB
    subgraph "Клиентская сторона"
        A[Браузер администратора]
    end
    
    subgraph "Веб-сервер"
        B[Flask приложение]
        C[Аутентификация Flask-Login]
        D[Сессии]
    end
    
    subgraph "База данных"
        E[SQLite/PostgreSQL]
        F[Таблица AdminUser]
        G[Таблица ContentVersion]
        H[Таблица ContentChange]
        I[Таблица File]
    end
    
    subgraph "Файловая система"
        J[content.json]
        K[Загруженные файлы]
    end
    
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    E --> G
    E --> H
    E --> I
    G --> J
    I --> K
```

### 2. Ключевые архитектурные принципы

#### 2.1. Модульность
- Система аутентификации реализована как отдельные модули (auth, admin_routes)
- Логика версионирования изолирована в моделях ContentVersion и ContentChange
- Интерфейс администратора отделен от основного интерфейса сайта

#### 2.2. Безопасность
- Все пароли хешируются с использованием PBKDF2
- Реализована защита от CSRF-атак
- Ограничение числа попыток входа
- Проверка MIME-типов загружаемых файлов

#### 2.3. Надежность
- Полная история изменений контента
- Возможность отката к любой предыдущей версии
- Резервное копирование контента
- Кеширование для повышения производительности

#### 2.4. Масштабируемость
- Использование SQLAlchemy для работы с базой данных
- Возможность переключения с SQLite на PostgreSQL
- Модульная архитектура для легкого добавления новых функций

### 3. Потоки данных

#### 3.1. Процесс аутентификации
1. Администратор вводит учетные данные на странице `/admin/login`
2. Данные проверяются в базе данных
3. При успешной проверке создается сессия с использованием Flask-Login
4. Администратор получает доступ к защищенным маршрутам

#### 3.2. Процесс редактирования контента
1. Администратор вносит изменения в интерфейсе
2. Данные отправляются на сервер
3. Создается новая версия в ContentVersion
4. Создается запись в ContentChange
5. Обновляется файл content.json
6. Инвалидируется кеш

#### 3.3. Процесс загрузки файлов
1. Администратор выбирает файл в интерфейсе
2. Файл проверяется на безопасность
3. Файл сохраняется в файловую систему
4. Создается запись в таблице File
5. Обновляется контент, если файл используется

### 4. Технические ограничения и допущения

#### 4.1. Ограничения
- Максимальный размер загружаемого файла: 16 МБ
- Время жизни сессии: 8 часов
- Время бездействия до автоматического выхода: 30 минут
- Максимум 5 неудачных попыток входа за 15 минут

#### 4.2. Допущения
- Все администраторы имеют равные права (кроме супер-администраторов)
- Файл content.json является основным источником данных для сайта
- Резервные копии создаются при каждом изменении контента

### 5. Требования к развертыванию

#### 5.1. Зависимости
- Python 3.8+
- Flask 2.3.4+
- Flask-Login 0.6.3+
- Flask-SQLAlchemy 3.0.5+
- python-docx 0.8.11+
- python-dotenv 1.0.0+
- email-validator 1.3.1+
- jsondiff 2.0.0+
- Flask-Caching 2.1.0+

#### 5.2. Переменные окружения
- `FLASK_SECRET` - секретный ключ для сессий
- `DATABASE_URL` - строка подключения к базе данных
- `FLASK_ENV` - режим работы (development/production)
- `UPLOAD_FOLDER` - папка для загрузки файлов

#### 5.3. Структура базы данных
После запуска приложения и выполнения скрипта инициализации будут созданы следующие таблицы:
- `admin_user` - информация о пользователях
- `content_version` - версии контента
- `content_change` - история изменений
- `file` - информация о загруженных файлах

### 6. Тестирование архитектуры

#### 6.1. Модульное тестирование
```python
# tests/test_auth.py
import unittest
from app import app, db
from models import AdminUser

class TestAuth(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.app = app.test_client()
        
        with app.app_context():
            db.create_all()
    
    def test_login(self):
        # Создание тестового пользователя
        user = AdminUser(username='test', email='test@example.com')
        user.set_password('password')
        db.session.add(user)
        db.session.commit()
        
        # Проверка входа
        response = self.app.post('/admin/login', data={
            'username': 'test',
            'password': 'password'
        })
        self.assertEqual(response.status_code, 302)  # Редирект после входа
```

#### 6.2. Интеграционное тестирование
```python
# tests/test_content_management.py
class TestContentManagement(unittest.TestCase):
    def test_content_versioning(self):
        # Проверка создания новой версии при изменении контента
        initial_version_count = ContentVersion.query.count()
        
        # Внесение изменений
        self.client.post('/admin/content/edit', data={
            'content_type': 'hunt_types',
            'content_key': 'test_hunt',
            'content_data': '{"title": "Test Hunt", "price": "1000"}'
        })
        
        # Проверка, что создана новая версия
        new_version_count = ContentVersion.query.count()
        self.assertEqual(new_version_count, initial_version_count + 1)
```

### 7. Мониторинг и логирование

#### 7.1. Логирование безопасности
- Все попытки входа (успешные и неудачные)
- Все изменения контента
- Загрузка и удаление файлов
- Действия с пользователями

#### 7.2. Метрики производительности
- Время отклика страниц админ-панели
- Частота обращений к базе данных
- Использование кеша

### 8. Резервное копирование и восстановление

#### 8.1. Регулярное резервное копирование
- Создание резервных копий content.json при каждом изменении
- Архивация базы данных (рекомендуется ежедневно)
- Хранение резервных копий за последние 30 дней

#### 8.2. Процедура восстановления
1. Восстановление базы данных из резервной копии
2. Запуск скрипта обновления content.json из базы данных
3. Проверка работоспособности системы

### 9. Рекомендации по обслуживанию

#### 9.1. Регулярное обслуживание
- Очистка старых сессий
- Удаление неиспользуемых файлов
- Оптимизация базы данных
- Обновление зависимостей

#### 9.2. Безопасность
- Регулярное обновление паролей администраторов
- Мониторинг подозрительной активности
- Аудит прав доступа

### 10. Расширения и будущие улучшения

#### 10.1. Возможные расширения
- Добавление многофакторной аутентификации
- Реализация ролевой системы с различными уровнями доступа
- Интеграция с внешними системами аутентификации (OAuth)
- Добавление API для удаленного управления контентом

#### 10.2. Улучшения производительности
- Внедрение более продвинутого кеширования
- Оптимизация запросов к базе данных
- Использование CDN для статических файлов

Данная архитектура обеспечивает надежную, безопасную и масштабируемую систему аутентификации администратора с возможностью управления контентом сайта "Охотничье хозяйство «Энергия»".