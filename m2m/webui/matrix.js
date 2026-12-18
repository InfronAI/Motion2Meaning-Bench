import { ordered } from './inspect.js';
import { canTranscribe, hasViews, familiesIn, glyph } from './scenes.js';

export const rankTracks = ['native', 'agent', 'supervised'];
export const measures = {
  pair: '成对全对率',
  accuracy: '单题全对率',
  target_accuracy: '关键命中率',
  fact_f1: '事实 F1',
  text_accuracy: '转录全对率',
  cer: '字符错误率',
  three_way: '三路全对率',
  two_view: '双视角全对率',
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
    return `${Math.round(n * v)} / ${n} ${key === 'pair' ? '对' : '组'}`;
  }
  if (['accuracy', 'target_accuracy'].includes(key)) return `${Math.round(v * d.n)} / ${d.n} 题`;
  return `格式 ${d.valid} / ${d.n}`;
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
    const description = text(r.track === 'supervised' ? '开发集训练 · ' + d.n + ' 道测试题' : jobName(r));
    return `<a class="matrix-score ${r.track}" href="${jobLink(r)}" title="${text(r.id)}" aria-label="${text(r.id)} · ${measures[metric]} ${pct(value)} · 查看实验">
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
          `<a class="matrix-progress" href="${jobLink(r)}">${icon('activity')} ${text(method(r))} · ${r.done} / ${r.total} 题</a>`,
      )
      .join('');
    const inner = jobs.map(score).join('') + status;
    return `<td data-track="${tracks[track]}" ${inner ? '' : 'class="matrix-none"'}>${inner || '<span aria-label="暂无对应实验">—</span>'}</td>`;
  };
  const line = ({ s, rows }) => `<tr>
    <th scope="row"><a class="matrix-family" href="#/board?suite=${s.id.slice(0, 12)}&track=all&metric=${metric}">
    <b>${icon(glyph[s.coverage] || 'layers')}${text(fmtFamily(s.family))}${icon('arrow-up-right')}</b>
    <small>${s.n} 题 · ${s.n / 2} 对</small></a></th>
    ${columns.map((k) => cell(s, rows, k)).join('')}</tr>`;
  const columnNames = { native: '单次原片直读', agent: '允许工具和代码', supervised: '仅在开发集训练' };
  const columnHeader = (k) =>
    `<th scope="col"><span class="tag ${k}">${tracks[k]}</span>${columnNames[k]}</th>`;
  return `<div class="board matrix-page">
    <div class="page-title"><div><h1>排行榜</h1><span class="minor">${groups.length} 个任务集 · ${count} 项成绩</span></div>
    <div class="actions">${u.getAction('guide', 'info', '排名规则')}${count ? u.getAction('matrix-csv', 'download', '导出 CSV', 'button primary') : ''}</div></div>
    <div class="board-filter">
      <div>${u.segments('matrix-split', splits, split, 'splits')}${u.select('matrix-metric', '总览指标', metricMenu, metric)}</div>
      <span class="minor">点任务集看分榜，点成绩看逐题记录。各场景与赛道独立计分。</span>
    </div>
    <div class="panel matrix-panel"><table class="matrix"><thead><tr><th scope="col">评测场景</th>${columns.map(columnHeader).join('')}</tr></thead>
      <tbody>${groups.map(line).join('')}</tbody></table></div>
    <p class="minor">同一配置的多次运行均保留。仅展示适用当前指标的任务集。破折号表示暂无对应实验，运行中的实验仅显示进度。${metric === 'cer' ? '字符错误率越低越好，可超过 100%。' : ''}</p>
    </div>`;
}
