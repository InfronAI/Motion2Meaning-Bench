import { load } from './source.js';

export const pick = (params, key, choices) => choices.includes(params.get(key)) ? params.get(key) : choices[0];
export const concise = (n) => String(Number(n.toFixed(3)));
export const delta = (x) => (x > 0 ? '+' : '') + concise(x);
export const menu = (values) => Object.fromEntries(values.map((v) => [v, v]));
export const hit = (right, label) => `<span class="xfer-result ${right ? 'good' : 'miss'}">${label}</span>`;
export function strip(metrics) {
  return `<section class="panel xfer-metrics" aria-label="Overall results">${metrics.map(([label, n, total]) =>
    `<div><small>${label}</small><div><b>${concise(n)} / ${total}</b><span>${(100 * n / total).toFixed(1)}%</span></div>
      <progress aria-label="${label}" value="${n}" max="${total}"></progress></div>`).join('')}</section>`;
}

// Both collections are supplementary to the benchmark. Only canonical, validated
// selections reach page markup. Deep links work in a single offline HTML as well.
export function openLab(main, params, helpers, route, title, choose, draw) {
  const { text, icon, canonicalRoute } = helpers;
  document.title = title + ' · Motion2Meaning';
  const root = document.createElement('div');
  root.className = 'board xfer study ' + route;
  main.replaceChildren(root);
  root.innerHTML = '<div class="loading">Verifying input and results individually…</div>';
  const controller = new AbortController();
  const opts = { signal: controller.signal };
  let data, stop;
  const back = '<a class="button" href="#/data">Data</a>';
  function render() {
    const model = choose(data, params);
    const { state } = model;
    params = new URLSearchParams(state);
    canonicalRoute('#/data/' + route + '?' + params);
    const select = (key, label, entries) => `<label class="xfer-select"><span>${label}</span>
      <span class="select"><select data-choice="${key}" aria-label="${label}">
      ${Object.entries(entries).map(([id, name]) => `<option value="${text(id)}" ${id === state[key] ? 'selected' : ''}>${text(name)}</option>`).join('')}
      </select>${icon('chevron-down')}</span></label>`;
    stop?.();
    const { body, attach } = draw(model, { select, text, icon });
    root.innerHTML = `<div class="page-title">
      <div><h1>${title}</h1><span class="tag neutral">Supplementary experiment · Not ranked</span></div>
      <div class="actions">${back}</div></div>${body}`;
    stop = attach?.(root);
  }
  function update(target) {
    const key = target.dataset.choice;
    params.set(key, target.value);
    const top = target.hasAttribute('data-top');
    render();
    const options = Array.from(root.querySelectorAll('[data-choice]'));
    const focus = options.find((el) => el.dataset.choice === key &&
      el.tagName === target.tagName && el.value === target.value) ||
      options.find((el) => el.dataset.choice === key);
    focus?.focus({ preventScroll: true });
    if (top) root.scrollIntoView({ block: 'start' });
  }
  root.addEventListener('change', (e) => {
    if (e.target.matches('select[data-choice]')) update(e.target);
  }, opts);
  root.addEventListener('click', (e) => {
    const button = e.target.closest('button[data-choice]');
    if (button) update(button);
  }, opts);
  load('/api/' + route, opts).then((result) => {
    if (!root.isConnected || controller.signal.aborted) return;
    data = result;
    render();
  }).catch(() => {
    if (!controller.signal.aborted) {
      root.innerHTML = '<div class="notice warn" role="alert">Experimental materials or records not verified.' + back + '</div>';
    }
  });
  return () => { controller.abort(); stop?.(); };
}
