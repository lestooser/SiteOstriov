from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, session
from flask_login import login_user, logout_user, login_required, current_user
from datetime import datetime, timedelta
import time
import re

# Импортируем модели и расширения
from ..models.admin_user import AdminUser, db
from ..auth import login_manager

# Создаем Blueprint для аутентификации
bp = Blueprint('auth', __name__)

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
    
    return None


# Добавляем middleware для проверки сессии
from flask import session
from functools import wraps
from datetime import timedelta

@bp.route('/login', methods=['GET', 'POST'])
def login():
    ip_address = request.remote_addr
    
    # Проверка числа попыток
    if not check_login_attempts(ip_address):
        flash('Слишком много неудачных попыток входа. Попробуйте позже.', 'error')
        return render_template('admin/login.html')
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        remember_me = bool(request.form.get('remember_me'))
        
        user = AdminUser.query.filter_by(username=username).first()
        
        if user and user.check_password(password) and user.is_active:
            login_user(user, remember=remember_me)
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            # Очистка попыток после успешного входа
            if ip_address in login_attempts:
                del login_attempts[ip_address]
            
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('admin.dashboard'))
        else:
            record_failed_login_attempt(ip_address)
            flash('Неверное имя пользователя или пароль', 'error')
    
    return render_template('admin/login.html')

@bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@login_manager.user_loader
def load_user(user_id):
    try:
        return AdminUser.query.get(int(user_id))
    except (TypeError, ValueError):
        return None