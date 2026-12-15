// Sprint: one card per known gap. Learn (chain + full-mark answer) → check one link → write from memory.
import { esc, chainHTML } from './ui.js';
import { Simulator } from './simulator.js';

const KEY = 'sprint';

export class Sprint {
  constructor(root, content, store, setStatus) {
    Object.assign(this, { root, content, store, setStatus, card: null, step: 'learn', pick: null, revealed: false, got: {}, sim: null, walkTimer: null });
    this.groups = [...new Set(content.cards.map(c => c.group))];
    this.cards = this.groups.flatMap(g => content.cards.filter(c => c.group === g));
    root.addEventListener('click', e => this.click(e));
  }

  record(id) { return this.store.get(KEY, { cards: {} }).cards[id] || {}; }
  save(id, patch, event, data = {}) {
    const doc = this.store.get(KEY, { cards: {} });
    this.store.set(KEY, { ...doc, cards: { ...doc.cards, [id]: { ...(doc.cards[id] || {}), ...patch, updatedAt: new Date().toISOString() } } }, this.setStatus);
    if (event) this.store.event(event, id, data);
  }

  // Stable per-card rotation so the correct option is not always first.
  order(c) { const n = c.check.options.length; let h = 0; for (const ch of c.id) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return Array.from({ length: n }, (_, i) => (h % n + i) % n); }

  countdown() {
    const ms = Date.parse(this.content.examDate || '') - Date.now();
    if (!Number.isFinite(ms)) return '';
    if (ms <= 0) return 'Exam time';
    return `${Math.floor(ms / 3600000)} h ${Math.floor(ms % 3600000 / 60000)} min until the exam`;
  }

  status(c) {
    const r = this.record(c.id);
    if (r.written) return { cls: r.got === r.of ? 'done' : 'partial', text: `Written from memory · ${r.got}/${r.of} points` };
    if (r.checked) return { cls: 'checked', text: r.checkCorrect ? 'Check passed — write it next' : 'Check missed — revisit' };
    return { cls: '', text: 'Not started' };
  }

  render(focus) {
    this.sim?.dispose(); this.sim = null; clearInterval(this.walkTimer);
    const c = this.card && this.cards.find(x => x.id === this.card);
    this.root.innerHTML = c ? this.cardView(c) : this.list();
    const done = this.cards.filter(x => this.record(x.id).written).length;
    this.root.querySelector('.progress span')?.style.setProperty('width', `${Math.round(100 * done / Math.max(1, this.cards.length))}%`);
    const host = this.root.querySelector('[data-sim-host]');
    if (host) {
      const spec = this.content.simulators[host.dataset.simHost];
      this.sim = new Simulator(host, spec, { onPredict: r => this.save(c.id, { predictions: (this.record(c.id).predictions || 0) + 1, predictionsCorrect: (this.record(c.id).predictionsCorrect || 0) + (r.correct ? 1 : 0) }, 'sim-predict', r) });
      this.sim.mount();
    }
    if (focus) this.root.querySelector(focus)?.focus({ preventScroll: true });
  }

  list() {
    const done = this.cards.filter(c => this.record(c.id).written).length, count = this.countdown(), sims = this.cards.filter(c => c.simulator);
    return `<div class="head"><span class="eyebrow">${esc(this.content.course)}${count ? ' · ' + esc(count) : ''}</span><h1 tabindex="-1">${esc(this.content.title)}</h1><p>${esc(this.content.intro)}</p>
      <div class="progress" role="img" aria-label="${done} of ${this.cards.length} written from memory"><span></span></div><p class="progress-text">${done} of ${this.cards.length} written from memory</p>
      <ol class="how"><li><b>See the chain</b>: every cause and effect on one screen</li><li><b>Read the full-mark answer</b>: the points a marker wants</li><li><b>Check one link</b></li><li><b>Write it from memory</b>, then tick what you got</li></ol>
      ${sims.map(c => `<button class="feature" data-open="${esc(c.id)}"><span class="tag">Interactive</span><b>${esc(this.content.simulators[c.simulator].title)} simulator</b><span>${esc(this.content.simulators[c.simulator].blurb || '')}</span></button>`).join('')}</div>
      ${this.groups.map(g => `<section class="group"><h2>${esc(g)}</h2><div class="grid">${this.cards.filter(c => c.group === g).map(c => { const s = this.status(c); return `<button class="tile ${s.cls}" data-open="${esc(c.id)}"><span class="source">${esc(c.source)}</span><b>${esc(c.title)}</b><span class="status">${esc(s.text)}</span></button>`; }).join('')}</div></section>`).join('')}`;
  }

  cardView(c) {
    const i = this.cards.findIndex(x => x.id === c.id), prev = this.cards[i - 1], next = this.cards[i + 1];
    const steps = [['learn', '1 · Learn it'], ['check', '2 · Check one link'], ['write', '3 · Write it from memory']];
    const body = this.step === 'learn' ? this.learn(c) : this.step === 'check' ? this.check(c) : this.write(c);
    return `<div class="topbar"><button data-back>← All cards</button><span>${i + 1} of ${this.cards.length}</span></div>
      <article class="card"><span class="source">${esc(c.group)} · ${esc(c.source)}</span><h1 tabindex="-1">${esc(c.title)}</h1>
      <div class="question"><span>Exam-style question</span><p>${esc(c.question)}</p></div>
      <nav class="steps" aria-label="Card steps">${steps.map(([id, t]) => `<button data-step="${id}" ${this.step === id ? 'aria-current="step" class="active"' : ''}>${t}</button>`).join('')}</nav>
      <div class="step-body">${body}</div></article>
      <div class="pager">${prev ? `<button data-open="${esc(prev.id)}">← ${esc(prev.title)}</button>` : '<span></span>'}${next ? `<button data-open="${esc(next.id)}">${esc(next.title)} →</button>` : '<button data-back>Back to all cards</button>'}</div>`;
  }

  learn(c) {
    const table = c.table ? `<div class="table-wrap"><table class="compare"><thead><tr>${c.table.headers.map(h => `<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${c.table.rows.map(r => `<tr>${r.map((v, j) => (j ? `<td>${esc(v)}</td>` : `<th scope="row">${esc(v)}</th>`)).join('')}</tr>`).join('')}</tbody></table></div>` : '';
    return `${c.simulator ? `<div data-sim-host="${esc(c.simulator)}"></div>` : ''}${table}
      <div class="chain-head"><h2>${c.simulator ? 'The chain to write' : 'Cause → effect'}</h2><button data-walk>▶ Walk through it</button></div>${chainHTML(c.chain)}
      <h2>Full-mark answer</h2><ol class="answer">${c.answer.map(a => `<li>${esc(a)}</li>`).join('')}</ol>
      <p class="trap"><b>Where marks are lost:</b> ${esc(c.trap)}</p><button class="primary" data-step="check">Next: check one link →</button>`;
  }

  check(c) {
    const k = c.check, pick = this.pick;
    return `<p class="hint">The answer is hidden. Choose the missing link.</p><fieldset class="options"><legend>${esc(k.prompt)}</legend>${this.order(c).map(o => {
      const st = pick === null ? '' : o === k.correct ? 'right' : o === pick ? 'wrong' : '';
      return `<button data-pick="${o}" class="${st}" ${pick !== null ? 'disabled' : ''}>${esc(k.options[o])}</button>`;
    }).join('')}</fieldset>${pick === null ? '' : `<div class="feedback ${pick === k.correct ? 'right' : 'wrong'}" role="status"><b>${pick === k.correct ? 'Correct.' : 'Not quite.'}</b> ${esc(k.why)}</div><button class="primary" data-step="write">Next: write it from memory →</button>`}`;
  }

  write(c) {
    const n = c.answer.length, k = Object.values(this.got).filter(Boolean).length;
    if (!this.revealed) return `<div class="write"><p><b>Close everything.</b> On paper or out loud, answer the exam-style question in full. Aim for ${n} points; draw the chain if it helps.</p><button class="primary" data-reveal>I've written it — show the points</button></div>`;
    return `<p class="hint">Tap each point your written answer actually contained. Be strict.</p><div class="ticks">${c.answer.map((a, j) => `<button data-tick="${j}" aria-pressed="${!!this.got[j]}" class="${this.got[j] ? 'on' : ''}"><span class="box">${this.got[j] ? '✓' : ''}</span>${esc(a)}</button>`).join('')}</div>
      <p class="score">${k} of ${n} points</p>${k < n ? '<p class="hint">Copy the missed points onto your paper now, then redo this card later.</p>' : ''}<button class="primary" data-finish>Save and go to the next card →</button>`;
  }

  walk() {
    clearInterval(this.walkTimer);
    const chain = this.root.querySelector('.step-body > .chain'); if (!chain) return;
    const items = [...chain.querySelectorAll('.node,.edge')]; items.forEach(x => x.classList.remove('lit'));
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) { items.forEach(x => x.classList.add('lit')); return; }
    chain.classList.add('walking'); let i = 0;
    this.walkTimer = setInterval(() => { if (i >= items.length) { clearInterval(this.walkTimer); chain.classList.remove('walking'); return; } items[i++].classList.add('lit'); }, 650);
  }

  open(id) {
    Object.assign(this, { card: id, step: 'learn', pick: null, revealed: false, got: {} });
    if (!this.record(id).opened) this.save(id, { opened: true }, 'card-open');
    this.render('h1'); window.scrollTo(0, 0);
  }

  click(e) {
    const b = e.target.closest('button'); if (!b || b.closest('.sim')) return;
    const d = b.dataset, c = this.card && this.cards.find(x => x.id === this.card);
    if (d.open) return this.open(d.open);
    if ('back' in d) { this.card = null; this.render('h1'); window.scrollTo(0, 0); return; }
    if (!c) return;
    if (d.step) { this.step = d.step; this.pick = null; this.revealed = false; this.got = {}; this.render('.step-body button'); return; }
    if ('walk' in d) return this.walk();
    if (d.pick !== undefined && this.pick === null) { this.pick = +d.pick; const ok = this.pick === c.check.correct; this.save(c.id, { checked: true, checkCorrect: ok }, 'card-check', { correct: ok }); this.render('.feedback'); return; }
    if ('reveal' in d) { this.revealed = true; this.render('.ticks button'); return; }
    if (d.tick !== undefined) { this.got[+d.tick] = !this.got[+d.tick]; this.render(`[data-tick="${d.tick}"]`); return; }
    if ('finish' in d) {
      const got = Object.values(this.got).filter(Boolean).length, of = c.answer.length, missed = c.answer.map((_, j) => j).filter(j => !this.got[j]);
      this.save(c.id, { written: true, got, of, missed }, 'card-written', { got, of });
      const i = this.cards.findIndex(x => x.id === c.id);
      if (this.cards[i + 1]) this.open(this.cards[i + 1].id); else { this.card = null; this.render('h1'); }
    }
  }
}
