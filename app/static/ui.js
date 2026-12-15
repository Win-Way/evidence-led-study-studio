// Small shared helpers: escaping, chain markup and the API client.
export const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

// rows: [{label, steps: [[node, edgeLabelOrNull], ...]}]
export function chainHTML(rows) {
  return `<div class="chain">${rows.map(r => `<div class="chain-row">${r.label ? `<div class="chain-label">${esc(r.label)}</div>` : ''}<ol class="chain-steps">${r.steps
    .map(([node, edge]) => `<li class="node">${esc(node)}</li>${edge ? `<li class="edge"><span>${esc(edge)}</span></li>` : ''}`).join('')}</ol></div>`).join('')}</div>`;
}

export async function api(path, { method = 'GET', body } = {}) {
  const res = await fetch('/api' + path, { method, credentials: 'same-origin', headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined });
  if (!res.ok) { const err = new Error((await res.json().catch(() => ({}))).detail || res.statusText); err.status = res.status; throw err; }
  return res.json();
}

// Progress is one JSON document per key with optimistic revisions; saves are debounced and serialized.
export class Store {
  constructor(progress) { this.docs = progress; this.timers = {}; this.queue = Promise.resolve(); }
  get(key, fallback) { return this.docs[key]?.value ?? fallback; }
  set(key, value, onStatus = () => {}) {
    this.docs[key] = { value, revision: this.docs[key]?.revision ?? 0 };
    clearTimeout(this.timers[key]); onStatus('Saving…');
    this.timers[key] = setTimeout(() => {
      this.queue = this.queue.then(async () => {
        const doc = this.docs[key];
        try { const r = await api('/progress/' + encodeURIComponent(key), { method: 'PUT', body: { value: doc.value, revision: doc.revision } }); doc.revision = r.revision; onStatus('Saved'); }
        catch (e) { onStatus(e.status === 409 ? 'Changed on another device — reload to continue' : 'Not saved: ' + e.message); }
      });
    }, 400);
  }
  event(type, item, data = {}) { return api('/events', { method: 'POST', body: { type, item, data } }).catch(() => {}); }
}
