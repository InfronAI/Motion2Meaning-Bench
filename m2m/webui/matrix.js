import { ordered } from './inspect.js';
import { canTranscribe, hasViews, familiesIn, glyph } from './scenes.js';

export const rankTracks = ['native', 'agent', 'supervised'];
export const measures = {
  pair: 'Pair accuracy',
  accuracy: 'Pair accuracy',
  target_accuracy: 'Target accuracy',
  fact_f1: 'Fact F1',
  text_accuracy: 'Transcription accuracy',
  cer: 'Character error rate',
  three_way: 'Three-way accuracy',
  two_view: 'Two-view accuracy',
};
export function measure(d, key) {
  if (!d) return null;
  return ['pair', 'three_way', 'two_view'].includes(key) ? d[key]?.accuracy : d[key];
}

export function supportsMetric(suite, metric) {
  if (metric === 'three_way') return suite.coverage === 'all';
  if (metric === 'two_view') return hasViews(suite);
  if (['text_accuracy', 'cer'].includes(metric)) return canTranscribe(suite.coverage);
  return Object.hasOwn(measures, metric);
}

// Rank within each exact cohort and track. Never collapse repeated experiments to a best score.
export function cohortRows(s, runs, metric) {
  const selected = runs.filter((r) => r.suite === s.id && r.eligible);
  return rankTracks.flatMap((track) =>
    ordered(
      selected.filter((r) => r.track === track),
      metric,
      (run, key) => measure(run.report.overall, key),
    ),
  );
}

export function performanceTable(data, split, metric) {
  const suites = familiesIn(data)
    .flat()
    .filter((s) => s.split === split && supportsMetric(s, metric));
  const groups = suites.map((s) => ({ s, rows: cohortRows(s, data.runs, metric) }));
  const tracks = rankTracks.filter(
    (track) =>
      track !== 'supervised' ||
      groups.some(({ s }) => data.runs.some((r) => r.suite === s.id && r.track === track)),
  );
  return { groups, tracks, count: groups.reduce((sum, group) => sum + group.rows.length, 0) };
}

export function csvBody(groups, metric) {
  const cols = [
    'job',
    'model',
    'agent',
    'version',
    'track',
    'split',
    'cohort',
    'n',
    'valid',
    'n_pairs',
    ...Object.keys(measures),
    'agent_seconds_mean',
    'cost_usd_observed',
    'priced_trials',
    'profile',
    'revision',
    'runtime',
    'requested_fps',
    'max_frames',
    'three_way_n',
    'two_view_n',
    'sort_metric',
    'rank',
    'correct_pairs',
    'family',
  ];
  const rows = groups.flatMap(({ s, rows }) =>
    rows.map(({ run: r, rank }) => {
      const d = r.report.overall;
      return [
        r.id,
        r.model,
        r.agent,
        r.report.version,
        r.track,
        s.split,
        s.id,
        d.n,
        d.valid,
        d.pair.n,
        ...Object.keys(measures).map((k) => measure(d, k)),
        r.report.agent_seconds_mean,
        r.report.cost_usd_observed,
        r.report.priced_trials,
        r.report.profile,
        r.report.revision,
        r.report.runtime,
        r.report.sampling?.requested_fps,
        r.report.sampling?.max_frames,
        d.three_way?.n,
        d.two_view?.n,
        metric,
        rank,
        Math.round(d.pair.n * d.pair.accuracy),
        s.family,
      ];
    }),
  );
  const safe = (x) => {
    let v = String(x ?? '');
    if (typeof x === 'string' && /^\s*[+=@-]/.test(v)) v = "'" + v;
    return '"' + v.replaceAll('"', '""') + '"';
  };
  return '\uFEFF' + [cols, ...rows].map((row) => row.map(safe).join(',')).join('\r\n');
}

export function scoreCount(d, key) {
  const v = measure(d, key);
  if (v == null) return '';
  if (['pair', 'three_way', 'two_view'].includes(key)) {
    const n = d[key].n;
    return `${Math.round(n * v)} / ${n} ${key === 'pair' ? 'pairs' : 'groups'}`;
  }
  if (['accuracy', 'target_accuracy'].includes(key)) return `${Math.round(v * d.n)} / ${d.n} tasks`;
  return `Format ${d.valid} / ${d.n}`;
}

export function matrixMarkup(data, split, metric, u) {
  const { text, icon, fmtFamily, method, pct, jobName, jobLink, tracks } = u;
  const { groups, tracks: columns, count } = performanceTable(data, split, metric);
  const metricMenu = Object.fromEntries(
    Object.entries(measures).filter(([k]) =>
      data.suites.some((s) => s.split === split && supportsMetric(s, k)),
    ),
  );
  const splits = Object.fromEntries(
    ['dev', 'test'].filter((k) => data.suites.some((s) => s.split === k)).map((k) => [k, u.splitName(k)]),
  );
  const score = ({ run: r }) => {
    const d = r.report.overall;
    const value = measure(d, metric);
    const description = text(r.track === 'supervised' ? 'Development split training · ' + d.n + ' Test question' : jobName(r));
    return `<a class="matrix-score ${r.track}" href="${jobLink(r)}" title="${text(r.id)}" aria-label="${text(r.id)} · ${measures[metric]} ${pct(value)} · View experiment">
        <span><b>${text(method(r))}</b><small>${description}</small></span>
        <span class="matrix-number"><b>${pct(value)}</b><small>${scoreCount(d, metric)}</small></span>
      </a>`;
  };
  const cell = (s, rows, track) => {
    const jobs = rows.filter(({ run }) => run.track === track);
    const running = data.runs.filter((r) => r.suite === s.id && r.track === track && r.state === 'running');
    const status = running
      .map(
        (r) =>
          `<a class="matrix-progress" href="${jobLink(r)}">${icon('activity')} ${text(method(r))} · ${r.done} / ${r.total} tasks</a>`,
      )
      .join('');
    const inner = jobs.map(score).join('') + status;
    return `<td data-track="${tracks[track]}" ${inner ? '' : 'class="matrix-none"'}>${inner || '<span aria-label="No corresponding experiment">—</span>'}</td>`;
  };
  const line = ({ s, rows }) => `<tr>
    <th scope="row"><a class="matrix-family" href="#/board?suite=${s.id.slice(0, 12)}&track=all&metric=${metric}">
    <b>${icon(glyph[s.coverage] || 'layers')}${text(fmtFamily(s.family))}${icon('arrow-up-right')}</b>
    <small>${s.n} tasks · ${s.n / 2} pairs</small></a></th>
    ${columns.map((k) => cell(s, rows, k)).join('')}</tr>`;
  const columnNames = { native: 'One video request', agent: 'Tools and code allowed', supervised: 'Train only on development split' };
  const columnHeader = (k) =>
    `<th scope="col"><span class="tag ${k}">${tracks[k]}</span>${columnNames[k]}</th>`;
  return `<div class="board matrix-page">
    <div class="page-title"><div><h1>Leaderboard</h1><span class="minor">${groups.length} task families · ${count} results</span></div>
    <div class="actions">${u.getAction('guide', 'info', 'Ranking rules')}${count ? u.getAction('matrix-csv', 'download', 'Export CSV', 'button primary') : ''}</div></div>
    <div class="board-filter">
      <div>${u.segments('matrix-split', splits, split, 'splits')}${u.select('matrix-metric', 'Overview metrics', metricMenu, metric)}</div>
      <span class="minor">Select a task family to view its leaderboard or a score to inspect individual trials. Scores are independently calculated per scenario and track..</span>
    </div>
    <div class="panel matrix-panel"><table class="matrix"><thead><tr><th scope="col">Scenes</th>${columns.map(columnHeader).join('')}</tr></thead>
      <tbody>${groups.map(line).join('')}</tbody></table></div>
    <p class="minor">Multiple runs with the same configuration are retained. Only task sets relevant to the current metric are displayed. Dash indicates no corresponding experiment; running experiments show only progress..${metric === 'cer' ? 'Lower character error rate is better, can exceed 100%.' : ''}</p>
    </div>`;
}
