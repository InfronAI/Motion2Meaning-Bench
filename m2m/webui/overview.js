import { familiesIn, glyph, sourceLabel } from './scenes.js';
export function overview(data, ui) {
  const { icon, text, stat, fmtFamily, dims, modes, splitName, taskLink, sortTask, qty } = ui;
  const unique = (items) => [...new Set(items)];
  const articles = unique(data.tasks.map((t) => t.text));
  const pairs = data.suites.reduce((n, s) => n + s.pairs, 0);
  const eligible = data.runs.filter((r) => r.eligible);
  const modeIcon = glyph;
  const join = (arr) => arr.join('');
  const familyNames = familiesIn(data).map(([s]) => s.family);
  function familyBlock(name) {
    const suites = data.suites.filter((s) => s.family === name);
    const sample = suites[0];
    const type = sourceLabel(sample);
    const controlled = ['matched-v1', 'kinematic-matched-v1'].includes(sample.profile);
    const label = type + ' · ' + modes[sample.coverage];
    const reviewed = suites.every((s) => s.audit);
    const stats = (key) => suites.reduce((n, s) => n + s.audit[key], 0);
    const description = sample.note
      ? text(sample.note)
      : sample.source === 'human'
        ? 'Each record packaged independently Harbor Task.'
        : controlled
          ? 'Same pair A/B Stretch to identical total frames, shared scaling, position, and tilt parameters.'
          : 'Pen tip moves along Chinese character strokes. Orange indicates downstroke, gray indicates upstroke, original film retains no ink traces.';
    return `<article class="panel dataset-panel">
      <div class="section-title"><h2>${icon(modeIcon[sample.coverage])}${text(fmtFamily(name))}</h2>
      <span class="tag neutral">${label}</span></div>
      <p>${description}</p>
      ${join(
        suites.map((s) => {
          const selected = data.tasks.filter((t) => t.suite === s.id).sort(sortTask);
          const runs = eligible.filter((r) => r.suite === s.id);
          return `<div class="split-row">
        <a href="${taskLink(selected[0])}"><b>${splitName(s.split)}</b> <span>${s.n} tasks · ${s.pairs} pairs A/B</span>${icon('arrow-up-right')}</a>
        <a class="link" href="#/board?suite=${s.id.slice(0, 12)}&track=all&metric=pair" title="View this split’s leaderboard">${runs.length} results ${icon('chevron-right')}</a>
      </div>`;
        }),
      )}
      ${
        reviewed
          ? `<div class="audit-grid">
        <div><small>Decoded video frame</small><b>${qty(stats('frames'))}</b></div>
        <div><small>Different-length reference groups</small><b>${stats('pairs_with_different_lengths')} / ${stats('pairs')}</b></div>
        ${sample.source === 'public' ? `<div><small>Source clip</small><b>${stats('source_clips')} clips</b></div>` : `<div><small>Pen shaft error</small><b>${stats('contact_errors')} frames</b></div>`}
      </div>`
          : ''
      }
    </article>`;
  }
  function durationControl() {
    const groups = Object.entries(data.duration_controls || {});
    if (!groups.length) return '';
    const percentage = (x) => (x * 100).toFixed(1) + '%';
    return `<section class="panel collection duration-control">
      <div class="section-title"><h2>${icon('clock-3')} How many can you guess by duration alone?</h2><span class="tag neutral">Data audit</span></div>
      <p>For test video duration, select the closest-matching sample in the development split. If multiple different answers correspond, choose uniformly at random. The table shows the expected per-question accuracy, without using video footage or participating in ranking..</p>
      <div class="table-scroll"><table>
        <thead><tr><th>Task set</th><th>Class</th><th>Uniform guess</th><th>Duration only</th><th>Multiple answers listed / Test item</th></tr></thead>
        <tbody>${groups
          .map(
            ([family, row]) => `<tr><td>${text(fmtFamily(family))}</td>
         <td>${row.classes}</td><td>${percentage(row.uniform_accuracy)}</td><td><b>${percentage(row.nearest_duration_accuracy)}</b></td>
         <td>${row.tied_labels} / ${row.test}</td></tr>`,
          )
          .join('')}</tbody>
      </table></div>
      <p>Compare cross-speaker tasks only on development and test splits with matching categories. The playback duration of sampled sign language frames is determined by the number of images. Duration may correlate with answers and cannot be used to infer which cues the model exploited..</p>
    </section>`;
  }
  function sources() {
    const rows = data.tasks.filter((t) => t.source !== 'human');
    if (!rows.some((t) => t.source === 'public')) return '';
    const all = rows.length;
    const figures = [
      ['Continuous real-shot', 'recording'],
      ['Sampled frames', 'frames'],
      ['Segment stitching', 'sequence'],
      ['Synthetic writing', 'synthetic'],
    ]
      .map(([label, type]) => ({
        label,
        type,
        n: rows.filter((t) => (t.stimulus || 'synthetic') === type).length,
      }))
      .filter((x) => x.n);
    return `<section class="panel stimuli" aria-label="Public title composition">
      <div class="section-title"><h2>${icon('film')} Public title composition</h2><span class="tiny">${all} This question</span></div>
      <div class="media-proportions" aria-hidden="true">${figures.map(({ type, n }) => `<i class="${type}" style="flex:${n}"></i>`).join('')}</div>
      <div class="media-keys">${figures.map(({ type, n, label }) => `<span><i class="${type}"></i>${label}<b>${n}</b></span>`).join('')}</div>
      <p>${figures.some((x) => x.type === 'sequence') ? 'Multiple number repetitions use the same broadcast segment with a single digit video. Splicing does not increase independently recorded count.' : ''}${rows.some((x) => x.view) ? 'Per-person, per-camera for national common sign language; each camera view counts as one item for the same word.' : ''}${rows.some((x) => x.profile === 'tsl-v1') ? 'Taiwan Sign Language as dictionary entry, not segmented by signer.' : ''}</p>
    </section>`;
  }
  function dimensions() {
    const types = Object.keys(dims).filter((k) => data.tasks.some((t) => t.dimension === k));
    return `<section class="panel dimension-panel">
      <div class="section-title"><h2>${icon('git-compare')} Contrast type</h2><span class="tiny">One per signer, modality, round, and writing version</span></div>
      <div class="dimension-grid">${join(
        types.map((dim) => {
          const selected = data.tasks.filter((t) => t.dimension === dim);
          const unit = (split) => unique(selected.filter((t) => t.split === split).map((t) => t.pair)).length;
          const example = selected.sort(sortTask)[0];
          const peer = selected.find(
            (t) =>
              t.suite === example.suite &&
              t.pair === example.pair &&
              t.side === 'B' &&
              t.take === example.take &&
              t.mode === example.mode,
          );
          return `<a href="${taskLink(example)}"><div>${icon(dims[dim][1])}<strong>${dims[dim][0]}</strong>${icon('arrow-up-right')}</div>
          <p>${text(example.facts[example.target])}<span>→</span>${text(peer.facts[peer.target])}</p>
          <small>Dev ${unit('dev')} Yes · Test ${unit('test')} pairs</small></a>`;
        }),
      )}</div></section>`;
  }
  function collection(plan) {
    if (!plan) return '';
    if (plan.error) return '<div class="notice warn">Collection form temporarily unavailable, please verify local review form and collection plan.</div>';
    const { groups, tracked, total, conflicts } = plan;
    const conflictLabels = {
      split: 'Participants across splits repeated',
      actor: 'Same role assigned to multiple participants',
      take: 'Same-modality repeated acquisition used same participants',
    };
    const table = unique(groups.map((g) => g.mode)).map((mode) => {
      const rows = groups.filter((g) => g.mode === mode);
      const n = (key, split) => rows.reduce((a, g) => a + (!split || g.split === split ? g[key] : 0), 0);
      return `<tr><td>${icon(modeIcon[mode])} ${{ lip: 'Mandarin lip reading', write: 'Inkless writing', sign: 'Chinese Sign Language' }[mode] || modes[mode]}</td>
        <td>${n('planned', 'dev')}</td><td>${n('planned', 'test')}</td><td><b>${n('planned')}</b></td>
        ${tracked ? `<td>${n('present')}</td><td>${n('reviewed')}</td><td>${n('ready')}</td>` : ''}</tr>`;
    });
    return `<section class="panel collection">
      <div class="section-title"><h2>${icon('clipboard-list')}${plan.kind === 'continuous-digits-v1' ? 'Count continuously' : 'Long sentence'} Exploration plan <span class="counter">${total.planned} clips</span></h2>
        <span class="tag ${tracked && plan.ready_for_pack ? 'native' : 'neutral'}">${!tracked ? 'Planned count' : plan.ready_for_pack ? 'Support package inspection' : 'Local progress'}</span></div>
      <div class="table-scroll"><table><thead><tr><th>Modality</th><th>Planned development of a collection</th><th>Test split</th><th>Planned total</th>${tracked ? '<th>There is a file</th><th>Approved</th><th>Both present</th>' : ''}</tr></thead><tbody>${join(table)}</tbody></table></div>
      ${tracked ? `<div class="review-gates">${join(Object.entries({ participant: 'Anonymous ID', consent: 'Agree to record', visual_ok: 'Frame verification', meaning_ok: 'Semantic verification' }).map(([k, v]) => `<div><span>${v}</span><b>${total[k]} / ${total.planned}</b></div>`))}</div>` : ''}
      ${conflicts.length ? `<div class="notice warn">${icon('circle-alert')}${conflicts.map((k) => conflictLabels[k]).join('、')}</div>` : ''}
      <p>${tracked ? 'Only validate non-empty video files and review sheets. Film quality, transcoding, and deduplication checks completed during packaging..' : 'Only shows data collection plans, not counted in packaged tasks or model rankings. View anonymous summary after connecting local plan and video directory.'}</p>
    </section>`;
  }
  return `<div class="board overview">
    <div class="page-title"><div><h1>Data</h1></div><div class="actions">${data.matched ? '<a class="button" href="#/data/matched">Frame-by-frame reference</a>' : ''}${data.newwords ? '<a class="button" href="#/data/newwords">New term validation</a>' : ''}${data.transfer ? '<a class="button" href="#/data/transfer">Same word, different person</a>' : ''}${data.probes?.length ? '<a class="button primary" href="#/data/probes">Triplet diagnosis experiment</a>' : ''}<button class="button" data-action="guide">${icon('book-open')} Protocol</button></div></div>
    <section class="panel overview-numbers stat-grid">
      ${stat('Reference answer', articles.length, 'Remove duplicates by character')}${stat('A/B Evaluation for', pairs, 'Count by modality, turn, and task version')}
      ${stat('Harbor Task', data.tasks.length, 'One silent clip per task')}${stat('Complete model experiment', eligible.length, 'Verified by split')}
    </section>
    ${sources()}<div class="dataset-grid">${join(familyNames.map(familyBlock))}</div>
    ${durationControl()}${dimensions()}${collection(data.collection)}
  </div>`;
}
