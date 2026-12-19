import { attachMonitor, monitorMarkup } from './sync.js';
import { concise, delta, hit, menu, openLab, pick, strip } from './lab.js';

const cohorts = { primary: 'Main Analysis · 10 Characters', drop_word: 'Sensitivity · 9 bytes' };
const modes = { lip: 'Lip reading', sign: 'Chinese National Sign Language', write: 'Pen shaft' };
const phases = { original: 'First round per-person held out', holdout: 'Additional verification' };
const liveModes = { lip: modes.lip, sign: modes.sign };
const scopes = { shared: 'Two paths, shared characters', all: 'All characters available', without_e: 'Remove the character ’e’ from the list of characters' };
const conditions = { lip: ['Normal speech', 'Whisper'], sign: ['Front', 'Left'], write: ['Uniform sampling', 'Local velocity change'] };
const methods = {
  original: 'Original', balanced: 'Balanced mix', duplicate: 'Original twice', combined: 'Full mix', changed: 'Changed only',
  arc: 'Pen shaft equidistant by arc length', count: 'Number of strokes only',
};
const steps = {
  full: '5 10 characters', score_nine: 'Scoring removes ”hun”', mask_one: 'Remove ”hun” from candidates”', fit_nine: 'Retrain 9 chars',
  swap_one: 'Replace a trainer', add_training: 'Add one more trainer', add_test: 'Also test person 6',
};

export function classify(axis, scores) {
  const active = scores.filter((v) => v !== null);
  if (!active.length) return 'No match';
  const best = Math.max(...active);
  return active.filter((v) => v === best).length === 1 ? axis[scores.indexOf(best)] : 'Tie';
}

export function wordSelection(data, params) {
  const study = pick(params, 'study', Object.keys(cohorts));
  const phase = pick(params, 'phase', data.holdout ? Object.keys(phases) : ['original']);
  const extra = phase === 'holdout';
  const subset = extra ? data.holdout : data;
  const mode = pick(params, 'mode', Object.keys(extra ? liveModes : modes));
  const later = extra && subset.report[study][mode];
  const scope = extra && pick(params, 'scope', Object.keys(scopes).filter((key) => later[key]));
  const group = extra ? {
    words: later[scope].words, [mode]: later[scope].methods, people: { [mode]: later.people },
  } : data.report[study];
  const actor = pick(params, 'actor', group.people[mode]);
  const omitted = extra ? pick(params, 'omitted', later.omissions) : actor;
  const options = Object.keys(group[mode]);
  const method = pick(params, 'method', options);
  const word = pick(params, 'word', group.words);
  const folds = subset.folds.filter((f) => f.study === study && f.mode === mode && f.held_out === omitted && f.method === method);
  const assignments = Object.fromEntries(folds.map((f, i) => [String(i), (i + 1) + ' · ' + f.changed_actors.join('、')]));
  const fold = pick(params, 'fold', Object.keys(assignments));
  const current = folds[Number(fold)];
  const lookup = new Map(subset.clips.filter((c) => c.actor === actor && c.mode === mode).map((c) => [c.sha256, c]));
  const trials = current.trials.filter((r) => !extra || lookup.has(r.sha256)).map(({ sha256, scores, fixed, shuffled }) => {
    const clip = lookup.get(sha256);
    if (!clip) throw Error('Unexpected held-out stimulus');
    const answer = classify(current.axis, scores);
    return { ...clip, answer, scores, fixed, shuffled, correct: answer === clip.text };
  });
  const byWord = group.words.map((w) => {
    const items = trials.filter((c) => c.text === w).sort((a, b) => Number(a.altered) - Number(b.altered));
    if (items.length !== 2 || items[0].altered || !items[1].altered) throw Error('Incomplete condition pair');
    return { w, items, hits: items.filter((c) => c.correct).length };
  });
  return {
    state: { phase, study, mode, actor, method, word, fold, ...(extra ? { scope, omitted } : {}) },
    current, options, assignments, group, byWord, later,
    training: data.report[study].people[mode].filter((a) => a !== omitted),
    items: byWord.find((r) => r.w === word).items, history: data.steps, control: data.control,
    overlap: extra ? subset.joint?.[study]?.[scope] : data.overlap?.[study],
  };
}

function comparison(group, mode, options, method, later) {
  const names = conditions[mode];
  return `<section class="panel xfer-table"><div class="section-title"><h2>Methods on ${later ? 'Another group of personnel' : 'All reserved splits'} Performance on the dataset</h2></div>
    <div class="table-scroll"><table><thead><tr><th>Switch method</th><th>${names[0]}</th><th>${names[1]}</th>
    <th>All correct</th><th>All wrong</th><th>Proportional change</th></tr></thead><tbody>${options.map((key) => {
      const result = group[mode][key];
      const difference = (result.both - group[mode][options[0]].both) * 100 / result.n;
      return `<tr class="${method === key ? 'current' : ''}">
      <th scope="row"><button data-choice="method" data-top value="${key}" aria-pressed="${method === key}">${methods[key]}</button></th>
      ${['original', 'changed', 'both', 'neither'].map((k) => `<td>${concise(result[k])} / ${result.n}</td>`).join('')}
      <td>${key === options[0] ? 'Benchmark' : delta(difference) + ' Percentage points'}</td></tr>`;
    }).join('')}</tbody></table></div>
    <p>${mode === 'write' ? 'Synthetic trajectories reserved with different geometric parameters. Both methods trained with uniform sampling. No credit given for multiple candidate strokes with identical characters..' :
      'Double baseline: original condition repeated. Full mixing: each speaker contributes one video from the other condition. Equal mixing: same number of videos, each speaker provides only one condition, split evenly between groups. Score individually then average; decimals represent expected hits..'}</p>
    </section>`;
}

function overlapReference(data) {
  const rows = Object.entries(data).map(([key, { single, pair }]) => {
    const other = single.without_leaders;
    return `<tr><th scope="row">${methods[key]}</th>
      <td>${concise(single.observed)} / ${concise(single.mean)}</td>
      <td>${delta(single.excess)}</td><td>${concise(single.quantiles['5'])} to ${concise(single.quantiles['95'])}</td>
      <td>${concise(other.observed)} / ${concise(other.mean)}</td>
      <td>${concise(pair.observed)} / ${concise(pair.mean)}</td></tr>`;
  }).join('');
  return `<details class="lab-overlap"><summary>If the total number of correct identifications remains the same, how large is the intersection??</summary>
    <p>Fixed lip and synthetic handwriting, list success/failure of each sign character across all signers, two conditions, and training splits.
    Total ${data.original.single.permutations.toLocaleString('en-US')} Actual count, then average of shuffled correspondence.</p>
    <div class="table-scroll"><table><thead><tr><th>Training</th><th>Actual / mean realigned</th>
      <th>Difference</th><th>Reorder 5th to 95th percentile</th><th>Remove me, ear</th><th>Both characters hit</th></tr></thead>
    <tbody>${rows}</tbody></table></div>
    <p>“I, ear” selected based on known contributions, removed only from statistics without retraining. Difficulty may vary per character. This is descriptive reference; percentiles do not represent confidence intervals.</p></details>`;
}

function joint(group, text, overlap) {
  const byContent = (key) => group.joint[key].single;
  const jointRows = Object.entries(group.joint).map(([key, g]) => {
    const { single, pair } = g;
    const perWord = Object.entries(single.by_content).sort((a, b) => b[1].both - a[1].both);
    const leading = perWord.filter(([, count]) => count.both > 0).slice(0, 2);
    return `<tr><th scope="row">${methods[key]}</th><td>${concise(single.original)}</td><td>${concise(single.changed)}</td>
    <td>${concise(single.both)} / ${single.n}</td><td>${concise(pair.both)} / ${pair.n}</td>
    <td>${leading.map(([w, c]) => text(w) + ' ' + concise(c.both)).join(' · ') || 'None'}</td></tr>`;
  }).join('');
  return `<section class="panel xfer-table"><div class="section-title"><h2>Which characters are correctly recognized by all three paths after condition change??</h2></div>
    <div class="table-scroll"><table><thead><tr><th>Lip and Sign Language Training</th><th>Original three-way pair</th><th>Three-way pair</th>
    <th>Two times three routes pair</th><th>Two characters, two paths, three-way matching</th><th>Top two</th></tr></thead><tbody>${jointRows}</tbody></table></div>
    <p>Pen shaft fixed with equal arc length per character. Each character has ${byContent('original').n / group.words.length} Person-model combinations with repeated usage per segment. Iterate over all unordered pairs, requiring each person-model pair to correctly identify all 12 items. No semantic minimal pairs here..</p>
    <details><summary>Number of character combinations where both three-way and two-way splits are correct</summary><div class="table-scroll"><table>
    <thead><tr><th>Training</th>${group.words.map((w) => '<th>' + text(w) + '</th>').join('')}</tr></thead><tbody>
    ${Object.keys(group.joint).map((k) => `<tr><th scope="row">${methods[k]}</th>${group.words.map((w) =>
      '<td>' + concise(byContent(k).by_content[w].both) + '</td>').join('')}</tr>`).join('')}
    </tbody></table></div></details>${overlapReference(overlap)}</section>`;
}

function diagnosis(history) {
  return `<section class="panel xfer-table"><div class="section-title"><h2>Sensitive to which choices?</h2><span class="tag neutral">Post-hoc investigation</span></div>
    <p>Comparison of proportion differences expressed in percentage points between equal-mix and original conditions. Steps 2 to 6 use the same 45 test items. Starting from step 5, signer 6 is introduced: first individually replaced and averaged, then added to training, and finally included in testing. Step order may affect attribution.</p>
    <div class="lab-steps">${Object.entries(steps).map(([key, label], i) => {
      const v = history[key];
      return `<div><span>${i + 1}　${label}</span><small>${concise(v.original)} → ${concise(v.balanced)} / ${v.n}</small>
      <div class="lab-shift"><i class="${v.delta_pp < 0 ? 'loss' : 'gain'}" style="left:${Math.min(50, 50 + v.delta_pp * 5)}%;width:${Math.abs(v.delta_pp) * 5}%"></i></div>
      <b>${delta(v.delta_pp)}</b></div>`;
    }).join('')}</div></section>`;
}

function timing({ study, mode, method }, control, items, axis, text) {
  if (mode === 'write') return '';
  const n = control.budget[mode];
  const entries = Object.entries(control[study][mode]);
  const rows = entries.map(([key, v]) => `<tr>
    <th scope="row">${methods[key]}</th><td>${concise(v.reference)} / ${v.n}</td>
    <td>${concise(v.count)}</td><td>${concise(v.count_uniform)}</td>
    <td>${concise(v.fixed)}</td><td>${concise(v.shuffled)}</td>
    <td>${concise(v.shuffled_lost_fixed)} / ${concise(v.shuffled_gained_fixed)}</td></tr>`).join('');
  const local = entries.some(([key]) => key === method) ?
    `<details><summary>Frame-level response under current training</summary>
      <div class="table-scroll"><table><thead><tr><th>Conditions and input</th><th>Prediction</th>${axis.map((w) =>
        '<th>' + text(w) + '</th>').join('')}</tr></thead><tbody>
      ${items.map((item, i) => ['fixed', 'shuffled'].map((key, j) => {
        const answer = classify(axis, item[key]);
        return `<tr><th scope="row">${conditions[mode][i]} · ${j ? 'Shuffled' : 'Equal frame'}</th>
        <td>${hit(answer === item.text, text(answer))}</td>${item[key].map((v) =>
          '<td>' + String(v) + '</td>').join('')}</tr>`;
      }).join('')).join('')}</tbody></table></div></details>` :
    '<p>Choose ”Original Condition” or ”Equal Mixture” to view frame-level responses for the selected character.</p>';
  return `<section class="panel xfer-table lab-timing">
    <div class="section-title"><h2>Unified ${n} Can you correctly identify both frames after the frame??</h2><span class="tag neutral">Post-hoc comparison</span></div>
    <div class="table-scroll"><table><thead><tr><th>Training</th><th>Original analysis</th><th>Only frame count</th>
    <th>Equal split</th><th>Frame-level retraining</th><th>Test shuffle</th><th>Out of order lost / new added</th></tr></thead>
    <tbody>${rows}</tbody></table></div>
    <p>Number of double hits for all folded cases. When considering only frame count, determine the nearest training frame per character, and count as incorrect if tied; separately compute expected values for two independent uniform selections of tied characters..
    Train and test split equally, retrain at midpoint, then shuffle test features independently.${mode === 'lip' ?
      'Lip shapes are no longer trimmed of static segments; scrambling occurs after localization and normalization.' :
      'Number of sign photo frames does not reflect original duration. Feature order is irrelevant; scores per category should remain the same when order is randomized..'}</p>${local}</section>`;
}

function jointPeople(report, word, text) {
  if (!report) return '';
  const n = report.words.length;
  return `<section class="panel xfer-table lab-shared">
    <div class="section-title"><h2>Can the lip and hand gesture of the same character be read correctly at the same time??</h2><span class="tag neutral">Post-hoc analysis</span></div>
    <p>4 A speaker paired with 4 signers forms 16 combinations. A match counts only if both paths are correct twice. Selected“${text(word)}”, View its contribution and results with it removed from statistics. Each row is the average over all training configurations.</p>
    <div class="table-scroll"><table><thead><tr>
    <th>Lip training</th><th>Sign language training</th><th>Same character, full correct</th><th>Mean of dispersed character values</th><th>“${text(word)}”Contribution</th><th>Remove“${text(word)}”</th><th>Two characters correct</th>
    </tr></thead><tbody>${Object.entries(report.methods).map(([key, { single, pair }]) => {
      const [lip, sign] = key.split('-');
      return `<tr><th>${methods[lip]}</th><th>${methods[sign]}</th><td>${concise(single.observed)} / ${single.n}</td>
        <td>${concise(single.reordered)}</td><td>${concise(single.contributions[word])}</td>
        <td>${concise(single.drop_one[word])} / ${(n - 1) * 16}</td>
        <td>${concise(pair.observed)} / ${pair.n}</td></tr>`;
    }).join('')}</tbody></table></div>
    <p>When dispersing, only move entire handshape columns; preserve per-stream results. Two characters correct requires two signers and the same training setup to pass all eight pairs. Pairings reuse signers and characters..</p>
  </section>`;
}

function followup(group, state, row, text) {
  const heading = state.mode === 'lip' ? 'Speaker' : 'Signer';
  const strata = (label, rows, selected) => `<div class="table-scroll"><table>
    <thead><tr><th>${label}</th><th>Original condition training</th><th>${methods[state.method]}</th><th>Change (in percentage points))</th></tr></thead>
    <tbody>${Object.entries(rows).map(([key, v]) => `<tr class="${key === selected ? 'current' : ''}">
      <th scope="row">${text(key)}</th><td>${concise(v.baseline)} / ${v.n}</td>
      <td>${concise(v.both)} / ${v.n}</td><td>${delta(v.delta_pp)}</td></tr>`).join('')}</tbody></table></div>`;
  const ref = group[state.mode].original;
  const balanced = group[state.mode].balanced;
  const priorDiff = (balanced.prior.both - ref.prior.both) * 100 / ref.prior.n;
  const signs = row.fit_signs;
  return `<section class="panel xfer-table lab-held">
    <div class="section-title"><h2>Did the improvement direction remain after swapping speakers in the same setup??</h2></div>
    <p>Compare only original condition training vs. equal mixing. Same characters, different numbers of speakers. Count only when a character is correctly recognized under both conditions..</p>
    <div class="table-scroll"><table><thead><tr><th>Test split</th><th>Original condition training</th><th>Balanced mix</th><th>Change (in percentage points))</th></tr></thead>
    <tbody><tr><th>First round per-person held out</th><td>${concise(ref.prior.both)} / ${ref.prior.n}</td>
    <td>${concise(balanced.prior.both)} / ${balanced.prior.n}</td><td>${delta(priorDiff)}</td></tr>
    <tr class="current"><th>Another 4 people</th><td>${concise(ref.both)} / ${ref.n}</td>
    <td>${concise(balanced.both)} / ${balanced.n}</td><td>${delta(balanced.delta_pp)}</td></tr></tbody></table></div>
    <details><summary>${methods[state.method]} · View by person and character: two hits</summary>
    <p>Relative to baseline under same training personnel condition, ${row.fits} Configuration here ${signs.better} An improvement, ${signs.same} Unchanged, ${signs.worse} A drop.
    Average retention ${concise(row.kept)}, Added ${concise(row.gained)}, Lost ${concise(row.lost)}.Repeated training uses the same material.</p>
    ${strata(heading, row.by_actor, state.actor)}${strata('characters', row.by_word, state.word)}</details>
    </section>`;
}

function drawWords({ state, group, options, assignments, current, items, byWord, history, control, overlap, later, training }, { icon, text, select }) {
  const { study, mode, method, word } = state;
  const row = group[mode][method];
  const labels = conditions[mode];
  const metrics = [
    [labels[0] + 'Correct', row.original, row.n], [labels[1] + 'Correct', row.changed, row.n],
    ['Both correct', row.both, row.n], ['Misaligned by rotation', row.original_only, row.n], ['From wrong to correct', row.changed_only, row.n],
  ];
  const caption = (r) => `<small>${labels[Number(r.altered)]} · ${r.frames} frames</small>
    <strong>${text(r.text)}</strong>${hit(r.correct, r.correct ? 'Hit' : 'Prediction ' + text(r.answer))}`;
  const scoreRows = items.map((r) =>
    `<tr><th scope="row">${labels[Number(r.altered)]}</th>${r.scores.map((score, i) => {
      const name = current.axis[i];
      return `<td class="${r.answer === name ? 'lab-best' : ''}">${score === null ? '—' : String(score)}</td>`;
    }).join('')}</tr>`).join('');
  const total = byWord.filter((r) => r.hits === 2).length;
  const body = `
    <div class="xfer-filter">
      ${select('phase', 'Test split', phases)}${select('study', 'Candidate table', cohorts)}${select('mode', 'Expression', later ? liveModes : modes)}
      ${later ? select('scope', 'Scoring range', Object.fromEntries(Object.entries(scopes).filter(([k]) => later[k]))) : ''}
      ${select('method', mode === 'write' ? 'Method' : 'Training', Object.fromEntries(options.map((k) => [k, methods[k]])))}
    </div>
    ${later ? `<div class="xfer-note">Another 4 ${mode === 'lip' ? 'Speaker' : 'Signer'}, None participated in the training of these recognizers. Each tested ${group.words.length} characters,
       <b>Still all ${current.axis.length} Selected answer from candidates.</b>Same person same character different conditions: two hits first, then compare ${row.fits} Equal-weight averaging.
       Video below corresponds to one configuration.</div>` :
      `<div class="xfer-note">${group.videos} clips · ${study === 'primary' ?
      'Remove one signer with conflicting annotation, retain all 10 characters.' : 'Remove ”starving” from all three paths, retain all others, retrain with 9-character input.'}
      Leave one clip per signer, synthesize pen according to rendering parameters. Below, aggregate all left-out folds; denominator is number of speakers or parameter groups × character count.
      ${method === 'balanced' ? `<b>Per fold ${row.assignments_per_actor} Average training split.</b>` : ''}</div>`}
    ${strip(metrics)}
    <section class="panel xfer-lab">
      <div class="xfer-filter"><h2>Same character different condition</h2>
       ${select('actor', mode === 'write' ? 'Leave parameters' : later ? 'Testers' : 'Allocate personnel', menu(group.people[mode]))}
       ${later ? select('omitted', 'Omit during training', menu(later.omissions)) : ''}
       ${method === 'balanced' ? select('fold', 'use' + labels[1] + 'Trainees', assignments) : ''}
       <span class="xfer-total">This training session ${current.training_clips} Frame Both correct ${total} / ${group.words.length}</span>
      </div>
      <div class="xfer-pairs lab-words" role="group" aria-label="Select character, show number of correct matches between two conditions">
        ${byWord.map((r) => `<button data-choice="word" value="${text(r.w)}" aria-pressed="${r.w === word}">
          ${text(r.w)}<small>${r.hits} / 2</small></button>`).join('')}</div>
      <div class="xfer-screen lab-duo">${monitorMarkup(items, { icon, caption })}</div>
      <p class="tiny">${{
        lip: 'Speech and whisper recorded separately; mouth shapes may correspond to multiple homophones. Model compares lip movements after alignment.',
        sign: 'Front and side images played in original order. Image sampling times may differ; playback speed does not represent actual speed. Model aggregates the full motion sequence.',
        write: 'Both segments feature synthetic pens; speed variation alters only the temporal distribution of movement along strokes. Neither method uses real human handwriting..',
      }[mode]}</p>
      <details class="lab-scores"><summary>Per-class scores and training logs</summary>
        <p>Green indicates the unique highest score; no score if tied or no comparable candidate; dash indicates missing stroke-count template; score does not represent probability.</p>
        <div class="table-scroll"><table><thead><tr><th>Conditions</th>${current.axis.map((w) => '<th>' + text(w) + '</th>').join('')}</tr></thead>
        <tbody>${scoreRows}</tbody></table></div>
        <p>Training list ${training.map((a) => text(a) + ' · ' +
          (method === 'combined' ? 'Two' : method === 'duplicate' ? labels[0] + ' Two passes' : labels[Number(current.changed_actors.includes(a))])).join(' ')}</p>
        <p>Training Summary <code>${text(current.training_sha256)}</code></p>
        ${items.map((r, i) => `<p>${labels[i]}　<code>${text(r.sha256)}</code></p>`).join('')}
      </details>
    </section>
    ${comparison(group, mode, options, method, later)}
    ${later ? followup(group, state, row, text) + jointPeople(overlap, word, text) :
      timing(state, control, items, group.words, text) + joint(group, text, overlap) + diagnosis(history)}
    <section class="xfer-credit"><h2>Materials and boundaries</h2>
      <p>These characters do not overlap with the 16 characters from the original word recognition task. The same signers appear in the original corpus, and all test characters appear in the development split. Repeated leave-out and signer combinations cannot be treated as independent samples.</p>
      <p>Lip shapes sourced from Jian Zhou of <a href="https://zenodo.org/records/17424107">An Audio-Visual Whisper Database in Chinese</a>, Cropped to fixed bounding box and removed audio. Sign from Siyuan Jing of <a href="https://doi.org/10.6084/m9.figshare.27261843.v3">NationalCSL-DP v3</a>, Synthesize video in original order. both according to <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> Signature. Pen shaft pressed Hanzi Writer Data 2.0.1 Pen shaft rendering in character stroke order, see attached Wending Public License.</p></section>`;
  return {
    body,
    attach: (root) => attachMonitor(root.querySelector('.xfer-screen'), items, { speed: 1, relative: true, previewAt: 0.53 }, icon),
  };
}

export function newwordsPage(main, params, helpers) {
  return openLab(main, params, helpers, 'newwords', 'New term validation', wordSelection, drawWords);
}
