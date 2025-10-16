(function(){
  const btn = document.getElementById('open-application');
  const modal = document.getElementById('application-modal');
  const cfg = window.__HOME_CONFIG__ || {};
  const mode = (cfg.open_mode || 'iframe').toLowerCase();
  const formUrl = cfg.form_url || '/apply';

  // создаём iframe при открытии модала
  function openModal(){
    modal.removeAttribute('hidden');
    document.body.style.overflow = 'hidden';

    // если в разметке нет контейнера под iframe — добавим на лету
    let body = modal.querySelector('.modal-card .modal-body');
    if (!body) {
      body = document.createElement('div');
      body.className = 'modal-body';
      modal.querySelector('.modal-card').appendChild(body);
    }
    body.innerHTML = '';

    if (mode === 'iframe') {
      const iframe = document.createElement('iframe');
      iframe.src = formUrl;
      iframe.style.width = '100%';
      iframe.style.height = '70vh';
      iframe.style.border = '0';
      iframe.onload = () => {
        // если после отправки форма редиректит на /thanks или ?success=1,
        // при необходимости можно отловить тут и закрыть модал.
        // (same-origin — читается location)
      };
      body.appendChild(iframe);
    } else if (mode === 'redirect') {
      window.location.href = formUrl;
    } else {
      body.innerHTML = '<p class="copy">Режим modal без iframe пока заглушка.</p>';
    }
  }

  function closeModal(){
    modal.setAttribute('hidden','');
    document.body.style.overflow = '';
    const body = modal.querySelector('.modal-body');
    if (body) body.innerHTML = ''; // выгружаем iframe
  }

  btn?.addEventListener('click', (e)=>{ e.preventDefault(); openModal(); });
  modal?.addEventListener('click', (e)=>{ if (e.target.closest('[data-close="1"]')) closeModal(); });
})();
