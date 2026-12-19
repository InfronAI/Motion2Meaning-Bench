import { load, media } from './source.js';

const models = { qwen: 'Qwen3-VL 2B', smol: 'SmolVLM 500M', intern: 'InternVL 3.5 1B' };
const conditions = {
  board: 'Tool image · original submission',
  'board-json': 'Tool image · constraints',
  'blank-json': 'Blank image · constraint',
  'board-text': 'Tool image · Answer only content',
  native: 'Original clip · Original submission',
  'video-json': 'Original · constraints',
  'middle-json': 'Single-frame repetition · Constraint',
  'shuffle-json': 'Jumbled Puzzle · Constraints',
};
const modes = { lip: 'Lip reading', write: 'Writing', sign: 'Sign language' };
const views = { board: 'Original tool image', blank: 'White image', middle: 'Repeat middle frame', shuffle: 'Jumbled puzzle' };
const route = (suite, name) => '#/data/probes?suite=' + suite.id.slice(0, 12) + (name ? '&clip=' + name : '');

function choiceTable(choice) {
  if (!choice) return '';
  const rows = Object.entries(choice).flatMap(([key, group]) =>
    Object.entries(group.by_mode).map(([mode, x]) =>
      `<tr><th scope="row">${views[key]}</th><td>${modes[mode]}</td>
        <td>${x.stable} / ${x.clips}</td><td>${x.strict_clips} / ${x.clips}</td>
        <td>${x.strict_pairs} / ${x.pairs}</td><td>${x.matched}</td><td>${x.reversed}</td><td>${x.tied}</td></tr>`));
  return `<details class="probe-choice"><summary>Can you tell the difference between the two candidates? · Qwen3-VL 2B</summary>
    <p>Two answers from the same pair provided in options, each video segment queried twice, order swapped A and B Position. Same content counts as stable. Both segments and both orders must be correct to count as strict matching..</p>
    <div class="table-scroll"><table><thead><tr><th>Image</th><th>Expression</th><th>Stability alignment</th><th>Both sequences are correct</th><th>Strictly paired</th><th>Matched pair</th><th>Anti-matching</th><th>Tie</th></tr></thead>
    <tbody>${rows.join('')}</tbody></table></div>
    <p class="tiny">Relative pairing compares only the difference in initial scores between correct and incorrect candidates. A positive sum of differences across two video segments and two orders is recorded as a correct pairing; a negative sum is recorded as an incorrect pairing. Small score differences can alter pairing outcomes. The white image is used for checking fixed preferences.</p></details>`;
}

function choiceDetail(choice, name, text) {
  if (!choice) return '';
  const rows = Object.entries(choice).flatMap(([key, group]) => {
    const t = group.trials[name];
    if (!t) return [];
    const answer = x => `A ${text(x.choices[0])} B ${text(x.choices[1])} → ${x.logits[0] === x.logits[1] ? 'Split equally' : text(x.raw)}`;
    return [`<tr><th scope="row">${views[key]}</th>${t.calls.map(x => '<td>' + answer(x) + '</td>').join('')}
      <td>${t.strict ? 'Both sequences are correct' : t.stable ? 'Both sequences wrong' : 'Unstable preferences'}</td><td>${t.correct_margin.toFixed(3)}</td></tr>`];
  });
  return `<h3>Two choices · Qwen3-VL 2B</h3>
    <div class="table-scroll"><table><thead><tr><th>Image</th><th>First time</th><th>After swapping options</th><th>Determine</th><th>Mean score difference</th></tr></thead>
    <tbody>${rows.join('')}</tbody></table></div>
    <p class="tiny">Difference takes the absolute difference of the first two letter scores before normalization, averaged by option order. Positive indicates average preference for correct content.</p>`;
}

function attachPreview(el, layout) {
  const image = el.querySelector('img'), canvas = el.querySelector('canvas');
  const selector = el.querySelector('#probe-view');
  const draw = () => {
    if (!image.naturalWidth) return;
    const c = selector.value;
    image.hidden = c !== 'board';
    canvas.hidden = c === 'board';
    if (canvas.hidden) return;
    const [w, h] = layout.tile, columns = layout.columns;
    canvas.width = columns * (w + layout.gutter) - layout.gutter;
    canvas.height = columns * (h + layout.gutter) - layout.gutter;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    if (c === 'blank') return;
    const x = i => (i % columns) * (w + layout.gutter);
    const y = i => Math.floor(i / columns) * (h + layout.gutter);
    layout[c].forEach((i, j) => ctx.drawImage(image, x(i), y(i), w, h, x(j), y(j), w, h));
  };
  image.onload = selector.onchange = draw;
  draw();
}

export async function evidence(main, data, params, { text, icon, taskLink, sortTask, splitName }) {
  const suites = data.suites.filter(s => data.probes?.includes(s.id))
    .sort((a,b) => b.split.localeCompare(a.split) || b.profile.localeCompare(a.profile));
  const suite = suites.find(s => s.id.slice(0,12) === params.get('suite')) || suites[0];
  const back = `<div class="actions">${data.transfer ? '<a class="button" href="#/data/transfer">Same word, different person</a>' : ''}<a class="button" href="#/data">Data overview</a></div>`;
  if (!suite) {
    main.innerHTML = '<div class="notice">No three-way diagnosis records found in current directory.' + back + '</div>';
    return;
  }
  document.title = 'Triplet diagnosis · Motion2Meaning';
  const tasks = data.tasks.filter(t => t.suite === suite.id).sort(sortTask);
  const container = document.createElement('div');
  container.className = 'board probe-page';
  main.replaceChildren(container);
  container.innerHTML = '<div class="loading">Verify experiment log…</div>';
  let panel;
  try {
    panel = await load('/api/probes/' + suite.id);
  } catch {
    container.innerHTML = '<div class="notice warn">Diagnosis record cannot be read. Please check the experiment file and split..' + back + '</div>';
    return;
  }
  if (!container.isConnected) return;
  const all = [];
  for (const model of Object.keys(models)) {
    for (const c of Object.keys(conditions)) {
      const result = panel.models[model]?.[c];
      if (result) all.push({model, c, result});
    }
  }
  const count = (x, key) => x ? x[key] + ' / ' + x.n : '—';
  const row = ({ model, c, result }) => {
    const d = result.by_mode, t = result.crossed?.three_way, list = Object.values(d);
    const total = key => list.reduce((acc, m) => acc + m[key], 0);
    return `<tr class="${c === 'board-json' ? 'probe-main' : ''}">
      <th scope="row">${models[model]}</th><td>${conditions[c]}</td>
      <td>${total('valid')} / ${total('n')}</td>
      ${Object.keys(modes).map(m => '<td>' + count(d[m], 'exact') + '</td>').join('')}
      <td>${total('exact_pairs')} / ${total('pairs')}</td><td>${count(t, 'valid')}</td><td>${count(t, 'exact')}</td></tr>`;
  };
  container.innerHTML = `
    <div class="page-title"><div><h1>Triplet diagnosis</h1><p class="minor">Independent diagnosis experiment · new results not included Harbor Ranking</p></div>${back}</div>
    <nav class="probe-tabs" aria-label="Development split">${suites.map(s => `<a href="${route(s)}" class="button ${s === suite ? 'primary' : ''}">${text(s.title)} · ${splitName(s.split)}</a>`).join('')}</nav>
    <section class="panel probe-panel">
      <h2>How output format and visual input affect performance</h2>
      <p class="minor">Same-tool plots and answer constraints for all models under green behavior. Lip and sign language use 16-frame puzzles; writing uses recovered trajectory maps. Varying tokenization and image processing across models.</p>
      <div class="table-scroll"><table>
        <thead><tr><th>Model</th><th>Input and output</th><th>Parseable</th><th>Lip shape correct</th><th>Written correctly</th><th>Correct sign language</th><th>A/B All correct</th><th>Three valid ones</th><th>All three correct</th></tr></thead>
        <tbody>${all.map(row).join('')}</tbody>
      </table></div>
      <p class="tiny">Original submission from existing snapshot. Constraints allow only characters from the vocabulary or 1 to 4 digits, and transcription must match facts exactly. Response content matches pure text only. Single frame and out-of-order evaluate only lip and sign; missing third stream, relevant items indicated by dash.</p>
      ${suite.profile === 'digits-v1' ? '<p class="notice">Multiple digits composed of individual digit segments. In a cross-question lookup of original digit clips, frame-by-frame brightness alone recovers the full lip and sign sequence concatenation order. This alignment does not identify digit semantics..</p>' : ''}
      ${choiceTable(panel.choice)}
    </section>
    <section class="panel probe-panel">
      <div class="section-title"><h2>${icon('scan-text')} Item-by-item verification</h2><select aria-label="Choose message and expression" id="probe-clip">
        ${tasks.map(t => `<option value="${t.name}">${text(t.text)} · ${modes[t.mode]} · ${text(t.pair)} ${t.side}</option>`).join('')}
      </select></div>
      <div id="probe-trial"></div>
    </section>`;
  const pick = container.querySelector('#probe-clip');
  function show(t) {
    pick.value = t.name;
    const related = tasks.filter(o => o.pair === t.pair && o.take === t.take && o.name !== t.name
      && (o.side === t.side || o.mode === t.mode));
    const options = Object.entries(views).filter(([c]) => t.mode !== 'write' || ['blank', 'board'].includes(c));
    const reply = ({ model, c, result }) => {
      const item = result.trials[t.name];
      if (!item) return '';
      const outcome = item.exact ? 'Correct' : item.valid ? 'Wrong answer' : 'Cannot parse';
      return `<tr><th scope="row">${models[model]}</th><td>${conditions[c]}</td><td>${outcome}</td>
        <td>${item.visual_tokens}</td><td><pre>${text(item.raw || ' (Empty submission)')}</pre></td></tr>`;
    };
    container.querySelector('#probe-trial').innerHTML = `
      <div class="probe-links">${related.map(o => `<button type="button" data-probe="${o.name}">${o.side === t.side ? 'Same content · ' + modes[o.mode] : 'Reference answer · ' + text(o.text)}</button>`).join('')}</div>
      <div class="probe-media">
        <figure><video controls playsinline muted preload="metadata" src="${media('/media/' + t.name)}"></video><figcaption>Original clip · ${modes[t.mode]}</figcaption></figure>
        <figure><img src="${media('/api/input/' + panel.inputs[t.name])}" alt="This question’s tool diagram"><canvas hidden aria-label="This question’s reference preview"></canvas><figcaption>
          <label>Switch input <select id="probe-view">${options.map(([c, label]) => `<option value="${c}">${label}</option>`).join('')}</select></label>
        </figcaption></figure>
      </div>
      <p>Reference answer <b>${text(t.text)}</b> <a href="${taskLink(t)}">View problem statement and source ${icon('arrow-up-right')}</a></p>
      <div class="table-scroll"><table><thead><tr><th>Model</th><th>Input and output</th><th>Determine</th><th>Visual token</th><th>Original response</th></tr></thead>
        <tbody>${all.map(reply).join('')}</tbody></table></div>${choiceDetail(panel.choice, t.name, text)}`;
    attachPreview(container.querySelector('#probe-trial'), panel.layout);
    for (const button of container.querySelectorAll('[data-probe]')) {
      button.onclick = () => {
        pick.value = button.dataset.probe;
        pick.onchange();
        pick.focus({ preventScroll: true });
      };
    }
  }
  pick.onchange = () => {
    const task = tasks.find(t => t.name === pick.value);
    show(task);
    history.replaceState(null, '', route(suite, task.name));
  };
  show(tasks.find(t => t.name === params.get('clip')) || tasks[0]);
}
