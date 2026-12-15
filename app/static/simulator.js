// Generic causal simulator.
// A spec declares inputs, variables decided by ordered rules, causal "arms" (chains whose steps depend
// on state) and animation phases. An optional SVG scene reacts through data-var / data-value attributes.
import { esc, chainHTML } from './ui.js';

export function matches(when = {}, state) {
  return Object.entries(when).every(([k, v]) => (Array.isArray(v) ? v.includes(state[k]) : state[k] === v));
}

// Evaluate every variable in declaration order; later rules may depend on earlier variables.
export function evaluate(spec, inputs) {
  const state = { ...inputs }, detail = {};
  for (const v of spec.variables) {
    const rule = v.rules.find(r => matches(r.when, state));
    if (!rule) throw new Error(`No rule decides "${v.id}" for ${JSON.stringify(state)}`);
    state[v.id] = rule.key;
    detail[v.id] = rule;
  }
  return { state, detail };
}

export function armsFor(spec, state) {
  return (spec.arms || []).map(a => ({ label: a.label, steps: (a.rules.find(r => matches(r.when, state)) || { steps: [] }).steps }));
}

const reduced = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
const outputVar = spec => spec.variables.find(v => v.output);

export class Simulator {
  constructor(root, spec, { contentBase = '/content', onPredict } = {}) {
    Object.assign(this, { root, spec, contentBase, onPredict, timers: [], test: false, awaiting: false, guess: null });
    this.inputs = Object.fromEntries(spec.inputs.map(i => [i.id, i.default ?? i.values[0].key]));
  }

  async mount() {
    const s = this.spec;
    this.root.innerHTML = `<section class="sim" aria-label="${esc(s.title)} simulator">
      <div class="sim-controls">${s.inputs.map(i => `<div class="sim-toggle" role="group" aria-label="${esc(i.label)}"><span>${esc(i.label)}</span>${i.values
        .map(v => `<button type="button" data-input="${esc(i.id)}" data-value="${esc(v.key)}">${esc(v.label)}</button>`).join('')}</div>`).join('')}
        <button type="button" class="sim-test" data-sim-test>Test me: predict first</button></div>
      <div class="sim-scene" aria-hidden="true"></div><p class="sim-desc" aria-live="polite"></p>
      <div class="sim-predict" hidden></div><div class="sim-readout"></div></section>`;
    if (s.scene?.svg) {
      const res = await fetch(`${this.contentBase}/${s.scene.svg}`, { credentials: 'same-origin' });
      if (res.ok) this.root.querySelector('.sim-scene').innerHTML = await res.text();
      if (s.scene.css && !document.querySelector(`link[data-scene="${s.id}"]`)) {
        const link = Object.assign(document.createElement('link'), { rel: 'stylesheet', href: `${this.contentBase}/${s.scene.css}` });
        link.dataset.scene = s.id; document.head.append(link);
      }
    }
    this.root.addEventListener('click', e => this.click(e));
    this.refresh(false);
  }

  dispose() { this.timers.forEach(clearTimeout); this.timers = []; }

  click(e) {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.input) { this.inputs[b.dataset.input] = b.dataset.value; this.guess = null; this.awaiting = this.test; this.refresh(true); }
    else if ('simTest' in b.dataset) { this.test = !this.test; this.guess = null; this.awaiting = this.test; this.refresh(false); }
    else if (b.dataset.guess) {
      this.guess = b.dataset.guess; this.awaiting = false;
      const { state } = evaluate(this.spec, this.inputs), out = outputVar(this.spec);
      this.onPredict?.({ inputs: { ...this.inputs }, guess: this.guess, correct: this.guess === state[out.id] });
      this.refresh(true);
    }
  }

  refresh(animate) {
    const spec = this.spec, { state, detail } = evaluate(spec, this.inputs), out = outputVar(spec);
    this.root.querySelectorAll('[data-input]').forEach(b => { const on = this.inputs[b.dataset.input] === b.dataset.value; b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on)); });
    const t = this.root.querySelector('[data-sim-test]'); t.classList.toggle('on', this.test); t.textContent = this.test ? 'Test mode on: predict first' : 'Test me: predict first';
    const scene = this.root.querySelector('.sim-scene'), pred = this.root.querySelector('.sim-predict'), read = this.root.querySelector('.sim-readout');
    scene.classList.toggle('hiding', this.awaiting); pred.hidden = !this.awaiting; read.hidden = this.awaiting;
    const summary = spec.inputs.map(i => `${i.label}: ${i.values.find(v => v.key === this.inputs[i.id]).label}`).join(', ');
    if (this.awaiting) {
      const choices = [...new Map(out.rules.map(r => [r.key, r.label])).entries()];
      pred.innerHTML = `<p><b>Predict first</b> (${esc(summary)}). ${esc(out.label)}?</p>${choices.map(([k, l]) => `<button type="button" data-guess="${esc(k)}">${esc(l)}</button>`).join('')}`;
      return;
    }
    const verdict = this.guess ? `<p class="feedback ${this.guess === state[out.id] ? 'right' : 'wrong'}" role="status"><b>${this.guess === state[out.id] ? 'Correct.' : 'Not quite.'}</b> ${esc(out.label)}: ${esc(detail[out.id].label)}.</p>` : '';
    read.innerHTML = `${verdict}<div class="sim-layout"><table class="sim-state"><caption>State right now</caption><tbody>${spec.inputs.map(i => `<tr><th scope="row">${esc(i.label)}</th><td>${esc(i.values.find(v => v.key === this.inputs[i.id]).label)}</td></tr>`).join('')}${spec.variables.map(v => `<tr class="${v.output ? 'sim-out' : ''}"><th scope="row">${esc(v.label)}</th><td>${esc(detail[v.id].label)}${v.note ? `<small>${esc(v.note)}</small>` : ''}</td></tr>`).join('')}</tbody></table>
      <div class="sim-arms">${chainHTML(armsFor(spec, state))}</div></div>`;
    this.root.querySelector('.sim-desc').textContent = `${summary}. ${spec.variables.map(v => `${v.label}: ${detail[v.id].label}`).join('; ')}.`;
    this.play(state, detail, animate && !reduced());
  }

  // Apply state to the scene phase by phase, lighting the matching arm steps in step.
  play(state, detail, animate) {
    this.dispose();
    const scene = this.root.querySelector('.sim-scene'), phases = this.spec.phases || [Object.keys(state)];
    const rows = [...this.root.querySelectorAll('.sim-arms .chain-row')].map(r => [...r.querySelectorAll('.node,.edge')]);
    const apply = ids => ids.forEach(id => {
      scene.querySelectorAll(`[data-var="${id}"]`).forEach(el => { el.dataset.value = state[id]; });
      const level = detail[id]?.level;
      if (level !== undefined) scene.querySelectorAll(`[data-level="${id}"]`).forEach(el => { el.style.transform = `scaleX(${Math.max(0.03, level)})`; });
    });
    if (!animate) { phases.forEach(apply); rows.flat().forEach(n => n.classList.add('lit')); return; }
    const chain = this.root.querySelector('.sim-arms .chain'); chain?.classList.add('walking');
    phases.forEach((ids, i) => this.timers.push(setTimeout(() => {
      apply(ids);
      rows.forEach(r => [r[i * 2 - 2], r[i * 2 - 1]].forEach(n => n?.classList.add('lit')));
    }, i * 750)));
    this.timers.push(setTimeout(() => { rows.flat().forEach(n => n.classList.add('lit')); chain?.classList.remove('walking'); }, phases.length * 750 + 200));
  }
}
