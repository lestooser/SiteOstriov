// JavaScript для админ-панели

// Глобальные переменные
let currentEditType = '';
let currentEditData = {};

// Функция инициализации админ-панели
document.addEventListener('DOMContentLoaded', function() {
    // Инициализация всплывающих подсказок
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
    
    // Инициализация всплывающих окон
    var popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    var popoverList = popoverTriggerList.map(function (popoverTriggerEl) {
        return new bootstrap.Popover(popoverTriggerEl);
    });
});

// Функция для показа уведомлений
function showNotification(message, type = 'info') {
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type} alert-dismissible fade show position-fixed`;
    alertDiv.style.top = '20px';
    alertDiv.style.right = '20px';
    alertDiv.style.zIndex = '9999';
    alertDiv.style.minWidth = '300px';
    
    alertDiv.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    document.body.appendChild(alertDiv);
    
    // Автоматическое удаление уведомления через 5 секунд
    setTimeout(() => {
        if (alertDiv.parentNode) {
            alertDiv.parentNode.removeChild(alertDiv);
        }
    }, 5000);
}

// Функция для отправки AJAX-запросов
function sendAjaxRequest(url, method, data, successCallback, errorCallback) {
    const xhr = new XMLHttpRequest();
    
    xhr.onreadystatechange = function() {
        if (xhr.readyState === XMLHttpRequest.DONE) {
            if (xhr.status >= 20 && xhr.status < 300) {
                try {
                    const response = JSON.parse(xhr.responseText);
                    if (successCallback) successCallback(response);
                } catch (e) {
                    if (errorCallback) errorCallback(e);
                }
            } else {
                if (errorCallback) errorCallback(new Error(`HTTP Error: ${xhr.status}`));
            }
        }
    };
    
    xhr.open(method, url, true);
    xhr.setRequestHeader('Content-Type', 'application/x-www-form-urlencoded');
    xhr.send(data);
}

// Функция для проверки валидности формы
function validateForm(formElement) {
    let isValid = true;
    const inputs = formElement.querySelectorAll('input[required], textarea[required], select[required]');
    
    inputs.forEach(input => {
        if (!input.value.trim()) {
            input.classList.add('is-invalid');
            isValid = false;
        } else {
            input.classList.remove('is-invalid');
        }
    });
    
    return isValid;
}

// Функция для очистки валидации формы
function clearFormValidation(formElement) {
    const inputs = formElement.querySelectorAll('.is-invalid');
    inputs.forEach(input => {
        input.classList.remove('is-invalid');
    });
}

// Функция для показа/скрытия спиннера загрузки
function toggleSpinner(element, show = true) {
    if (show) {
        element.innerHTML = '<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> Загрузка...';
        element.disabled = true;
    } else {
        element.innerHTML = element.getAttribute('data-original-text') || element.innerHTML;
        element.disabled = false;
    }
}

// Функция для форматирования даты
function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('ru-RU', {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
}

// Функция для загрузки изображения
function uploadImage(input, callback) {
    const file = input.files[0];
    if (!file) {
        showNotification('Пожалуйста, выберите файл', 'warning');
        return;
    }
    
    // Проверка типа файла
    const allowedTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif'];
    if (!allowedTypes.includes(file.type)) {
        showNotification('Недопустимый тип файла. Разрешены только изображения.', 'danger');
        return;
    }
    
    // Проверка размера файла (максимум 5 МБ)
    const maxSize = 5 * 1024 * 1024;
    if (file.size > maxSize) {
        showNotification('Файл слишком большой. Максимальный размер 5 МБ.', 'danger');
        return;
    }
    
    const formData = new FormData();
    formData.append('file', file);
    
    fetch('/admin/files/upload', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(result => {
        if (result.success) {
            if (callback) callback(result.filepath);
            showNotification('Изображение успешно загружено', 'success');
        } else {
            showNotification('Ошибка при загрузке изображения: ' + result.error, 'danger');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showNotification('Ошибка при загрузке изображения', 'danger');
    });
}

// Функция для форматирования чисел (цены)
function formatPrice(price) {
    if (typeof price === 'string') {
        price = parseFloat(price.replace(/[^\d.]/g, ''));
    }
    
    if (isNaN(price)) {
        return '0 руб.';
    }
    
    return new Intl.NumberFormat('ru-RU', {
        style: 'currency',
        currency: 'RUB',
        minimumFractionDigits: 0
    }).format(price);
}

// Функция для валидации URL
function isValidUrl(string) {
    try {
        const url = new URL(string);
        return url.protocol === 'http:' || url.protocol === 'https:';
    } catch (_) {
        return false;
    }
}

// Функция для копирования текста в буфер обмена
function copyToClipboard(text) {
    navigator.clipboard.writeText(text).then(function() {
        showNotification('Текст скопирован в буфер обмена', 'success');
    }, function(err) {
        console.error('Ошибка копирования: ', err);
        showNotification('Ошибка копирования в буфер обмена', 'danger');
    });
}

// Функция для экранирования HTML
function escapeHtml(unsafe) {
    if (typeof unsafe !== 'string') {
        return unsafe;
    }
    
    return unsafe
        .replace(/&/g, "&")
        .replace(/</g, "<")
        .replace(/>/g, ">")
        .replace(/"/g, String.fromCharCode(34))
        .replace(/'/g, String.fromCharCode(39));
}

// Функция для получения параметров из URL
function getUrlParameter(name) {
    const urlParams = new URLSearchParams(window.location.search);
    return urlParams.get(name);
}

// Функция для обновления URL с параметрами
function updateUrlParameter(key, value) {
    const urlParams = new URLSearchParams(window.location.search);
    urlParams.set(key, value);
    
    const newUrl = window.location.pathname + '?' + urlParams.toString();
    window.history.replaceState({}, '', newUrl);
}

// Функция для обработки отправки формы с предотвращением повторной отправки
function handleFormSubmit(formId, submitHandler) {
    const form = document.getElementById(formId);
    if (!form) {
        console.error(`Форма с id ${formId} не найдена`);
        return;
    }
    
    let isSubmitting = false;
    
    form.addEventListener('submit', function(e) {
        e.preventDefault();
        
        if (isSubmitting) {
            return; // Предотвращение повторной отправки
        }
        
        if (!validateForm(form)) {
            showNotification('Пожалуйста, заполните все обязательные поля', 'warning');
            return;
        }
        
        isSubmitting = true;
        const submitButton = form.querySelector('button[type="submit"]');
        if (submitButton) {
            submitButton.setAttribute('data-original-text', submitButton.innerHTML);
            toggleSpinner(submitButton, true);
        }
        
        submitHandler(form)
            .then(() => {
                isSubmitting = false;
                if (submitButton) {
                    toggleSpinner(submitButton, false);
                }
            })
            .catch(error => {
                console.error('Ошибка обработки формы:', error);
                isSubmitting = false;
                if (submitButton) {
                    toggleSpinner(submitButton, false);
                }
                showNotification('Ошибка при отправке формы', 'danger');
            });
    });
}

// Экспорт функций для использования в других модулях
window.AdminUtils = {
    showNotification,
    sendAjaxRequest,
    validateForm,
    clearFormValidation,
    toggleSpinner,
    formatDate,
    uploadImage,
    formatPrice,
    isValidUrl,
    copyToClipboard,
    escapeHtml,
    getUrlParameter,
    updateUrlParameter,
    handleFormSubmit
};