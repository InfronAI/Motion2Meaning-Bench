import { load } from './source.js';
import { attachMonitor, monitorMarkup } from './sync.js';

const modalities = { lip: 'Lip reading', write: 'Pen shaft', sign: 'Chinese National Sign Language' };
const modes = Object.keys(modalities);
const groups = {
  balanced: 'New personnel revalidation', conditions: 'Change conditions', sensitivity: 'Remove goose and donkey', initial: 'First round test',
};
const originalLabels = { lip: 'Normal speech', write: 'Uniform sampling', sign: 'Positive sign language' };
const changedLabels = { lip: 'Whisper', write: 'Variable pen', sign: 'Lateral sign language' };
const methods = {
  specialized: 'Split handling',
  arc_only: 'Afterwards · only change pen',
  mixed: 'Post-hoc · dual-condition co-training',
  routed: 'Post-hoc · separate known conditions during training',
  extended_temporal: 'Expand training · Time pyramid',
  extended_pooled: 'Expand training · unstructured motion',
  specialized_shuffle: 'Split handling · shuffled',
  temporal: 'Time pyramid',
  pooled: 'Disordered motion',
  shuffle: 'Time Pyramid · Random Order',
  middle: 'Mid-frame repetition',
  duration: 'Only frame count',
};
const descriptions = {
  balanced: '5 1 speaker, 2 pen changes, 5 signers. Each covers the same 16 words.',
  conditions: 'Revalidate with new personnel in pairwise matching. Fix word, signer, and model; change to whisper, variable pen, and lateral sign language. Scores under five items after change:.',
  sensitivity: '6 Speaker, 2 pen changes, 5 signers. All removed conflicting pairs, retained 14 characters. 16-class scoring unchanged.',
  initial: '2 Speaker, 2 pen changes, 3 signers. 16 characters appear in both training and test splits, expressed by speaker split isolation.',
};
const unique = (items) => [...new Set(items)];
const hitText = (v) => v.exact + ' / ' + v.n;
const pct = (v) => (100 * v.exact / v.n).toFixed(1) + '%';

export function transferCases(items, group) {
  if (group === 'initial') return items.filter((t) => t.split === 'test');
  if (group === 'conditions') return items.filter((t) => t.split === group);
  return items.filter((t) => t.split === 'replication' &&
    (group === 'sensitivity' ? t.pair !== 'w03' : t.actor !== 'Fwml'));
}

export function transferSelection(data, params) {
  const pick = (key, choices) => choices.includes(params.get(key)) ? params.get(key) : choices[0];
  const group = pick('group', Object.keys(groups));
  const scope = pick('scope', ['full', 'options']);
  const table = data.groups[group].results[scope];
  const options = Object.keys(methods).filter((key) => key in table);
  const method = pick('method', options);
  const clips = transferCases(data.clips, group);
  const choices = unique(clips.map((t) => t.pair)).sort();
  const pair = pick('pair', choices);
  const actors = {}, active = {};
  for (const m of modes) {
    actors[m] = unique(clips.filter((t) => t.mode === m).map((t) => t.actor));
    active[m] = pick(m, actors[m]);
  }
  const current = clips.filter((t) => active[t.mode] === t.actor);
  let items = current.filter((t) => t.pair === pair)
    .sort((a, b) => a.side.localeCompare(b.side) || modes.indexOf(a.mode) - modes.indexOf(b.mode));
  const view = group === 'conditions' ? pick('view', ['pair', 'A', 'B']) : 'pair';
  if (view !== 'pair') {
    const changed = items.filter((r) => r.side === view);
    const originals = changed.map((r) => {
      const old = data.clips.find((v) => v.sha256 === r.original);
      if (old?.split !== 'replication' || ['side', 'pair', 'mode', 'actor', 'text'].some((k) => old[k] !== r[k])) {
        throw Error('Unmatched observation');
      }
      return old;
    });
    items = [...originals, ...changed];
  }
  const pairs = choices.map((id) => {
    const members = current.filter((t) => t.pair === id);
    const sides = ['A', 'B'].map((side) => {
      const views = members.filter((t) => t.side === side);
      if (views.length !== modes.length || !modes.every((m) => views.some((v) => v.mode === m)) ||
          new Set(views.map((v) => v.text)).size !== 1) throw Error('Incomplete group');
      return { word: views[0].text, hits: views.filter((v) => v.answers[method][scope] === v.text).length };
    });
    return { id, sides };
  });
  return {
    table, options, actors, pairs, items, state: { group, scope, method, pair, ...active, view },
    three: pairs.flatMap((p) => p.sides).filter((s) => s.hits === 3).length,
    six: pairs.filter((p) => p.sides.every((s) => s.hits === 3)).length,
  };
}

function changePanel(change, totals) {
  if (!change) return '';
  const rows = modes.map((m) => {
    const row = change.by_mode[m];
    return `<tr><th scope="row">${originalLabels[m]} → ${changedLabels[m]}</th>
      <td>${row.both} / ${row.n}</td><td>${row.lost}</td><td>${row.gained}</td>
      <td>${row.same_wrong}</td><td>${row.paired} / ${row.pairs}</td></tr>`;
  }).join('');
  const { both, original, changed } = change.joint;
  return `<section class="panel xfer-table">
    <div class="section-title"><h2>Which judgments are retained?</h2></div>
    <div class="table-scroll"><table><thead><tr><th>Original → New condition</th><th>All correct</th>
      <th>Correct to incorrect</th><th>Incorrect to correct</th><th>Same wrong answer</th><th>Both trials correct pair</th>
      </tr></thead><tbody>${rows}</tbody></table></div>
    <p>All three paths correct ${original.three} Becomes ${changed.three}, Both attempts correct
      <strong>${both.three} / ${totals.three.n}</strong>.A, B All six correct ${original.six} Becomes ${changed.six},
      Passed twice <strong>${both.six} / ${totals.six.n}</strong>.Same error only includes two judgments of the same erroneous word given.</p>
    </section>`;
}

export function transferPage(main, params, { text, icon, canonicalRoute }) {
  document.title = 'Same word, different person · Motion2Meaning';
  const root = document.createElement('div');
  root.className = 'board xfer';
  main.replaceChildren(root);
  root.innerHTML = '<div class="loading">Verifying video and classification results…</div>';
  const controller = new AbortController();
  const opts = { signal: controller.signal };
  let stop, study, state;
  const back = '<a class="button" href="#/data">Data</a>';
  const select = (key, label, choices) => `<label class="xfer-select"><span>${label}</span>
    <span class="select"><select data-xfer="${key}" aria-label="${label}">
    ${Object.entries(choices).map(([value, desc]) =>
      `<option value="${text(value)}" ${value === state[key] ? 'selected' : ''}>${text(desc)}</option>`
    ).join('')}</select>${icon('chevron-down')}</span></label>`;
  function render() {
    const { table, options, actors, items, pairs, three, six, state: selected } = transferSelection(study, params);
    state = selected;
    params = new URLSearchParams(state);
    canonicalRoute('#/data/transfer?' + params);
    const { group, scope, method } = state;
    const totals = table[method];
    const adapted = ['arc_only', 'mixed', 'routed'].includes(method);
    const metrics = [...modes.map((m) => [modalities[m], totals.by_mode[m]]),
      ['All three correct', totals.three], ['All six correct', totals.six]];
    const metric = ([name, value]) => `<div><small>${name}</small>
      <div><b>${hitText(value)}</b> <span>${pct(value)}</span></div>
      <progress aria-label="${name}" value="${value.exact}" max="${value.n}"></progress></div>`;
    const caption = (item) => {
      const answer = item.answers[method][scope];
      const hit = answer === item.text;
      const names = group !== 'conditions' ? modalities :
        item.split === 'conditions' ? changedLabels : originalLabels;
      return `<small>${item.side} · ${names[item.mode]}</small><strong>${text(item.text)}</strong>
        <span class="xfer-result ${hit ? 'good' : 'miss'}">${hit ? 'Hit' : answer ? 'Prediction ' + text(answer) : 'Split equally'}</span>`;
    };
    const selectors = modes.map((m, i) => select(m, ['Speaker', 'Pen shaft change', 'Signer'][i],
      Object.fromEntries(actors[m].map((a) => [a, a])))).join('');
    const pairTabs = pairs.map((p) =>
      `<button data-pair="${text(p.id)}" aria-pressed="${p.id === state.pair}">
      ${p.sides.map((s) => `<span>${text(s.word)} <small>${s.hits}/3</small></span>`).join('')}</button>`).join('');
    const comparison = options.map((id) => {
      const row = table[id];
      return `<tr ${method === id ? 'class="current"' : ''}><th scope="row"><button data-method="${id}"
        aria-pressed="${method === id}">${methods[id]}</button></th>
        ${modes.map((m) => `<td>${hitText(row.by_mode[m])}</td>`).join('')}
        <td>${hitText(row.three)}</td><td>${hitText(row.six)}</td></tr>`;
    }).join('');
    const n = study.groups[group].test;
    const words = pairs.find((p) => p.id === state.pair).sides;
    const views = group === 'conditions' ? select('view', 'Frame-by-frame alignment', {
      pair: 'New condition · A and B', A: words[0].word + ' · Original vs. New', B: words[1].word + ' · Original vs. New',
    }) : '';
    const actorRows = modes.flatMap((m) => Object.entries(totals.by_actor[m]).map(([id, value]) =>
      `<tr><th scope="row">${modalities[m]} · ${text(id)}</th><td>${hitText(value)}</td>
       <td>${value.exact_pairs} / ${value.pairs}</td><td>${value.ties}</td></tr>`)).join('');
    stop?.();
    root.innerHTML = `
      <div class="page-title">
        <div><h1>Same word, different person</h1><span class="tag neutral">Supervision diagnosis · not ranked</span></div>
        <div class="actions">${back}</div>
      </div>
      <div class="xfer-filter">
        ${select('group', 'Sample', groups)}
        ${select('method', 'Method', Object.fromEntries(options.map((m) => [m, methods[m]])))}
        ${select('scope', 'Candidates', { full: 'Fixed 16 words', options: 'One or two pair' })}
      </div>
      <div class="xfer-note">${n} A video clip. ${descriptions[group]}
        ${scope === 'options' ? '<b>Compare reference character with alternative character only at scoring time, with answer-enabled candidates provided.</b>' : 'A tie for the highest score earns no credit.'}
        ${adapted ? '<b>After reviewing conditional results, add pen-by-pen arc-length matching.' +
          (method === 'routed' ? 'Additional speech conditions or camera views provided.' :
            method === 'mixed' ? 'This combines two conditions during training, and provides no condition labels during inference..' : 'Lip and sign preserved from original model.') + '</b>' : ''}</div>
      <section class="panel xfer-metrics" aria-label="Overall results">${metrics.map(metric).join('')}</section>
      <div class="xfer-note">Per character ${totals.three.n / (pairs.length * 2)} Person-pen combinations. Joint score reuses the same video segment, independent content has only ${pairs.length} Yes. All six correct requires same combination A, B Both sides correctly answered all three paths. Each combination achieved full three-way accuracy. ${totals.three.range.join('–')} Character, six all correct ${totals.six.range.join('–')} pairs.</div>
      ${group === 'conditions' ? changePanel(study.changes[scope][method], totals) : ''}
      <section class="panel xfer-lab">
        <div class="xfer-filter"><h2>Pair accuracy</h2>${selectors}${views}
          <span class="xfer-total">${group === 'conditions' ? 'New condition' : 'Current combination'} · All three ${three} / ${pairs.length * 2} Six tasks ${six} / ${pairs.length}</span>
        </div>
        <div class="xfer-pairs" role="group" aria-label="Select correct content, display three hit counts per character">${pairTabs}</div>
        <div class="xfer-screen">${monitorMarkup(items, { icon, caption })}</div>
        <p class="tiny">Playing raw evaluation clips. Random order, mid-frame, and frame count only modify classifier input. Sign language is ordered images; playback speed does not reflect actual speed.${group === 'conditions' ? 'Whisper and spoken recordings captured at different times; hand gesture camera timestamps may differ.' : ''}</p>
      </section>
      <section class="panel xfer-table"><div class="section-title"><h2>The same video batch, various methods</h2></div>
        <div class="table-scroll"><table><thead><tr><th>Switch method</th><th>Lip reading</th><th>Pen shaft</th><th>Sign language</th><th>All three correct</th><th>All six correct</th></tr></thead>
        <tbody>${comparison}</tbody></table></div>
        <p>Original model uses 2 development samples per word per stream. Time pyramid employs segment-wise variations; unordered motion aggregates segment-level changes..
        ${group === 'initial' ? '' : 'Expand training and splitting using all initial data. Splitting processes lip positioning and temporal alignment for lip reading, matches pen shadow trajectories for writing, and retains unordered motion for sign language..'}
        ${options.includes('mixed') ? 'Post-hoc matching uses equal-length stroke traces. Co-training and separate training add whispered speech and side-hand signals to the first round. Separate training requires known conditions.' : ''}</p>
        <details><summary>By speaker and pen change</summary>
        <div class="table-scroll"><table><thead><tr><th>Source</th><th>Item</th><th>Paired</th><th>Tie</th></tr></thead>
        <tbody>${actorRows}</tbody></table></div></details>
      </section>
      <section class="xfer-credit"><h2>Materials and boundaries</h2>
      <p>All three modalities trained and tested on the same word list, with unchanged vocabulary across signers. Pen shaft geometry modified, speed variation altered by changing dwell time. One annotation for the tone of ”ge” conflicted with the lexicon and was excluded. Main analysis includes only complete lexicons. Remove ”ge／Lu” paired can be included in all re-examination personnel.</p>
      <p>Monosyllabic lip shapes by Jian Zhou Provided, drawn from <a href="https://zenodo.org/records/17424107">An Audio-Visual Whisper Database in Chinese</a>, Cropped to fixed frame and removed audio. Chinese National Sign Language by Siyuan Jing Provided, drawn from <a href="https://doi.org/10.6084/m9.figshare.27261843.v3">NationalCSL-DP v3</a>, Convert to video in order. Both follow <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> Signature. Writing according to Hanzi Writer Data 2.0.1 Pen shaft midline synthesis, see the accompanying project’s Wencheng Public License.</p></section>`;
    stop = attachMonitor(root.querySelector('.xfer-screen'), items, { speed: 1, relative: true, previewAt: 0.53 }, icon);
  }
  function update(key, value) {
    params.set(key, value);
    render();
  }
  root.addEventListener('change', (e) => {
    const key = e.target.dataset.xfer;
    if (!key) return;
    update(key, e.target.value);
    root.querySelector(`[data-xfer="${key}"]`).focus({ preventScroll: true });
  }, opts);
  root.addEventListener('click', (e) => {
    const target = e.target.closest('button');
    if (target?.dataset.pair) {
      update('pair', target.dataset.pair);
      root.querySelector('[data-pair][aria-pressed="true"]').focus({ preventScroll: true });
    }
    if (target?.dataset.method) {
      update('method', target.dataset.method);
      root.scrollIntoView({ block: 'start' });
    }
  }, opts);
  load('/api/transfer', opts).then((result) => {
    if (!root.isConnected || controller.signal.aborted) return;
    study = result;
    render();
  }).catch(() => {
    if (!controller.signal.aborted) root.innerHTML = '<div class="notice warn">Materials or records from personnel substitution experiment not verified.' + back + '</div>';
  });
  return () => { controller.abort(); stop?.(); };
}
