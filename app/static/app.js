import { api, Store } from './ui.js';
import { Sprint } from './sprint.js';

const $ = s => document.querySelector(s);
const setStatus = t => { $('#sync').textContent = t; };

async function start() {
  const session = await api('/session');
  if (session.passwordRequired && !session.authenticated) {
    $('#login').hidden = false;
    $('#login').addEventListener('submit', async e => {
      e.preventDefault();
      try { await api('/login', { method: 'POST', body: { password: $('#password').value } }); location.reload(); }
      catch { $('#login-error').textContent = 'That password did not work.'; }
    }, { once: false });
    return;
  }
  const [content, progress] = await Promise.all([api('/content'), api('/progress')]);
  document.title = content.title;
  $('#app').hidden = false;
  new Sprint($('#app'), content, new Store(progress), setStatus).render();
}

start().catch(e => { $('#app').hidden = false; $('#app').textContent = 'Could not open the studio: ' + e.message; });
