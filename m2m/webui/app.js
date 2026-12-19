import {
  atOutputLimit,
  crossedMarkup,
  inGroup,
  matchesTask,
  ordered,
  selectTrials,
  targetGroups,
  trialHash,
  triadsOf,
  viewsOf,
} from './inspect.js';
import {
  glyph,
  modes,
  modeLabel,
  hasViews,
  viewLabel,
  recordingLabel,
  stimulus,
  sourceLabel as datasetSource,
  canTranscribe,
  auditInfo,
  familiesIn,
  scenesPage,
  scoreNote,
  creditsPanel,
  publicFamilies,
} from './scenes.js';
import { practice } from './practice.js';
import {
  rankTracks,
  measures,
  measure,
  matrixMarkup,
  supportsMetric,
  performanceTable,
  cohortRows,
  csvBody,
} from './matrix.js';
import { overview } from './overview.js';
import { evidence } from './evidence.js';
import { matchedPage } from './matched.js';
import { newwordsPage } from './newwords.js';
import { transferPage } from './transfer.js';
import { load, media, offline } from './source.js';
import { monitorMarkup, attachMonitor, durationGap } from './sync.js';
import { align, candidates, mcnemarP, relatedVideos } from './compare.js';
import { attachPlayer, playerMarkup } from './player.js';

const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const text = (v) =>
  String(v ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const icon = (id) => `<svg class="icon" aria-hidden="true"><use href="/icons.svg#${id}"/></svg>`;
const pct = (n) => (n == null ? '—' : (100 * n).toFixed(1).replace(/\.0$/, '') + '%');
const qty = (n) => (n == null ? '—' : n.toLocaleString('en-US'));
const time = (n) =>
  n == null
    ? '—'
    : n < 0.01
      ? '< 0.01 s'
      : n < 60
        ? n.toFixed(2) + ' s'
        : Math.floor(n / 60) + ' min ' + Math.floor(n % 60) + ' s';
const date = (v) =>
  v
    ? new Date(v).toLocaleString('en-US', {
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        hour12: false,
      })
    : '—';
const money = (n) => (n == null ? 'Not reported' : '$' + n.toFixed(4));
const uniq = (xs) => [...new Set(xs)];
const display = (v, fallback = '—') => (v == null ? fallback : text(v));
const dims = {
  quantity: ['Quantity', 'hash'],
  time: ['Time', 'clock-3'],
  direction: ['Direction', 'compass'],
  negation: ['Negation', 'ban'],
  correction: ['Correction', 'square-pen'],
  location: ['Place', 'map-pin'],
  animal: ['Animals', 'layers'],
  quality: ['Features', 'layers'],
  sensation: ['Feeling', 'activity'],
  material: ['Materials', 'layers'],
  digit: ['A single digit', 'hash'],
  substitution: ['Digit replacement', 'arrow-right-left'],
  order: ['Sequence', 'git-compare-arrows'],
  verb: ['Verb', 'activity'],
  final_m: ['m Plosive · vowel change', 'audio-lines'],
  final_l: ['l Plosive · vowel change', 'audio-lines'],
  final_n: ['n Plosive · vowel change', 'audio-lines'],
  final_r: ['r Plosive · vowel change', 'audio-lines'],
  activity: ['Event', 'hand'],
  concept: ['Concept', 'layers'],
  temporal: ['Temporal word', 'clock-3'],
  numeral: ['Cardinal numbers', 'hash'],
  orientation: ['Directional words', 'compass'],
  object: ['Item', 'layers'],
  place: ['Scene', 'map-pin'],
  person: ['Character', 'hand'],
  swipe: ['Palm swipe', 'arrow-right-left'],
  fingers: ['Two-finger swipe', 'hand'],
  vertical: ['Palm lift or drop', 'arrow-up-down'],
  depth: ['Push or pull', 'scan-line'],
  coordinate: ['Command digits', 'hash'],
};

const families = { tasks: 'Standard writing', 'tasks-controlled': 'Matched writing' };
const methodLabels = {
  'm2m-native': 'Direct video',
  'm2m-board': 'Temporal Puzzle / Inkless Writing',
  'm2m-board-left-control': 'Jigsaw reference · example changed to left',
  'm2m-trace': 'Trajectory plot · General hint',
  'm2m-trace-examples': 'Trajectory plot · 8 examples',
  'm2m-react': 'Multi-turn sandbox vision Agent',
};
const method = (r) =>
  r.agent === 'm2m-ridge'
    ? r.model?.endsWith('-temporal')
      ? 'Lasso Regression · Temporal Segment'
      : 'Lasso Regression · Summary'
    : r.agent === 'm2m-board' && asSuite(r)?.coverage !== 'all'
      ? '16 Frame timing puzzle'
      : methodLabels[r.agent] || r.agent;
const tracks = { native: 'Native', agent: 'Agent', supervised: 'Development-set supervision', control: 'Reference answer' };

const states = { running: 'In progress', finished: 'Completed', failed: 'Anomaly' };
const phases = {
  environment_setup: 'Environment Setup',
  agent_setup: 'Agent Initialize',
  agent_execution: 'Model executes',
  verifier: 'Independent validation',
};
const outcomes = {
  pass: 'All correct',
  miss: 'Fact error',
  invalid: 'Invalid format',
  error: 'Exception occurred',
  verifying: 'Verifying',
  finalizing: 'Closing phase',
  running: 'Running',
  pending: 'In queue',
  missing: 'Incomplete',
};
const failures = {
  unavailable: 'Submission not retained',
  too_large: 'Over 16 KiB',
  empty: 'No answer submitted',
  fenced: 'Submitted with Markdown Fence',
  json: 'Cannot parse JSON',
  duplicate: 'JSON With repeated keys',
  shape: 'Top-level field does not meet requirements',
  text: 'Missing effective transcription',
  facts: 'facts Not the same object',
  slot: 'Invalid field type or value',
  unknown_keys: 'Field name not defined in question prompt',
};
const reasons = {
  control: 'Control experiment',
  running: 'Still running',
  failed: 'Abnormality detected',
  partial: 'Not covering the full split',
  unknown_model: 'Model not identified',
  retry: 'With retry',
  verifier: 'Independent evaluation environment not ensured',
  artifact: 'Missing answer file',
  native_protocol: 'Video call record mismatch',
  supervised_protocol: 'Mismatched training source, weights, or inputs',
};
const main = $('#content');
const prefs = { overlay: true, speed: 1, preview: true };
let data,
  current,
  byId,
  family,
  lastTask,
  lastRun,
  selectedSplit = 'dev',
  boardSplit = 'test',
  boardTrack = 'all',
  metric = 'pair',
  breakdown = 'by_dimension';
let dimFilter = '',
  modeFilter = '',
  query = '',
  runQuery = '',
  runTrack = '',
  runScene = '',
  trialFilter = '',
  scope = '',
  tab = 'history',
  removePlayer = null,
  toastTimer,
  busy = false,
  generation = 0;
let openTask,
  openRun,
  hiddenRef = false,
  compact = false;
const detailsCache = new Map();
const asSuite = (task) => data.suites.find((s) => s.id === task.suite);
const cohort = (f, split) => data.suites.find((s) => s.family === f && s.split === split);
const group = (s) => data.tasks.filter((t) => t.suite === s?.id);
const fmtFamily = (f) => {
  const suite = data.suites.find((s) => s.family === f);
  if (suite?.title) return suite.title;
  return suite?.source === 'synthetic' && Object.hasOwn(families, f) ? families[f] : f;
};
const splitName = (split) => (split === 'dev' ? 'Development' : 'Test');
const label = (task) => task.pair.toUpperCase() + '-' + task.side;
const identifier = (task) =>
  `${label(task)}${task.view ? ' · ' + viewLabel(task.view) : task.take > 1 ? ' · ' + task.take : ''}`;
const jobName = (r) => r.model?.split('/').at(-1) || { oracle: 'Oracle', nop: 'Nop' }[r.agent] || r.agent;
const sourceLabel = (r) => (r.origin === 'snapshot' ? 'Archive' : 'Local');
const trackTag = (r) => `<span class="tag ${r.track}">${tracks[r.track]}</span>`;
const stateTag = (r) => `<span class="state ${r.state}"><i></i>${states[r.state]}</span>`;
const tag = (k) => `<span class="tag outcome ${k}">${outcomes[k]}</span>`;
const snippet = (v) =>
  `<pre><code>${text(typeof v === 'string' ? v : JSON.stringify(v, null, 2))}</code></pre>`;
const getAction = (name, glyph, label, cls = 'button') =>
  `<button class="${cls}" data-action="${name}">${icon(glyph)}${label}</button>`;
const iconBtn = (act, glyph, label, more = '') =>
  `<button class="icon-button" data-action="${act}" title="${text(label)}" aria-label="${text(label)}" ${more}>${icon(glyph)}</button>`;
const empty = (head, hint = '', glyph = 'folder-open') =>
  `<div class="empty">${icon(glyph)}<strong>${head}</strong>${hint ? `<p>${hint}</p>` : ''}</div>`;
const percentBar = (value, klass = '') =>
  `<div class="bar ${klass}"><span style="width:${Math.max(0, Math.min(100, (value || 0) * 100))}%"></span></div>`;
const segments = (name, options, selected, cls = '') =>
  `<div class="segmented ${cls}">${Object.entries(options)
    .map(
      ([value, label]) =>
        `<button data-action="${name}" data-value="${text(value)}" aria-pressed="${value === selected}">${label}</button>`,
    )
    .join('')}</div>`;
const select = (name, label, options, selected, cls = '') =>
  `<label class="select ${cls}"><select aria-label="${label}" data-set="${name}">${Object.entries(options)
    .map(([v, k]) => `<option value="${text(v)}" ${v === selected ? 'selected' : ''}>${text(k)}</option>`)
    .join('')}</select>${icon('chevron-down')}</label>`;
const search = (name, placeholder, value) =>
  `<label class="search">${icon('search')}<input type="search" id="${name}" aria-label="${placeholder}" placeholder="${placeholder}" value="${text(value)}" autocomplete="off"><kbd>/</kbd></label>`;
const factList = (task) =>
  `<dl class="facts">${Object.entries(task.facts)
    .map(
      ([k, v]) =>
        `<div><dt>${text(k)}</dt><dd class="${k === task.target ? 'changed' : ''}">${text(v)}${k === task.target ? icon('arrow-right-left') : ''}</dd></div>`,
    )
    .join('')}</dl>`;
const jobLink = (r, task) => `#/runs/${encodeURIComponent(r.id)}${task ? '/' + task.name : ''}`;
const taskLink = (t) => `#/tasks/${t.name}${hiddenRef ? '?blind=1' : ''}`;
function toast(message) {
  const el = $('#toast');
  el.textContent = message;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.hidden = true), 3100);
}
function dialog(title, body) {
  detachMonitor();
  $('#dialog').classList.remove('wide');
  $('#modal').innerHTML =
    `<header><h2 id="dialog-title">${title}</h2>${iconBtn('close', 'x', 'Close')}</header><div class="dialog-body">${body}</div>`;
  if (!$('#dialog').open) $('#dialog').showModal();
}
async function copy(value) {
  try {
    await navigator.clipboard.writeText(value);
    toast('Copied to clipboard');
  } catch {
    dialog('Copy content', snippet(value));
  }
}
function download(name, body, type) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([body], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 500);
}
function navigate(hash) {
  if (location.hash === hash) render();
  else location.hash = hash;
}
function canonicalRoute(hash) {
  if (location.hash !== hash) history.replaceState(null, '', hash);
}
function whichPage() {
  const [hash, params] = location.hash.split('?');
  let [page, id, trial] = hash.replace(/^#\/?/, '').split('/');
  try {
    id = decodeURIComponent(id || '');
  } catch {
    id = '';
  }
  return {
    page: ['scenes', 'tasks', 'runs', 'board', 'data'].includes(page)
      ? page
      : data?.suites.some((s) => s.source !== 'human')
        ? 'scenes'
        : 'tasks',
    id,
    trial,
    params: new URLSearchParams(params),
  };
}
function familySelect() {
  const choices = Object.fromEntries(familiesIn(data).map(([s]) => [s.family, fmtFamily(s.family)]));
  return Object.keys(choices).length > 1 ? select('family', 'Scenes', choices, family, 'family') : '';
}
function splitSelect(action, value) {
  const options = {};
  for (const split of ['dev', 'test']) {
    const s = cohort(family, split);
    if (s) options[split] = `${splitName(split)} <span>${s.n}</span>`;
  }
  return segments(action, options, value, 'splits');
}
function compare(a, b) {
  const x = [...a],
    y = [...b];
  let i = 0,
    j = 0;
  while (i < Math.min(x.length, y.length) && x[i] === y[i]) i++;
  while (j < Math.min(x.length, y.length) - i && x[x.length - j - 1] === y[y.length - j - 1]) j++;
  const part = (z) => text(z.join(''));
  const d = x.slice(i, x.length - j);
  return `${part(x.slice(0, i))}${d.length ? `<mark>${part(d)}</mark>` : ''}${part(x.slice(x.length - j))}`;
}
function sortTask(a, b) {
  const idx = (t) => Object.keys(dims).indexOf(t.dimension);
  return (
    idx(a) - idx(b) ||
    a.pair.localeCompare(b.pair, undefined, { numeric: true }) ||
    a.mode.localeCompare(b.mode) ||
    a.take - b.take ||
    a.side.localeCompare(b.side)
  );
}
function pairsIn(suite) {
  const groups = new Map();
  for (const t of group(suite).sort(sortTask)) {
    const key = JSON.stringify([t.pair, t.mode, t.take]);
    if (!groups.has(key)) groups.set(key, {});
    groups.get(key)[t.side] = t;
  }
  return [...groups.values()];
}
function taskPairs() {
  return pairsIn(cohort(family, selectedSplit)).filter(({ A, B }) => {
    if (dimFilter && dimFilter !== A.dimension) return false;
    if (modeFilter && modeFilter !== A.mode) return false;
    return [A, B].some((t) => matchesTask(t, query, dims[t.dimension][0]));
  });
}
function taskRail() {
  const s = cohort(family, selectedSplit),
    rows = group(s);
  const available = uniq(rows.map((r) => r.mode));
  return `<aside id="rail" class="rail" aria-label="Tasks">
    <div class="rail-head">
      <div class="section-title"><h2>Tasks <span class="counter">${s.n}</span></h2>
      ${iconBtn('collapse', 'panel-left-close', 'Collapse directory')}</div>
      ${familySelect()}
      ${splitSelect('split', selectedSplit)}
      ${search('search-tasks', 'Search messages or tasks ID', query)}
      <div class="rail-filters">
        ${select(
          'dimension',
          'Type of change',
          {
            '': 'All change types',
            ...Object.fromEntries(
              Object.entries(dims)
                .filter(([k]) => rows.some((t) => t.dimension === k))
                .map(([k, a]) => [k, a[0]]),
            ),
          },
          dimFilter,
        )}
        ${available.length > 1 ? select('mode', 'Modality', { '': 'All modalities', ...Object.fromEntries(available.map((k) => [k, modes[k]])) }, modeFilter) : '<span id="pair-count" class="tiny"></span>'}
      </div>
    </div>
    <div class="rail-scroll" id="pair-list"></div>
    <div class="rail-foot">${icon('layers')}<span>${text(fmtFamily(family))} · ${datasetSource(s)}</span>
      ${iconBtn('dataset', 'info', 'View dataset and scoring instructions')}</div>
  </aside>`;
}
function fillPairs(scroll = false) {
  const pairs = taskPairs();
  if ($('#pair-count')) $('#pair-count').textContent = `${pairs.length} pairs · ${pairs.length * 2} tasks`;
  let items = '';
  for (const [dim, [title, glyph]] of Object.entries(dims)) {
    const subset = pairs.filter((p) => p.A.dimension === dim);
    if (!subset.length) continue;
    items += `<section class="rail-group"><h3>${icon(glyph)}${title}</h3>${subset
      .map((p) => {
        const selected = [p.A.name, p.B.name].includes(openTask?.name);
        const active = selected && matchesTask(openTask, query, title);
        const t = active ? openTask : matchesTask(p.A, query, title) ? p.A : p.B;
        const multi = t.view || asSuite(t).coverage === 'all' || hasRounds(asSuite(t));
        return `<a class="pair-row" href="${taskLink(t)}" ${active ? 'aria-current="true"' : ''}>
        <span class="initial mono">${text(t.pair.toUpperCase())}</span>
        <span class="pair-text" title="${text(hiddenRef ? t.name : t.text)}">${text(hiddenRef ? t.name : t.text)}${multi ? `<small>${t.view ? text(recordingLabel(t)) : text(modeLabel(t)) + (hasRounds(asSuite(t)) ? ' · ' + recordingLabel(t) : '')}</small>` : ''}</span>
        ${active ? icon('chevron-right') : '<span class="sides mono">A/B</span>'}
      </a>`;
      })
      .join('')}</section>`;
  }
  $('#pair-list').innerHTML =
    items ||
    `${empty('No matching task', 'Try other ids or messages', 'search')}${getAction('reset-filter', 'rotate-ccw', 'Clear filters')}`;
  if (scroll) scrollList($('#pair-list'), $('.pair-row[aria-current]'));
  const pos = pairs.findIndex((p) => [p.A.name, p.B.name].includes(openTask?.name));
  if ($('#pair-pos')) {
    $('#pair-pos').textContent = `${pos + 1} / ${pairs.length}`;
    $('[data-action="previous"]').disabled = pos <= 0;
    $('[data-action="next"]').disabled = pos >= pairs.length - 1;
  }
}
let closeMonitor = null;
function detachMonitor() {
  if (closeMonitor) closeMonitor();
  closeMonitor = null;
  $('#dialog').classList.remove('monitor-dialog');
}
$('#dialog').addEventListener('close', () => {
  if ($('#dialog').open) return;
  detachMonitor();
  // Release the video elements but retain the mount point for the next dialog.
  $('#modal').replaceChildren();
  if (whichPage().page === 'board' && whichPage().params.has('left')) canonicalRoute(boardRoute());
});
function watchVideos(key = 'pair') {
  const options = relatedVideos(openTask, data.tasks);
  const names = {
    pair: 'Compare A/B',
    versions: 'Same task, different versions',
    modes: 'Sync three clips',
    takes: openTask.view ? 'Two views' : 'Different recordings',
    signers: 'Different signers',
  };
  const clips = options[key];
  if (!clips?.length) return;
  $('#player video')?.pause();
  const caption = (t) => {
    const name =
      key === 'versions'
        ? fmtFamily(asSuite(t).family)
        : key === 'modes'
          ? modeLabel(t)
          : key === 'takes'
            ? t.view
              ? viewLabel(t.view)
              : recordingLabel(t)
            : key === 'signers'
              ? 'Signer ' + t.signer
              : t.side;
    const msg = hiddenRef
      ? text(label(t))
      : key === 'pair'
        ? compare(t.text, clips.find((x) => x.side !== t.side).text)
        : text(t.text);
    return `<span class="tag neutral">${text(name)}</span><strong>${msg}</strong>`;
  };
  const switcher =
    Object.keys(options).length > 1
      ? segments('watch-group', Object.fromEntries(Object.keys(options).map((k) => [k, names[k]])), key)
      : '';
  dialog(
    'Synchronized comparison · ' + text(openTask.pair.toUpperCase()),
    switcher + monitorMarkup(clips, { caption, icon }),
  );
  $('#dialog').classList.add('monitor-dialog');
  closeMonitor = attachMonitor(
    $('#dialog .monitor'),
    clips,
    {
      ...prefs,
      relative: key === 'modes' || key === 'signers' || (key === 'takes' && !!openTask.view),
      previewAt: !hiddenRef && clips[0].source === 'public' ? 0.53 : 0,
    },
    icon,
  );
  $('#dialog .monitor .controls [data-sync="toggle"]').focus({ preventScroll: true });
}

function renderContrast(t, pair) {
  const gap = durationGap(pair.A, pair.B);
  const mixed = pair.A.fps !== pair.B.fps;
  const frameCount = (clip) => clip.frames + ' frames' + (mixed ? ' · ' + clip.fps + ' fps' : '');
  return `<section class="panel contrast">
    <div class="section-title"><h2>${icon('git-compare-arrows')}${text(asSuite(t).contrast || 'Minimum difference pair')}</h2>${getAction('watch', 'play', 'Synchronized comparison', 'link')}</div>
    <div class="alternatives">${['A', 'B']
      .map((side) => {
        const item = pair[side],
          other = pair[side === 'A' ? 'B' : 'A'];
        return `<a href="${taskLink(item)}" class="alternative" ${item.name === t.name ? 'aria-current="true"' : ''}>
        <span class="letter mono">${side}</span>
        <span>${hiddenRef ? 'Click to view sample ' + side : compare(item.text, other.text)}</span>
        ${icon(item.name === t.name ? 'circle-check' : 'chevron-right')}
      </a>`;
      })
      .join('')}</div>
    <div class="pair-time">${gap != null ? `${icon('film')} <span>A ${frameCount(pair.A)}</span><span>B ${frameCount(pair.B)}</span><span>${gap < 1e-6 ? 'Same-length' : 'Difference ' + gap.toFixed(2) + ' s'}</span>` : ''}</div>
    <div class="line"></div>
    <div class="section-title facts-title"><h2>Reference fact</h2>${hiddenRef ? '' : getAction('reference', 'braces', 'JSON', 'link mono')}</div>
    ${hiddenRef ? empty('Reference answer hidden', 'Click eye icon to show.', 'eye-off') : factList(t)}
  </section>`;
}
function taskHistory(t) {
  const runs = data.runs
    .filter((r) => r.suite === t.suite && (t.name in r.outcomes || t.name in r.active))
    .sort((a, b) => Number(a.track === 'control') - Number(b.track === 'control'));
  if (!runs.length) return empty('No run records yet', 'Copy the trial command from the Harbor configuration panel.', 'activity');
  return `<div class="table-scroll"><table class="history"><thead><tr><th>Experiment / model</th><th>Track</th><th>This problem’s result</th><th>Pair accuracy</th><th>Start time</th><th></th></tr></thead>
    <tbody>${runs
      .map(
        (
          r,
        ) => `<tr><td><a class="row-link" href="${jobLink(r, t)}"><strong>${text(jobName(r))}</strong><small class="mono">${text(r.id)}</small></a></td>
    <td>${trackTag(r)}</td><td>${tag(r.outcomes[t.name] || r.active[t.name])}</td>
    <td class="num">${r.report?.complete ? pct(r.report.overall.pair.accuracy) : '—'}</td><td class="muted">${date(r.started_at)}</td>
    <td><a class="link" href="${jobLink(r, t)}">Review ${icon('arrow-up-right')}</a></td></tr>`,
      )
      .join('')}</tbody></table></div>`;
}
function executable(t) {
  const s = asSuite(t);
  if (!publicFamilies.includes(s.family) || s.source === 'human') return '';
  return `.venv/bin/harbor run -p ${s.family}/${t.split}/${t.name} -a oracle -k 1`;
}
function keyValues(obj) {
  return `<dl class="keys">${Object.entries(obj)
    .map(([k, v]) => `<div><dt>${text(k)}</dt><dd>${display(v)}</dd></div>`)
    .join('')}</dl>`;
}
function companions(t) {
  const available = relatedVideos(t, data.tasks);
  const set = available.modes ? 'modes' : available.takes ? 'takes' : '';
  if (!set) return '';
  return `<div class="companions">
    <span>${set === 'modes' ? 'Same message' : t.view ? 'Signer ' + text(t.signer) : 'Same content'}</span>
    ${available[set].map((row) => `<a href="${taskLink(row)}" ${row.name === t.name ? 'aria-current="true"' : ''}>${set === 'modes' ? icon(glyph[row.mode]) + text(modeLabel(row)) : text(row.view ? viewLabel(row.view) : recordingLabel(row))}</a>`).join('')}
    <button class="link" data-action="watch-group" data-value="${set}">${icon('play')}${set === 'modes' ? 'Sync three clips' : t.view ? 'Two views' : 'Side-by-side recording'}</button>
    ${available.signers ? `<button class="link" data-action="watch-group" data-value="signers">Different signers</button>` : ''}</div>`;
}
const hasRounds = (s) => !hasViews(s) && group(s).some((t) => t.take > 1);
async function taskTabs(t) {
  if (tab === 'references' && t.source !== 'public') tab = 'history';
  const count = data.runs.filter(
    (r) => r.suite === t.suite && (t.name in r.outcomes || t.name in r.active),
  ).length;
  $('#task-tabs').innerHTML = segments(
    'task-tab',
    {
      history: `Same-task experiment <span>${count}</span>`,
      prompt: 'Task description',
      ...(t.source === 'public' ? { references: 'Source and scoring' } : {}),
      config: 'Harbor Configuration',
    },
    tab,
    'underline',
  );
  const body = $('#task-body');
  if (tab === 'history') {
    body.innerHTML = taskHistory(t);
    return;
  }
  body.innerHTML = '<div class="loading"><span class="spinner"></span></div>';
  try {
    if (!detailsCache.has(t.name)) detailsCache.set(t.name, await load('/api/tasks/' + t.name));
    const d = detailsCache.get(t.name);
    if (!body.isConnected || tab === 'history') return;
    if (tab === 'references') {
      body.innerHTML = creditsPanel(t, asSuite(t), d, hiddenRef, { icon, text });
    } else if (tab === 'prompt') {
      body.innerHTML = `<div class="padded"><div class="section-title"><h3>${icon('file-text')}instruction.md</h3>${getAction('copy-instruction', 'copy', 'Copy problem statement', 'link')}</div>${snippet(d.instruction)}</div>`;
    } else {
      const cmd = executable(t);
      body.innerHTML = `<div class="padded">
        ${keyValues({ 'Task id': 'motion2meaning/' + t.name, 'Harbor Schema': d.schema, 'Resources': d.resources.cpus + ' CPU · ' + d.resources.memory_mb + ' MB RAM · ' + d.resources.storage_mb + ' MB Disk', 'Network': d.resources.network_mode, 'Independent validation': d.verifier_mode, 'Time limit': `Agent ${d.agent_timeout} Sec · verify ${d.verifier_timeout} s`, 'Input file': '/app/input.mp4 · ' + (d.bytes / 1024).toFixed(1) + ' KiB', 'Output file': '/app/output/answer.json', ...(d.media ? { 'Video specifications': `${d.media.width} × ${d.media.height} · ${d.media.fps} fps · ${d.media.frames} frames` } : {}), 'Video SHA-256': t.sha256, 'Harbor Task summary': d.digest })}
        ${d.audit ? `<h3>${icon('scan-line')} Pixel audit</h3>${keyValues({ 'Total frames': d.audit.frames, 'Pen shaft frame count': d.audit.contacts, 'Recognize strokes': d.audit.detected_strokes + ' / ' + d.audit.strokes, 'State error': d.audit.contact_errors + ' frames', 'Average localization deviation': d.audit.mean_error_px + ' px' })}` : ''}
        ${cmd ? `<div class="section-title"><h3>${icon('terminal')} use Oracle Run a single question</h3>${getAction('copy-run', 'copy', 'Copy command', 'link')}</div>${snippet(cmd)}` : ''}</div>`;
    }
  } catch {
    if (body.isConnected) body.innerHTML = empty('Unable to retrieve problem statement', 'Please refresh and retry.', 'circle-alert');
  }
}
function renderTasks(id) {
  if (id) {
    const blind = whichPage().params.get('blind') === '1';
    if (blind !== hiddenRef) {
      hiddenRef = blind;
      prefs.overlay = !blind;
    }
  }
  let t = byId.get(id || lastTask);
  if (!t) {
    if (id) toast('Task not found, switched to current split');
    const suite = cohort(family, selectedSplit) || data.suites[0];
    t = group(suite).sort(sortTask)[0];
  }
  if (
    family !== asSuite(t).family ||
    (modeFilter && modeFilter !== t.mode) ||
    (dimFilter && dimFilter !== t.dimension)
  )
    modeFilter = dimFilter = query = '';
  family = asSuite(t).family;
  selectedSplit = t.split;
  lastTask = t.name;
  openTask = t;
  canonicalRoute(taskLink(t));
  const pair = pairsIn(asSuite(t)).find((p) => p[t.side].name === t.name);
  document.title = `${label(t)} · Tasks · Motion2Meaning`;
  main.innerHTML = `<div class="workspace ${compact ? 'compact' : ''}">
    ${taskRail()}
    <section class="work-area">
      <div class="crumbs"><div>${getAction('directory', 'panel-left', 'Table of Contents', 'link mobile-dir')}
        <span>${splitName(t.split)}</span>${icon('chevron-right')}<span>${dims[t.dimension][0]}</span>${icon('chevron-right')}<b class="mono">${text(identifier(t))}</b></div>
        <div class="pager">${iconBtn('previous', 'chevron-left', 'Previous pair')}<span id="pair-pos" class="mono"></span>${iconBtn('next', 'chevron-right', 'Next pair')}</div>
      </div>
      <div class="page-title task-title"><div>
        <h1>${hiddenRef ? text(label(t)) : text(t.text)}</h1>
        <span class="tag subtag">${icon(glyph[t.mode])}${text(modeLabel(t))}</span>
        <span class="tag plain">${text(stimulus(t))}</span>
      </div><div class="actions">${iconBtn('hide-ref', hiddenRef ? 'eye-off' : 'eye', hiddenRef ? 'Show reference answer' : 'Hide reference answer')}${iconBtn('copy-link', 'link', 'Copy task link')}</div></div>
      ${companions(t)}<div class="lesson">${playerMarkup(t)}${renderContrast(t, pair)}</div>
      <section class="panel task-bottom"><div id="task-tabs"></div><div id="task-body"></div></section>
    </section></div>`;
  fillPairs(true);
  taskTabs(t);
  prefs.preview = !hiddenRef;
  removePlayer = attachPlayer(t, prefs);
}

// Runs and trial inspection
function runRail() {
  return `<aside class="rail" id="rail" aria-label="Experiment directory">
    <div class="rail-head">
      <div class="section-title"><h2>Runs <span class="counter" id="runs-count">${data.runs.length}</span></h2>${iconBtn('collapse', 'panel-left-close', 'Collapse directory')}</div>
      ${select('run-scene', 'Filter by scene', { '': 'All scenes', ...Object.fromEntries(familiesIn(data).map(([s]) => [s.family, fmtFamily(s.family)])) }, runScene, 'family')}
      ${search('search-runs', 'Search model or experiment name', runQuery)}
      ${segments('run-track', { '': 'All', ...tracks }, runTrack, 'splits runs-split')}
    </div><div class="rail-scroll runs-scroll" id="run-list"></div>
    <div class="rail-foot">${icon(offline ? 'archive' : 'refresh-cw')}<span>${offline ? 'Offline snapshot · Experiment archive' : 'Local recording · auto-refresh'}</span>${iconBtn('guide', 'circle-help', 'View instructions')}</div>
    </aside>`;
}
function fillRuns() {
  const jobs = data.runs.filter(
    (r) =>
      (!runScene || asSuite(r).family === runScene) &&
      (!runTrack || r.track === runTrack) &&
      [r.id, r.model, r.agent, method(r), fmtFamily(asSuite(r).family), splitName(asSuite(r).split)]
        .join(' ')
        .toLowerCase()
        .includes(runQuery.trim().toLowerCase()),
  );
  $('#runs-count').textContent = jobs.length;
  $('#run-list').innerHTML =
    jobs
      .map(
        (r) => `<a class="run-card" href="${jobLink(r)}" ${r.id === openRun?.id ? 'aria-current="true"' : ''}>
    <div>${stateTag(r)}<span class="tiny">${date(r.started_at)}</span></div>
    <strong title="${text(r.id)}">${text(r.id)}</strong>
    <div><span>${tracks[r.track]} · ${text(fmtFamily(asSuite(r).family))} · ${splitName(asSuite(r).split)}</span><span class="mono">${r.done} / ${r.total}</span></div>
    ${percentBar(r.done / r.total, r.state)}
  </a>`,
      )
      .join('') || empty('No-match experiment', 'Adjust filtering or run new Harbor Assignment.', 'activity');
}
const stat = (label, value, hint = '') =>
  `<div class="stat"><label>${label}</label><strong>${value}</strong>${hint ? `<small>${hint}</small>` : ''}</div>`;
function orderRun(run) {
  const seen = new Map(run.trials.map((t) => [t.name, t]));
  return run.planned
    .map((k) => byId.get(k))
    .sort(sortTask)
    .map((item) => ({
      item,
      trial: seen.get(item.name),
      status:
        run.outcomes[item.name] || run.active[item.name] || (run.state === 'running' ? 'pending' : 'missing'),
    }));
}
function wallClockTimeline(run) {
  const active = run.trials
    .filter((t) => t.started_at && t.finished_at)
    .sort((a, b) => Date.parse(a.started_at) - Date.parse(b.started_at));
  if (!active.length) return '';
  const start = Date.parse(active[0].started_at),
    end = Math.max(...active.map((t) => Date.parse(t.finished_at)));
  const width = end - start;
  if (!Number.isFinite(width) || width <= 0) return '';
  const position = (stamp) => (100 * (Date.parse(stamp) - start)) / width;
  const block = (item, css, title) => {
    if (!item.started_at || !item.finished_at) return '';
    const left = position(item.started_at),
      span = position(item.finished_at) - left;
    if (!Number.isFinite(span) || span < 0) return '';
    return `<i class="${css}" title="${text(title)} · ${time((span * width) / 100000)}" style="left:${left.toFixed(5)}%;width:${span.toFixed(5)}%"></i>`;
  };
  const clock = (stamp) => new Date(stamp).toLocaleTimeString('en-US', { hour12: false });
  return `<details class="wall-time">
    <summary>Parallel timeline <span>Concurrent upper limit ${display(run.concurrency)} · ${active.length} Completed</span></summary>
    <div class="wall-key"><span><i></i>Prepare and switch</span><span><i></i>Model executes</span><span><i></i>Independent validation</span></div>
    <div class="wall-scroll">
      <div class="wall-row wall-labels"><span>Task</span><div><span>${clock(start)}</span><span>${clock(end)}</span></div><span>Duration</span></div>
      ${active
        .map((t) => {
          const task = byId.get(t.name),
            desc = identifier(task) + (asSuite(task).coverage === 'all' ? ' ' + task.mode : '');
          return `<a class="wall-row" href="${jobLink(run, task)}" title="${text(desc)} · ${clock(t.started_at)} – ${clock(t.finished_at)}">
          <span>${text(desc)}</span>
          <div>${block(t, 'base', desc)}${['agent_execution', 'verifier'].map((k) => block(t.phases[k] || {}, k, phases[k])).join('')}</div>
          <span>${(t.seconds ?? 0).toFixed(1)} s</span>
        </a>`;
        })
        .join('')}
    </div>
    <p class="tiny">Click a row to view the item, ordered by start time. Timeline spans from first trial start to last trial completion..</p>
  </details>`;
}

const fieldKinds = { match: 'Consistent', missing: 'Missing entry', extra: 'Add more', wrong: 'Invalid value' };
const axes = {
  by_dimension: 'Type of change',
  by_mode: 'Modality',
  by_role: 'Collection round',
  by_view: 'Camera angle',
  by_signer: 'Signer',
};
function groupsFor(run, stats) {
  const keys = { '': 'All samples' };
  for (const item of run.planned.map((id) => byId.get(id)).sort(sortTask)) {
    keys['by_dimension/' + item.dimension] = dims[item.dimension][0];
    if (asSuite(item).coverage === 'all') keys['by_mode/' + item.mode] = modes[item.mode];
    if (item.view) {
      keys['by_signer/' + item.signer] = groupLabel('by_signer', item.signer);
      keys['by_view/' + item.view] = viewLabel(item.view);
    }
    if (hasRounds(asSuite(item)))
      keys['by_role/' + item.mode + '-' + item.take] = modes[item.mode] + ' · No. ' + item.take + ' round';
  }
  if (stats)
    for (const row of stats.rows) keys['by_target/' + row.value] = 'Reference' + stats.field + ' · ' + row.value;
  return keys;
}
const pairLabels = {
  both: 'Both correct',
  a_only: 'Only A All correct',
  b_only: 'Only B All correct',
  neither: 'Both wrong',
  invalid: 'At least one question has invalid format',
  unavailable: 'Missing submission',
};
const patternLabels = {
  same: 'Two questions, one answer',
  swapped: 'Two questions reversed',
  correct_order: 'All targets are correct',
  other: 'Other different values',
  absent: 'Missing ground truth',
};
const inspectable = (run) => run.track !== 'control' || run.agent === 'm2m-board-left-control';

function filtersFor(run, stats) {
  const options = {
    '': 'All experiments',
    pass: 'All correct',
    loss: 'Not passed',
    invalid: 'Invalid format',
    miss: 'Fact error',
    error: 'Anomaly',
  };
  const d = run.report?.diagnostics;
  if (d && inspectable(run)) {
    const limited = run.trials.filter(atOutputLimit).length;
    if (limited) options['output-limit'] = 'Output reached limit · ' + limited + ' tasks';
    if (d.contrasts) {
      for (const [k, n] of Object.entries(d.contrasts.outcomes))
        if (n && k !== 'unavailable') options['pair/' + k] = 'A/B · ' + pairLabels[k];
      for (const [k, n] of Object.entries(d.contrasts.target_patterns))
        if (n) options['pattern/' + k] = 'Target field · ' + patternLabels[k];
    }
    if (d.transcripts)
      Object.assign(options, { read: 'Original text consistent', schema: 'Text pair format error', fact: 'Text pair fact error' });
    for (const [k, n] of Object.entries(d.format_failures)) if (n) options['format/' + k] = failures[k] || k;
    for (const [field, counts] of Object.entries(d.fact_fields)) {
      for (const [k, n] of Object.entries(counts))
        if (n) options['field/' + field + '/' + k] = field + ' · ' + fieldKinds[k];
    }
  }
  if (stats)
    for (const { value, total } of stats.predictions)
      options['answer/' + value] = `Response“${value}” · ${total} tasks`;
  return options;
}
function fieldReport(d) {
  const fields = Object.entries(d.fact_fields);
  const errors = Object.entries(d.format_failures);
  if (!fields.length && !errors.length) return '';
  const pick = (kind, n, title, label = n) =>
    n
      ? `<button data-action="select-diagnosis" data-value="${text(kind)}" title="${text(title)}" aria-label="${text(title)}">${text(label)}</button>`
      : '<span class="tiny">0</span>';
  const misses = ([field, counts]) => counts.extra + counts.missing + counts.wrong;
  const total = fields.reduce((n, entry) => n + misses(entry), 0);
  return `<details class="field-report">
    <summary>Field and format diagnosis <span class="tiny">${total} Field discrepancy · ${errors.reduce((n, [, v]) => n + v, 0)} Cannot compare</span></summary>
    ${errors.length ? `<div class="format-counts">${errors.map(([k, n]) => pick('format/' + k, n, failures[k] + ', ' + n + ' records', failures[k] + ' · ' + n)).join('')}</div>` : ''}
    ${
      fields.length
        ? `<p class="tiny">Only count derivable and properly formatted ${d.graded_facts} One submission, normalized according to scoring rules. A single submission may have multiple discrepancies. Click number to filter samples.</p>
    <div class="table-scroll"><table><thead><tr><th>Field</th>${Object.values(fieldKinds)
      .map((k) => `<th>${k}</th>`)
      .join('')}</tr></thead><tbody>
      ${fields
        .sort((a, b) => misses(b) - misses(a))
        .map(
          ([field, counts]) =>
            `<tr><td>${text(field)}</td>${Object.entries(fieldKinds)
              .map(
                ([k, kind]) =>
                  `<td>${pick('field/' + field + '/' + k, counts[k], field + ' · ' + kind + ' ' + counts[k] + ' records')}</td>`,
              )
              .join('')}</tr>`,
        )
        .join('')}
    </tbody></table></div>`
        : ''
    }
  </details>`;
}
function pairBreakdown(d) {
  if (!d) return '';
  const blocks = (counts, labels, kind) =>
    Object.entries(counts)
      .map(([k, n]) => {
        const label = labels[k];
        const state =
          n && k !== 'unavailable'
            ? `data-action="select-diagnosis" data-value="${kind}/${k}" aria-label="${label} · Filter this ${n} Responses from both sides" title="Filter this ${n} Responses from both sides"`
            : 'disabled';
        return `<button ${state}>${label} <b>${n}</b></button>`;
      })
      .join('');
  const patterns = d.target_patterns;
  const note = d.comparable_targets
    ? `Same target value ${patterns.same} / ${d.comparable_targets} Yes · wrong answer ${patterns.swapped} pairs`
    : 'No comparable target value';
  return `<details class="paired-diagnosis"><summary>A/B Answer analysis <span>${note}</span></summary>
    <h4>Question scoring · total ${d.n} pairs</h4>
    <div class="diagnostic-nums">${blocks(d.outcomes, pairLabels, 'pair')}</div>
    <p>First filter out pairs missing submission or invalid format, then distinguish A, B Are all correct. Click numbers to view both submissions side by side.</p>
    <h4>Target field · ${d.comparable_targets} Comparable</h4>
    <div class="diagnostic-nums">${blocks(patterns, patternLabels, 'pattern')}</div>
    <p>Compare two valid responses. Same answer to both questions indicates identical target fields; swapped answers indicate exact exchange. A, B Ground truth. missing ground truth listed separately. when ground truth is correct, other facts may still be erroneous.</p>
  </details>`;
}

function contrastPeer(run, trial) {
  const pair = trial?.contrast;
  if (!pair || !inspectable(run) || pair.outcome === 'unavailable') return '';
  const peer = byId.get(pair.peer);
  if (!peer) return '';
  const filter = trialFilter.startsWith('pair/') || trialFilter.startsWith('pattern/') ? trialFilter : '';
  const href = trialHash(jobLink(run, peer), filter, inGroup(peer, scope) ? scope : '');
  return `<div class="paired-peer"><span>${pairLabels[pair.outcome]}${pair.pattern ? ' · ' + patternLabels[pair.pattern] : ''}</span>
    <a class="link" href="${text(href)}">View ${peer.side} Side submission ${icon('arrow-right-left')}</a></div>`;
}

function referenceGroups(run, entries) {
  if (!run.report?.complete || !inspectable(run) || asSuite(run).source !== 'public') return null;
  return targetGroups(entries || orderRun(run));
}

function targetReport(run) {
  const report = referenceGroups(run);
  if (!report) return '';
  const { field, rows, predictions } = report;
  const answered = predictions.reduce((n, p) => n + p.total, 0);
  const frequent = predictions.slice(0, 5).map(({ value, total, match }) => {
    const label = `Response“${value}”of ${total} Question in, ${field} Hit ${match} tasks`;
    return `<button data-action="select-diagnosis" data-value="answer/${text(value)}" aria-label="${text(label)}" title="${text(label)}">
        <b>${text(value)}</b>${total} Hit ${match}</button>`;
  });
  const row = ({ value, total, match, wrong, invalid, missing, errors }) => {
    const cell = (count, filter, hint, content = count) =>
      count
        ? `<button data-action="select-diagnosis" data-group="by_target/${text(value)}" data-value="${text(filter)}" aria-label="${text(value + ' · ' + hint + ' ' + count + ' tasks')}">${text(String(content))}</button>`
        : '0';
    const fieldCell = (count, kind) => cell(count, 'field/' + field + '/' + kind, fieldKinds[kind]);
    const mistakes = errors
      .slice(0, 3)
      .map(([answer, n]) => cell(n, 'answer/' + answer, `Answer completed“${answer}”`, `${answer} × ${n}`))
      .join('');
    return `<tr><td>${cell(total, '', 'View all', value)}</td><td>${total}</td>
      <td>${fieldCell(match, 'match')}</td><td>${fieldCell(wrong, 'wrong')}</td>
      <td>${fieldCell(missing, 'missing')}</td><td>${cell(invalid, 'invalid', 'Invalid format')}</td>
      <td><div class="mistakes">${mistakes || '—'}</div></td></tr>`;
  };
  return `<details class="target-report">
    <summary>By reference ${text(field)} Review <span>${rows.length} possible values · ${run.total} tasks</span></summary>
    ${
      answered
        ? `<p>Yes ${answered} Format valid and filled“${text(field)}”, Normalized yield a total of ${predictions.length} This response.${predictions.length > 5 ? 'The following are the five most common ones. All responses can be viewed in the experiment screening..' : 'Click to answer to view corresponding submission.'}</p>
          <div class="frequent-answers">${frequent.join('')}</div>`
        : `<p>No format valid and filled“${text(field)}”The answer.</p>`
    }
    <p class="tiny">Only look“${text(field)}”This. Click reference or digit to filter submit. Click common errors to constrain both reference and answer, up to three per line.</p>
    <div class="table-scroll"><table>
      <thead><tr><th>Reference ${text(field)}</th><th>Number of questions</th><th>Hit</th><th>Wrong answer</th><th>Missing entry</th><th>Invalid format</th><th>Common wrong answers</th></tr></thead>
      <tbody>${rows.map(row).join('')}</tbody>
    </table></div>
  </details>`;
}

function diagnostics(run) {
  const d = run.report?.diagnostics;
  if (!d || !inspectable(run)) return '';
  return `<div class="diagnostic">
    ${
      d.transcripts
        ? `<div class="diagnostic-head"><h3>${icon('scan-text')} Original transcription diagnosis</h3><span class="tiny">Read ${d.artifacts} Transcript submission ${d.text_only_cer != null ? ' · Decoupled format CER ' + pct(d.text_only_cer) : ''}${d.fenced_recoverable_valid ? ' · Go to fence recoverable ' + d.fenced_recoverable_valid + ' Pair accuracy ' + d.fenced_recoverable_exact + ' files)' : ''} · Not ranked</span></div>
      <div class="diagnostic-nums">
        <button data-action="select-diagnosis" data-value="read">${icon('check-check')} Only text consistency <b>${d.text_only_exact}</b></button>
        <button data-action="select-diagnosis" data-value="schema">Text pairs, format error <b>${d.text_exact_but_invalid}</b></button>
        <button data-action="select-diagnosis" data-value="fact">Text pair, fact wrong <b>${d.text_exact_but_wrong_facts}</b></button>
      </div>`
        : ''
    }
    ${crossedMarkup(run, modes, pct)}
    ${pairBreakdown(d.contrasts)}
    ${targetReport(run)}
    ${fieldReport(d)}
  </div>`;
}
function trialCaption(item) {
  if (item.view) return `<small>${text(recordingLabel(item))}</small>`;
  const s = asSuite(item);
  if (s.coverage !== 'all' && !hasRounds(s)) return '';
  return `<small>${text(modeLabel(item))}${hasRounds(s) ? ' · ' + text(recordingLabel(item)) : ''}</small>`;
}

function jointResults(run) {
  const dual = hasViews(asSuite(run));
  if (!dual && asSuite(run).coverage !== 'all') return '';
  const groups = (dual ? viewsOf : triadsOf)(orderRun(run));
  const done = groups.filter((g) => g.done);
  const correct = done.filter((g) => g.passed === g.entries.length).length;
  const joint = run.report?.complete ? run.report.overall[dual ? 'two_view' : 'three_way'] : null;
  const summary = joint
    ? `${correct} / ${joint.n} All correct · ${pct(joint.accuracy)}`
    : `Evaluated ${done.length} / ${groups.length} groups`;
  const title = (item) =>
    text(
      label(item) +
        (dual ? ' · Signer ' + item.signer : hasRounds(asSuite(item)) ? ' · No. ' + item.take + ' round' : ''),
    );
  function result(entry) {
    if (!entry) return '<td>—</td>';
    const { item, trial, status } = entry;
    const value = trial?.facts?.[item.target];
    const heading = modeLabel(item) + ' · ' + identifier(item) + ' · ' + outcomes[status];
    return `<td><a class="joint-result" href="${jobLink(run, item)}" title="${text(heading)}" aria-label="${text(heading)}">${tag(status)}${value != null ? `<span>${text(value)}</span>` : ''}</a></td>`;
  }
  return `<details class="joint-table">
    <summary>${dual ? 'Two views' : 'All three'} Joint review <span>${summary}</span></summary>
    <div class="tiny">${dual ? 'Handshape and meaning pairing, submitted from two perspectives independently.' : 'Submit the same message three times.'} Each column shows the result and normalized key fields. Click result to view submission and rating.</div>
    <div class="table-scroll"><table><thead><tr><th>Reference message</th>${dual ? '<th>Front</th><th>Left</th>' : '<th>Lip reading</th><th>Writing</th><th>Sign language</th>'}<th>Total correct questions</th></tr></thead>
    <tbody>${groups
      .map(
        ({ item, entries, done, passed }) => `<tr>
      <td><a href="${taskLink(item)}" class="row-link"><strong>${text(item.text)}${icon('arrow-up-right')}</strong><small>${title(item)}</small></a></td>
      ${entries.map(result).join('')}
      <td>${done ? `<b>${passed} / ${entries.length}</b>` : '—'}</td>
    </tr>`,
      )
      .join('')}</tbody></table></div>
  </details>`;
}
function exampleControl(run) {
  const c = run.example_control;
  if (!c)
    return run.agent === 'm2m-board-left-control'
      ? '<div class="notice">Development control. Both instances of “right” in the example change to “left”. Compare the two runs after they finish and the inputs pass verification. This control is unranked.</div>'
      : '';
  const changes = {
    invalid: 'Invalid format',
    absent: 'Missing direction',
    same: 'Same',
    right_to_left: 'Right → Left',
    left_to_right: 'Left → Right',
    other: 'Other changes',
  };
  const results = new Map(c.rows.map((r) => [r.name, r]));
  const direction = (item, row, key) => {
    const value = row[key] || '—';
    const hint = `${identifier(item)} · Example ${key === 'original' ? 'Right' : 'Left'} · Response ${value}`;
    return `<td><a class="joint-result" href="${jobLink({ id: c[key] }, item)}" aria-label="${text(hint)}">${text(value)} ${icon('arrow-up-right')}</a></td>`;
  };
  const rows = orderRun(run)
    .map(({ item }) => {
      const row = results.get(item.name);
      return `<tr>
      <td><a class="link" href="${taskLink(item)}">${text(identifier(item))}</a></td>
      <td>${text(row.reference)}</td>
      ${direction(item, row, 'original')}${direction(item, row, 'mirrored')}
      <td>${changes[row.change]}</td>
    </tr>`;
    })
    .join('');
  return `<details class="joint-table">
    <summary>Example format control <span>${c.comparable} / ${c.n} Comparable · same direction ${c.changes.same} Right → Left ${c.changes.right_to_left} tasks</span></summary>
    <div class="tiny">Only the development example changes from “right” to “left” in both fields. Contact sheets, prompt differences and model settings were checked for every task. Select a direction to inspect the original answer. The modified run is unranked.</div>
    <div class="table-scroll"><table><thead><tr><th>Task</th><th>Reference direction</th><th>Example is right</th><th>Example is left</th><th>Change</th></tr></thead>
    <tbody>${rows}</tbody></table></div>
  </details>`;
}

function runCounts(run) {
  const report = run.report;
  const results = Object.values(run.outcomes);
  const n = results.length - run.errors;
  const correct = results.filter((x) => x === 'pass').length;
  const invalid = results.filter((x) => x === 'invalid').length;
  const pairCi = report?.diagnostics?.confidence_intervals?.pair?.clopper_pearson_95;
  const pairHint = report?.complete
    ? `${report.overall.pair.n} groups A/B` + (pairCi ? ` · Binomial 95% CI [${pct(pairCi[0])}, ${pct(pairCi[1])}]` : '')
    : 'Complete split statistics';
  return `<div class="panel run-summary">
    <div class="stat-grid">
      ${stat('Completed', `${run.done}<em> / ${run.total}</em>`, run.errors ? `${run.errors} Abnormality detected` : `Progress ${pct(run.done / run.total)}`)}
      ${stat('All facts correct', `${correct}<em> / ${n}</em>`, 'Rated samples')}
      ${stat('Valid format', `${n - invalid}<em> / ${n}</em>`, `${invalid} Invalid`)}
      ${stat('Pair accuracy', report?.complete ? pct(report.overall.pair.accuracy) : '—', pairHint)}
      ${stat('Average execution time', report?.agent_seconds_mean != null ? report.agent_seconds_mean.toFixed(2) + '<em> s</em>' : '—', `${report?.timed_trials || 0} Timer question`)}
      ${stat('Known cost', money(report?.cost_usd_observed), `${report?.priced_trials || 0} Costs included`)}
    </div>
    ${exampleControl(run)}
    ${jointResults(run)}
    ${diagnostics(run)}
    <div class="progress-head"><h3>Experiment progress</h3>
      <div class="legend">${['pass', 'miss', 'invalid', 'running', 'pending', 'error'].map((k) => `<span><i class="dot ${k}"></i>${outcomes[k]}</span>`).join('')}</div>
    </div>
    <div class="progress-cells" aria-label="Task jump">${orderRun(run)
      .map(
        ({ item, status }) =>
          `<a href="${jobLink(run, item)}" class="${status}" aria-label="${text(identifier(item))} ${text(modeLabel(item))} ${outcomes[status]}" title="${text(identifier(item))} · ${text(modeLabel(item))} · ${outcomes[status]}"></a>`,
      )
      .join('')}</div>
    ${wallClockTimeline(run)}
  </div>`;
}
function trialList(run, filtered, name) {
  $('#trial-count').textContent = filtered.length;
  $('#trial-list').innerHTML =
    filtered
      .map(
        ({
          item,
          status,
        }) => `<a href="${text(trialHash(jobLink(run, item), trialFilter, scope))}" class="trial-row" ${name === item.name ? 'aria-current="true"' : ''}>
    <span class="mono">${text(label(item))}</span>
    <span title="${text(item.text)}">${text(item.text)}${trialCaption(item)}</span>${tag(status)}
  </a>`,
      )
      .join('') || empty('No matching samples', 'Please adjust the above two filters.', 'filter');
  $$('.progress-cells a,.wall-row[href]').forEach((a) =>
    a.setAttribute('aria-current', String(Boolean(name) && a.hash.endsWith('/' + name))),
  );
}
function diffTable(t, trial) {
  const truth = trial.reference || t.facts;
  const answer = trial.facts || {};
  return `<div class="table-scroll"><table class="comparison"><thead><tr><th>Fact field</th><th>Reference answer</th><th>Submitted value</th><th>Match</th></tr></thead><tbody>
  ${uniq([...Object.keys(truth), ...Object.keys(answer)])
    .map((k) => {
      const ok = truth[k] === answer[k];
      return `<tr><td>${text(k)}${k === t.target ? '<small class="key-indicator">Variation item</small>' : ''}</td>
      <td>${display(truth[k])}</td><td class="${ok ? '' : 'bad'}">${display(answer[k])}</td>
      <td>${!trial.facts ? '—' : `<span aria-label="${ok ? 'Correct' : 'Error'}" class="${ok ? 'good' : 'bad'}">${icon(ok ? 'check' : 'x')}</span>`}</td></tr>`;
    })
    .join('')}</tbody></table></div>`;
}
function timing(trial) {
  const entries = Object.entries(trial.phases);
  if (!entries.length) return '';
  const start = new Date(trial.started_at).getTime();
  const width = Math.max(1, (trial.seconds || Math.max(...entries.map(([, p]) => p.seconds))) * 1000);
  return `<div class="timeline-head"><h3>${icon('workflow')} Execution process</h3><span>Total ${time(trial.seconds)}</span></div>
    <div class="gantt">${entries
      .map(([k, p]) => {
        const offset = Math.max(0, Math.min(100, ((new Date(p.started_at).getTime() - start) / width) * 100));
        return `<div><label>${phases[k]}</label><span class="track"><i class="${k}" style="margin-left:${offset}%;width:${Math.max(0.65, (p.seconds * 100000) / width)}%"></i></span><span class="mono">${time(p.seconds)}</span></div>`;
      })
      .join('')}</div>
    <p class="tiny">Blank intervals include container switching and file transfer. Only drawn in the figure Harbor Recording phase.</p>`;
}
function diagnosis(t, trial) {
  const m = trial.metrics;
  if (!m || trial.answer == null) return '';
  const d = trial.diagnostic || {};
  if (!m.valid) {
    const keys = d.unknown_keys?.length ? ' · ' + d.unknown_keys.join(' / ') : '';
    const cap = atOutputLimit(trial) ? '.Output reached limit (' + trial.output_tokens + ' tokens)' : '';
    const msg = (failures[d.failure] || 'Answer does not conform to problem constraints') + keys + cap;
    return `<div class="notice warn">${icon('circle-alert')}<span>${text(msg)}.Score formally as invalid.</span></div>
      ${d.text ? `<div class="transcripts"><div><label>Reference answer</label><span>${text(t.text)}</span></div><div><label>Original text</label><span>${text(d.text)} ${d.text_match ? '<small class="text-match">Transcription consistent</small>' : ''}</span></div></div>` : ''}`;
  }
  return `<div class="transcripts"><div><label>Reference answer</label><span>${text(t.text)}</span></div>
    <div><label>Submit text</label><span>${!canTranscribe(t.mode) ? text(trial.transcript) : compare(trial.transcript, t.text)}</span></div></div>
    ${diffTable(t, trial)}
    <div class="score-line"><span>Correct facts <b>${m.matches} / ${m.expected}</b></span><span>Key fields <b>${m.target_hit ? 'Hit' : 'Not matched'}</b></span>${canTranscribe(t.mode) ? `<span>Edit distance <b>${m.edits}</b></span>` : ''}</div>`;
}
function trialDetail(run, entry) {
  const { item: t, trial, status } = entry;
  const info = trial?.metadata || {},
    infer = info.inference || {},
    board = info.board,
    trace = info.trace || {};
  return `<article class="trial-detail">
    <div class="section-title"><h2><span class="mono">${text(identifier(t))}</span>${tag(status)}</h2>
    <a class="link" href="${taskLink(t)}">${icon('video')} Review task ${icon('arrow-up-right')}</a></div>
    ${
      !trial
        ? empty(
            outcomes[status],
            run.state === 'running' ? 'Auto-display submission and scoring.' : 'Incomplete trial results received.',
            'hourglass',
          )
        : `
      ${contrastPeer(run, trial)}
      <div class="trial-byline">${text(run.agent)} · ${info.classifier ? text(method(run)) + ' · ' + text(info.classifier.frames) + ' frames' : info.react ? `Sandbox multi-turn interaction · ${text(info.react.turns)} round · ${text(info.react.exec_calls)} Next execution` : info.video_requests ? 'Original video' : board?.tiles ? 'Temporal puzzle · ' + board.frames + ' Frame extraction ' + board.tiles + ' frames' : info.image_requests ? (info.stylus_tool === 'kinematics.py' ? 'Pen shadow trajectory' : 'Trajectory plot') : run.track === 'control' ? 'Packaging contrast' : 'Agent Execute'}${infer.sampled_frames && info.video_requests ? ` · Sampling ${text(infer.sampled_frames)} frames` : ''}${trace.frames ? ` · Decode ${text(trace.frames)} frames · ${text(trace.strokes)} pen` : ''}</div>
      ${info.calls?.length ? `<details><summary>Adapter call · ${info.calls.length} times · ${info.calls[0].transport === 'agy' ? 'CLI' : 'HTTP'}</summary>
        <p class="tiny">Summary of host-side requests and responses.CLI Number of video lip-reading requests as instructed, without independent verification of backend call count.</p>
        ${info.calls.map((c, i) => keyValues({ 'Round': i + 1, 'Request structural constraints': c.schema_requested ? 'Yes' : 'No', 'Operation': c.action, 'Exit code': c.exit_code, 'Request summary': c.request_sha256, 'Summary answer': c.response_sha256, 'Code summary': c.code_sha256, 'Tool result summary': c.observation_sha256, 'New image summary': c.image_sha256 })).join('')}</details>` : info.video_requests || info.image_requests || info.react ? '<p class="tiny">History records contain only adapter declarations and lack per-request summaries.</p>' : ''}
      ${trial.verified_image ? `<div class="trace-image ${board?.tiles ? 'board-image' : ''}"><button data-action="view-input" aria-label="Zoom in on model input" title="Zoom in on model input"><img src="${media('/api/input/' + info.media_sha256)}" alt="This model request’s ${board?.tiles ? 'Temporal puzzle' : 'Ink trace'}">${icon('maximize')}</button><span>${icon('badge-check')}${board?.tiles ? 'Left to right, top to bottom · ' : ''} Request image · Summary consistent</span></div>` : ''}
      ${trial.error ? `<div class="notice warn">${icon('circle-alert')} Exception occurred · ${text(trial.error)}</div>` : diagnosis(t, trial)}
      ${trial.answer != null ? `<details ${status === 'invalid' ? 'open' : ''}><summary>Original submission <span class="mono">answer.json</span></summary>${snippet(trial.answer || ' (Empty file)')}</details>` : ''}
      ${run.prompts?.[info.prompt_sha256] ? `<details><summary>Problem statement hint <span class="mono">SHA-256 Verified</span></summary>${snippet(run.prompts[info.prompt_sha256])}</details>` : ''}
      ${
        info.classifier
          ? `<details open class="classifier-info">
        <summary>Development split supervised model <span>${text(info.classifier.training_clips)} Segment training video</span></summary>
        <p>Fit on development split. At test time, read only the video, fixed weights, and category list.${info.classifier.bins === 1 ? 'Compute pixel-wise luminance and chroma variations across the entire video segment without using frame ordering.' : 'Add half, quarter, and other segment-wise deviations of relative mean values across the entire variation..'}</p>
        ${keyValues({ 'Number of categories': info.classifier.classes, 'Feature dimension': info.classifier.features, 'Top two gap': info.classifier.margin, 'Weight Summary': infer.revision?.slice(0, 12) })}
        <p>The gap is the linear score difference between the top two, not a confidence probability.</p>
      </details>`
          : ''
      }
      ${timing(trial)}
      <details><summary>Runtime Environment and Consumption</summary>
      ${keyValues({ 'Model': trial.model || trial.agent, 'Agent Version': trial.version, 'Harbor Version': run.harbor, 'Validation split': trial.verifier_mode, 'Input tokens': qty(trial.input_tokens), 'Output tokens': qty(trial.output_tokens), 'Output ceiling': infer.max_tokens ? qty(infer.max_tokens) + ' tokens' : null, 'Billing': money(trial.cost_usd), 'Inference engine': infer.runtime, 'Model revision number': infer.revision, 'Visual tokens': infer.visual_tokens, ...(infer.requested_fps ? { 'Target sampling rate': infer.requested_fps + ' fps', 'Maximum sampling': infer.max_frames + ' frames' } : {}), 'Prompt SHA-256': info.prompt_sha256, ...(board?.tiles ? { 'Image preprocessing': `${board.columns} × ${board.tiles / board.columns} Even-spaced framing` } : {}), 'Media SHA-256': info.media_sha256, 'Task summary': trial.digest })}</details>`
    }
    </article>`;
}
function showTrial(run, requested, auto = false, readURL = true) {
  const entries = orderRun(run);
  const stats = referenceGroups(run, entries);
  const choices = filtersFor(run, stats),
    groups = groupsFor(run, stats);
  if (readURL) {
    const { params } = whichPage();
    trialFilter = params.get('filter') || '';
    scope = params.get('scope') || '';
  }
  if (!Object.hasOwn(choices, trialFilter)) trialFilter = '';
  if (!Object.hasOwn(groups, scope)) scope = '';
  const { entry, items } = selectTrials(entries, requested, trialFilter, scope);
  canonicalRoute(trialHash(jobLink(run, entry?.item), trialFilter, scope));
  $('.trial-filters').innerHTML =
    select('scope', 'Sample grouping', groups, scope) + select('trials', 'Trial screening', choices, trialFilter);
  trialList(run, items, entry?.item.name);
  $('#trial-detail').innerHTML = entry
    ? trialDetail(run, entry)
    : `<div class="no-trials">${empty('No experiments in the selected range', 'View other samples or clear filter.', 'filter')}${getAction('reset-trials', 'rotate-ccw', 'Clear filters')}</div>`;
  const selected = $('.trial-row[aria-current]');
  if (selected && !auto) scrollList($('#trial-list'), selected);
}
function filterTrial(filter, group) {
  trialFilter = filter;
  scope = group;
  showTrial(openRun, whichPage().trial, false, false);
}
async function renderRuns(id, trial, seq, auto = false) {
  const selected =
    data.runs.find((r) => r.id === (id || lastRun)) ||
    data.runs.find((r) => r.state === 'running') ||
    data.runs.find((r) => r.eligible && asSuite(r).split === 'test') ||
    data.runs.find((r) => r.eligible) ||
    data.runs[0];
  if (!auto) {
    if (openRun?.id !== selected?.id) trialFilter = '';
    openRun = selected;
  }
  lastRun = selected?.id;
  document.title = `${selected?.id || 'Runs'} · Motion2Meaning`;
  const previousScroll = $('#run-list')?.scrollTop || 0;
  if (!auto) {
    main.innerHTML = `<div class="workspace ${compact ? 'compact' : ''}">${runRail()}<section class="work-area run-area">
      <div id="run-head"></div><div id="run-data"><div class="loading"><span class="spinner"></span>Read test…</div></div></section></div>`;
  }
  fillRuns();
  $('#run-list').scrollTop = previousScroll;
  if (!selected) {
    const sample = data.suites[0];
    const example =
      sample.source !== 'human' && publicFamilies.includes(sample.family)
        ? sample.family + '/' + sample.split
        : 'YOUR_SPLIT';
    $('#run-data').innerHTML =
      `<div class="panel">${empty('No experiment records', 'Run Harbor After, the assignment will appear here.', 'activity')}${snippet('.venv/bin/harbor run -p ' + example + ' -a oracle -k 1')}</div>`;
    return;
  }
  if (!auto) scrollList($('#run-list'), $('.run-card[aria-current]'));
  if (id && id !== selected.id) toast('This experiment does not exist, opening the latest record');
  const suite = asSuite(selected);
  const header = `<div class="crumbs"><div>${getAction('directory', 'panel-left', 'Table of Contents', 'link mobile-dir')}
    <span>Runs</span>${icon('chevron-right')}<span>${text(fmtFamily(suite.family))}</span>${icon('chevron-right')}${splitName(suite.split)}</div>
    <div class="actions">${iconBtn('copy-link', 'link', 'Copy experiment link')}${getAction('export-job', 'download', 'Export JSON')}</div></div>
    <div class="page-title"><div><h1>${text(selected.id)}</h1>${stateTag(selected)}</div></div>
    <div class="byline">${trackTag(selected)}<span>${text(jobName(selected))}</span><span title="${text(selected.agent)}">${text(method(selected))}</span><span>${sourceLabel(selected)} · Harbor ${text(selected.harbor)}</span>
    ${selected.report?.sampling ? `<span>${selected.report.sampling.requested_fps} fps · Most ${selected.report.sampling.max_frames} frames</span>` : ''}<span>${date(selected.started_at)} – ${selected.finished_at ? date(selected.finished_at) : 'In progress'}</span></div>`;
  if (!auto || $('#run-head').dataset.header !== header) {
    $('#run-head').innerHTML = header;
    $('#run-head').dataset.header = header;
  }
  try {
    const r = await load('/api/runs/' + encodeURIComponent(selected.id));
    if (seq !== generation) return;
    openRun = r;
    const opened = $$('#trial-detail details').map((x) => x.open);
    const pairOpen = $('.paired-diagnosis')?.open;
    const targetsOpen = $('.target-report')?.open;
    const targetsScroll = $('.target-report .table-scroll')?.scrollTop || 0;
    const fieldOpen = $('.field-report')?.open;
    const jointOpen = $('.joint-table')?.open;
    const jointScroll = $('.joint-table .table-scroll')?.scrollTop || 0;
    const wallOpen = $('.wall-time')?.open;
    const wallScroll = $('.wall-scroll')?.scrollTop || 0;
    const scroll = $('#trial-list')?.scrollTop || 0;
    $('#run-data').innerHTML =
      runCounts(r) +
      `<div class="panel inspector">
        <section class="trial-rail"><div class="section-title"><h2>Problem review <span class="counter" id="trial-count"></span></h2>
        ${getAction('reset-trials', 'rotate-ccw', 'Reset', 'link')}</div>
        <div class="trial-filters"></div>
        <div id="trial-list"></div></section>
        <div id="trial-detail"></div>
      </div>`;
    showTrial(r, trial, auto);
    if (!auto && (scope || trialFilter) && trial) $('.inspector')?.scrollIntoView({ block: 'start' });
    if (auto) {
      if (jointOpen && $('.joint-table')) {
        $('.joint-table').open = true;
        $('.joint-table .table-scroll').scrollTop = jointScroll;
      }
      if (targetsOpen && $('.target-report')) {
        $('.target-report').open = true;
        $('.target-report .table-scroll').scrollTop = targetsScroll;
      }
      if (pairOpen && $('.paired-diagnosis')) $('.paired-diagnosis').open = true;
      if (fieldOpen && $('.field-report')) $('.field-report').open = true;
      if (wallOpen && $('.wall-time')) {
        $('.wall-time').open = true;
        $('.wall-scroll').scrollTop = wallScroll;
      }
      $('#trial-list').scrollTop = scroll;
      $$('#trial-detail details').forEach((x, i) => (x.open = opened[i] ?? x.open));
    }
  } catch {
    if (seq === generation)
      $('#run-data').innerHTML = empty('Trial details unavailable', 'Refresh the data and retry.', 'circle-alert');
  }
}

// The overview and each cohort's table share the same ranking and CSV rules.
function matrixRoute(split = boardSplit, key = metric) {
  return '#/board/all?' + new URLSearchParams({ split, metric: key });
}
function renderMatrix() {
  if (!data.suites.some((s) => s.split === boardSplit)) boardSplit = data.suites[0].split;
  if (!data.suites.some((s) => s.split === boardSplit && supportsMetric(s, metric))) metric = 'pair';
  document.title = 'Ranking · All Scenarios · Motion2Meaning';
  canonicalRoute(matrixRoute());
  main.innerHTML = matrixMarkup(data, boardSplit, metric, {
    text,
    icon,
    fmtFamily,
    method,
    pct,
    jobName,
    jobLink,
    tracks,
    splitName,
    getAction,
    segments,
    select,
  });
}
function boardView() {
  const s = cohort(family, boardSplit) || data.suites.find((s) => s.family === family);
  boardSplit = s.split;
  const jobs = data.runs.filter((r) => r.suite === s.id);
  const available = rankTracks.filter((k) => k !== 'supervised' || jobs.some((r) => r.track === k));
  if (boardTrack !== 'all' && !available.includes(boardTrack)) boardTrack = 'all';
  const entries = jobs.filter((r) => r.eligible && ['all', r.track].includes(boardTrack));
  const excluded = jobs.filter((r) => !r.eligible);
  return { s, entries, excluded, available };
}
function ranked(rows) {
  return ordered(rows, metric, (r, k) => measure(r.report.overall, k));
}
function boardRows(track, rows, s) {
  const sorted = ranked(rows);
  const keys = Object.keys(measures).filter((k) =>
    k === 'two_view'
      ? hasViews(s)
      : k === 'three_way'
        ? s.coverage === 'all'
        : ['text_accuracy', 'cer'].includes(k)
          ? canTranscribe(s.coverage)
          : true,
  );
  return `<section class="panel board-table"><div class="section-title"><h2>
    <span class="square-icon ${track}">${icon(track === 'native' ? 'video' : track === 'supervised' ? 'layers' : 'workflow')}</span>
    ${tracks[track]} <span class="counter">${rows.length}</span></h2>
    <span class="minor">${track === 'native' ? 'One video request' : track === 'supervised' ? 'Fixed vocabulary · train only on development split' : 'Tools and code allowed'}</span></div>
    ${
      !rows.length
        ? empty('No complete results yet', 'The complete coverage of this episode and verified runs appear here.', 'hourglass')
        : `
    <div class="table-scroll"><table class="leaders"><thead><tr><th>Ranking</th><th>Model / Experiment</th>
    ${keys.map((k) => `<th class="${k === metric ? 'sorted' : ''}"><button data-action="metric" data-value="${k}">${measures[k]}${icon(k === metric ? (k === 'cer' ? 'arrow-up' : 'arrow-down') : 'arrow-up-down')}</button></th>`).join('')}
    <th>Valid format</th><th>Average duration</th><th>Known cost</th></tr></thead><tbody>
    ${sorted
      .map(({ run: r, rank }) => {
        const d = r.report.overall;
        return `<tr><td>${rows.length === 1 ? '<span class="tiny" title="One metric only">Baseline</span>' : `<span class="rank ${rank === 1 ? 'first' : ''}">${rank ?? '—'}</span>`}</td>
        <td><a class="row-link" href="${jobLink(r)}"><strong>${text(jobName(r))}${icon('arrow-up-right')}</strong><small>${text(method(r))} · ${text(r.id)}</small></a></td>
        ${keys.map((k) => `<td data-title="${measures[k]}" class="num ${k === metric ? 'sorted' : ''}">${pct(measure(d, k))}${k === 'pair' ? `<small>${Math.round(d.pair.n * d.pair.accuracy)} / ${d.pair.n} pairs</small>` : ['three_way', 'two_view'].includes(k) ? `<small>${Math.round(d[k].n * d[k].accuracy)} / ${d[k].n} records</small>` : ''}</td>`).join('')}
        <td data-title="Valid format">${d.valid} / ${d.n}</td><td data-title="Average duration">${r.report.agent_seconds_mean == null ? '—' : r.report.agent_seconds_mean.toFixed(2) + ' s'}</td>
        <td data-title="Known cost">${money(r.report.cost_usd_observed)}${r.report.priced_trials ? `<small>${r.report.priced_trials}/${d.n} tasks</small>` : ''}</td></tr>`;
      })
      .join('')}</tbody></table></div>`
    }
  </section>`;
}
function groupLabel(axis, key) {
  if (axis === 'by_dimension') return dims[key][0];
  if (axis === 'by_mode') return modes[key];
  if (axis === 'by_view') return viewLabel(key);
  if (axis === 'by_signer') return 'Signer ' + key;
  const [mode, take] = key.split('-');
  return modes[mode] + ' · No. ' + take + ' round';
}
function heatmap(entries, options) {
  const report = entries[0].report;
  const columns =
    breakdown === 'by_dimension'
      ? Object.keys(dims).filter((k) => report.by_dimension[k])
      : Object.keys(report[breakdown]).sort();
  const orderedRows = rankTracks.flatMap((track) => ranked(entries.filter((r) => r.track === track)));
  return `<section class="panel heat"><div class="section-title"><h2>${icon('layout-grid')}${axes[breakdown]} Split</h2>
    <div class="actions">${Object.keys(options).length > 1 ? select('breakdown', 'Dimensional breakdown', options, breakdown) : ''}
    ${select('metric', 'Breakdown metrics', Object.fromEntries(Object.entries(measures).filter(([k]) => entries.some((r) => measure(r.report.overall, k) != null))), metric)}</div></div>
    <div class="table-scroll"><table><thead><tr><th>Experiment</th>${columns.map((k) => `<th>${text(groupLabel(breakdown, k))}</th>`).join('')}</tr></thead>
    <tbody>${orderedRows
      .map(
        ({ run: r }) => `<tr><td><a class="row-link" href="${jobLink(r)}">${trackTag(r)}${text(r.id)}</a></td>
    ${columns
      .map((k) => {
        const d = r.report[breakdown][k],
          n = measure(d, metric);
        if (n == null) return '<td title="This group does not apply this metric">—</td>';
        const score = Math.min(1, metric === 'cer' ? Math.max(0, 1 - n) : n);
        const scope = breakdown + '/' + k;
        const first = group(asSuite(r))
          .sort(sortTask)
          .find((t) => inGroup(t, scope));
        const url = trialHash(jobLink(r, first), '', scope);
        const title =
          groupLabel(breakdown, k) +
          ' · ' +
          (metric === 'pair'
            ? Math.round(n * d.pair.n) + ' / ' + d.pair.n + ' pairs'
            : ['three_way', 'two_view'].includes(metric)
              ? Math.round(n * d[metric].n) + ' / ' + d[metric].n + ' records'
              : d.n + ' tasks') +
          ' · Click to filter this group';
        return `<td><a class="heat-cell" href="${text(url)}" aria-label="${text(r.id + ' · ' + title + ' · ' + pct(n))}" title="${text(title)}" style="--level:${Math.round(score * 100)}%;color:${score > 0.6 ? 'white' : '#204a3f'}">${pct(n)}</a></td>`;
      })
      .join('')}</tr>`,
      )
      .join('')}</tbody></table></div>
    <div class="heat-foot tiny">Click color block to view only this trial group. Deeper color indicates better performance.${metric === 'cer' ? ' Lower character error rate is better; over 100% is displayed in the lightest color.' : ''}</div>
  </section>`;
}
function renderBoard() {
  const { s, entries, excluded, available } = boardView();
  if (
    (['cer', 'text_accuracy'].includes(metric) && !canTranscribe(s.coverage)) ||
    (metric === 'three_way' && s.coverage !== 'all') ||
    (metric === 'two_view' && !hasViews(s))
  )
    metric = 'pair';
  const options = { by_dimension: axes.by_dimension };
  if (s.coverage === 'all' && metric !== 'three_way') options.by_mode = axes.by_mode;
  if (hasRounds(s) && metric !== 'three_way') options.by_role = axes.by_role;
  if (hasViews(s)) {
    if (metric !== 'two_view') options.by_view = axes.by_view;
    options.by_signer = axes.by_signer;
  }
  if (!Object.hasOwn(options, breakdown)) breakdown = 'by_dimension';
  const sections = boardTrack === 'all' ? available : [boardTrack];
  if (!$('#dialog.wide[open]')) canonicalRoute(boardRoute());
  document.title = 'Leaderboard · Motion2Meaning';
  main.innerHTML = `<div class="board">
    <div class="page-title"><div><a class="matrix-back" href="${matrixRoute()}">${icon('layout-grid')} All scenes</a><h1>Leaderboard</h1><span class="tag subtag">${datasetSource(s)}</span></div>
      <div class="actions">${getAction('dataset', 'info', 'Ranking rules')}${possibleLeft().length ? getAction('compare', 'git-compare-arrows', 'Ablation study') : ''}${entries.length ? getAction('csv', 'download', 'Export CSV', 'button primary') : ''}</div></div>
    <div class="board-filter">
      <div>${familySelect()}${splitSelect('board-split', boardSplit)}</div>
      ${segments('board-track', { all: 'All tracks', ...Object.fromEntries(available.map((k) => [k, tracks[k]])) }, boardTrack)}
      ${entries.length ? select('metric', 'Ranking metric', Object.fromEntries(Object.entries(measures).filter(([k]) => entries.some((r) => measure(r.report.overall, k) != null))), metric, 'small-sort') : ''}
    </div>
    <div class="dataset-line">${icon('layers')}<b>${text(fmtFamily(s.family))}</b><span>${text(s.language || modes[s.coverage])}</span>
      <span>${s.n} tasks · ${s.n / 2} pairs A/B</span><span class="mono" title="${s.id}">${s.id.slice(0, 10)}</span>
      <span class="right">${boardSplit === 'dev' ? 'Development split for debugging' : 'Rank independently per split'} · ${measures[metric]}${metric === 'cer' ? ' ↑' : ' ↓'}</span>
    </div>
    ${sections
      .map((track) =>
        boardRows(
          track,
          entries.filter((r) => r.track === track),
          s,
        ),
      )
      .join('')}
    ${entries.length ? heatmap(entries, options) : ''}
    ${
      excluded.length
        ? `<details class="panel excluded" open><summary>Not participated in the ranking experiment <span class="counter">${excluded.length}</span></summary>
      <div class="table-scroll"><table><thead><tr><th>Runs</th><th>Track</th><th>Progress</th><th>Reason</th><th>Status</th></tr></thead>
      <tbody>${excluded
        .map(
          (
            r,
          ) => `<tr><td><a href="${jobLink(r)}" class="row-link">${text(r.id)}${icon('arrow-up-right')}</a></td><td>${trackTag(r)}</td>
      <td>${r.done} / ${r.total}</td><td>${r.reasons.map((k) => reasons[k]).join('、')}</td><td>${stateTag(r)}</td></tr>`,
        )
        .join('')}</tbody></table></div>
    </details>`
        : ''
    }
    <div class="notice">${icon('info')}<span>Show once per run. Pair accuracy requires same modality, same turn. A, B Both questions fully fact-matched.${s.note ? text(s.note) : ''}${s.source === 'synthetic' ? 'Synthetic writing results validate only public datasets and do not reflect real-world lip-reading, handwriting, or sign language ability.' : ''}</span></div>
  </div>`;
}
function exportCSV() {
  const { s, entries } = boardView();
  const groups = [{ s, rows: cohortRows(s, entries, metric) }];
  download(
    `motion2meaning-${s.split}-${s.id.slice(0, 8)}.csv`,
    csvBody(groups, metric),
    'text/csv;charset=utf-8',
  );
}

let comparison = { left: '', right: '', filter: 'all' };
function boardRoute(options = {}) {
  const suite = boardView().s.id.slice(0, 12);
  return '#/board?' + new URLSearchParams({ suite, track: boardTrack, metric, breakdown, ...options });
}
function comparisonLink(task = '') {
  const { left, right, filter } = comparison;
  canonicalRoute(
    boardRoute({ left, right, ...(filter === 'all' ? {} : { filter }), ...(task ? { task } : {}) }),
  );
  $('#dialog').classList.add('wide');
  const close = $('#modal header [data-action="close"]');
  close.insertAdjacentHTML('beforebegin', iconBtn('copy-comparison', 'link', 'Copy comparison link'));
}
function openComparison(params) {
  const left = params.get('left'),
    right = params.get('right');
  if (!left && !right) return;
  const one = boardView().entries.find((r) => r.id === left);
  const other = data.runs.find((r) => r.id === right);
  const pairs = align(one, other, data.tasks);
  if (!pairs) {
    toast('No matching experiments found for these two cases. Please verify local data and split assignments.');
    return;
  }
  const chosen = params.get('filter'),
    task = params.get('task');
  const filter = ['left', 'right', 'both', 'neither', 'changed'].includes(chosen) ? chosen : 'all';
  comparison = { left, right, filter };
  if (task && pairs.some((p) => [p.A.task.name, p.B.task.name].includes(task))) readComparison(task);
  else compareDialog();
}
function possibleLeft() {
  const items = boardView().entries;
  const available = items.filter((r) => candidates(r, data.runs, data.tasks).length);
  // Prefer two configurations on the same track and same split.
  return available.sort((a, b) => {
    const hasPeer = (r) => available.some((other) => r.id !== other.id && r.track === other.track);
    return Number(hasPeer(b)) - Number(hasPeer(a)) || (a.started_at || '').localeCompare(b.started_at || '');
  });
}
function compareDialog() {
  const choices = possibleLeft();
  const left = choices.find((r) => r.id === comparison.left) || choices[0];
  if (!left) return toast('Wait for the second comparable experiment to complete');
  const peers = candidates(left, data.runs, data.tasks);
  const right = peers.find((r) => r.id === comparison.right) || peers[0];
  comparison.left = left.id;
  comparison.right = right.id;
  const pairs = align(left, right, [...data.tasks].sort(sortTask));
  const filter = comparison.filter;
  const opts = (xs) => Object.fromEntries(xs.map((r) => [r.id, r.id]));
  const summary = (
    r,
    side,
  ) => `<div class="compare-choice"><div class="section-title"><h3>${side} Side experiment</h3>${trackTag(r)}</div>
    ${select(side === 'Left' ? 'compare-left' : 'compare-right', side + 'Side experiment', opts(side === 'Left' ? choices : peers), r.id)}
    <div class="tiny">${text(fmtFamily(asSuite(r).family))} · ${splitName(asSuite(r).split)} · ${text(method(r))}</div>
    <div class="compare-stat"><span>Both correct <b>${pct(r.report.overall.pair.accuracy)}</b></span><span>Correct clips <b>${pct(r.report.overall.accuracy)}</b></span></div></div>`;
  const groups = { both: 'Both sides correct', left: 'Only left fully correct', right: 'Only right side all correct', neither: 'Not fully correct on both sides' };
  const items = pairs.filter(
    (p) => filter === 'all' || (filter === 'changed' ? p.changed : p.group === filter),
  );
  const columns = Object.entries(groups)
    .map(
      ([k, v]) =>
        `<button data-action="compare-filter" data-value="${k}" aria-pressed="${filter === k}"><span>${v}</span><b>${pairs.filter((p) => p.group === k).length}</b></button>`,
    )
    .join('');
  const row = ({ task, peer, a, b }, group, first) => `<tr>
    <td><a href="${taskLink(task)}" title="Rewatch video">${smallLabel(task)}</a></td>
    <td class="message-cell"><button data-action="read-comparison" data-value="${task.name}" title="Compare two submissions">${text(task.text)}${icon('chevron-right')}</button></td>
    <td><a href="${jobLink(left, task)}" aria-label="Left trial ${text(identifier(task))}">${tag(a)}${icon('arrow-up-right')}</a></td>
    <td><a href="${jobLink(right, peer)}" aria-label="Right trial ${text(identifier(peer))}">${tag(b)}${icon('arrow-up-right')}</a></td>
    ${first ? `<td rowspan="2">${groups[group]}</td>` : ''}</tr>`;
  const pValue = mcnemarP(
    pairs.filter((p) => p.group === 'left').length,
    pairs.filter((p) => p.group === 'right').length,
    6,
  );
  dialog(
    'Pairwise comparison · ' + pairs.length + ' groups',
    `
    <div class="compare-choices">${summary(left, 'Left')}${summary(right, 'Right')}</div>
    <p class="minor compare-note">${left.suite !== right.suite ? 'Two synthetic videos paired with identical reference messages. Duration, handwriting scaling, and position may vary..' : 'Same episode, same batch of tasks.'} Per-side scoring for computation McNemar p ${pValue === 0 ? '&lt; 0.000001' : '= ' + pValue.toFixed(6)}.Multi-view, multi-person, and multi-stream potential duplicate pairs seen in content clustering results m2m compare.${left.track !== right.track ? 'Cross-track only for diagnosis, rankings calculated separately.' : ''}</p>
    <div class="compare-groups">${columns}</div>
    <div class="section-title"><h3>Sample Details · ${items.length} groups</h3>${select('compare-filter', 'Comparison filtering', { all: 'All message pairs', changed: 'Per-question results vary', ...groups }, filter)}</div>
    <p class="tiny">Click reference message to view two submissions side by side, or click score tag to review individually.</p>
    ${items.length ? `<div class="table-scroll compare-scroll"><table><thead><tr><th>Task</th><th>Reference message</th><th>Left</th><th>Right</th><th>Paired results</th></tr></thead><tbody>${items.map((p) => row(p.A, p.group, true) + row(p.B, p.group, false)).join('')}</tbody></table></div>` : empty('No matching message pairs', 'Switch to all message pairs.', 'git-compare')}`,
  );
  comparisonLink();
}
async function readComparison(name) {
  const left = data.runs.find((r) => r.id === comparison.left);
  const right = data.runs.find((r) => r.id === comparison.right);
  const groups = align(left, right, data.tasks);
  const group = groups?.find((p) => p.A.task.name === name || p.B.task.name === name);
  if (!group) {
    compareDialog();
    return;
  }
  const { task, peer } = group.A.task.name === name ? group.A : group.B;
  const pairButtons = segments(
    'read-comparison',
    { [group.A.task.name]: 'A side', [group.B.task.name]: 'B side' },
    task.name,
  );
  if ($('.compare-scroll')) comparison.listPosition = $('.compare-scroll').scrollTop;
  dialog(
    'Compare two submissions · ' + text(identifier(task)),
    `<div class="section-title">
    ${getAction('compare-back', 'chevron-left', 'Pairwise comparison', 'link')}${pairButtons}</div>
    <div id="pair-output" aria-live="polite"><div class="loading"><span class="spinner"></span>Read two commits…</div></div>`,
  );
  comparisonLink(task.name);
  $('#dialog').scrollTop = 0;
  const target = $('#pair-output');
  try {
    const reports = await Promise.all(
      [left, right].map((r) => load('/api/runs/' + encodeURIComponent(r.id))),
    );
    if (!target.isConnected) return;
    const trials = reports.map((run, i) => {
      const expected = i ? right : left,
        name = (i ? peer : task).name;
      if (run.suite !== expected.suite || !run.eligible || run.outcomes[name] !== expected.outcomes[name])
        throw new Error('changed');
      return run.trials.find((trial) => trial.name === name);
    });
    const truth = trials[0].reference || trials[1].reference || task.facts;
    const keys = uniq([truth, ...trials.map((t) => t.facts || {})].flatMap((row) => Object.keys(row)));
    const value = (t, k) => {
      if (!t.facts) return '<td class="muted">Not scored</td>';
      if (!(k in t.facts) && !(k in truth)) return '<td class="muted">—</td>';
      const kind = t.diagnostic.fields[k];
      return `<td class="${kind === 'match' ? 'good' : 'bad'}">${display(t.facts[k])} <small>${fieldKinds[kind]}</small></td>`;
    };
    const submission = (trial, i) => {
      const run = reports[i],
        state = run.outcomes[trial.name];
      const item = i ? peer : task;
      const diagnostic = trial.diagnostic;
      const transcript = diagnostic.text;
      return `<section class="compare-choice observed">
        <div class="section-title"><h3>${i ? 'Right' : 'Left'} side · ${text(method(run))}</h3>${tag(state)}</div>
        <a class="link" href="${jobLink(run, item)}">${text(run.id)}${icon('arrow-up-right')}</a>
        <div class="tiny">${text(jobName(run))} · ${text(fmtFamily(asSuite(run).family))}</div>
        <div class="comparison-text">${transcript ? (!canTranscribe(item.mode) ? text(transcript) : compare(transcript, item.text)) : 'Cannot extract independent transcription'}</div>
        ${diagnostic.failure ? `<div class="bad">${text(failures[diagnostic.failure])} ${text(diagnostic.unknown_keys.join('、'))}</div>` : ''}
        <p class="tiny">Model executes ${time(trial.phases.agent_execution?.seconds)}</p>
        ${snippet(trial.answer || ' (Empty file)')}
      </section>`;
    };
    target.innerHTML = `<div class="reference-message"><span>Reference message</span><strong>${text(task.text)}</strong>
      <a class="link" href="${taskLink(task)}">${icon('video')} Rewind</a></div>
      <div class="compare-choices">${trials.map(submission).join('')}</div>
      <h3>Normalized facts</h3>
      <div class="table-scroll"><table class="compare-fields"><thead><tr><th>Field</th><th>Reference answer</th><th>Left</th><th>Right</th></tr></thead>
      <tbody>${keys
        .map(
          (
            k,
          ) => `<tr><td>${text(k)}${task.target === k ? '<small class="key-indicator">Variation item</small>' : ''}</td>
      <td>${display(truth[k])}</td>${trials.map((t) => value(t, k)).join('')}</tr>`,
        )
        .join('')}</tbody></table></div>
      <p class="tiny compare-note">Invalid responses are not scored field by field. Click experiment name to view actual input, prompts, and execution process.</p>`;
  } catch {
    if (target.isConnected)
      target.innerHTML = empty(
        'Cannot read two trials simultaneously',
        'Record may have been updated. Please refresh and select the experiment again.',
        'circle-alert',
      );
  }
}

function smallLabel(t) {
  return `<span class="mono">${text(label(t))}</span>${trialCaption(t)}`;
}

function guide() {
  dialog(
    'Evaluation Protocol · See Meaning',
    `<p>Model independently observes a silent video, transcribes, translates, or describes actions, then fills in the task-specific facts as JSON.Control group divided by semantics, digits, order, or action direction; specific rules per scenario.</p>
    <h3>How to read the leaderboard</h3>
    <dl class="definitions">
    <div><dt>Pair accuracy</dt><dd>A/B All facts must be correct to count as a pass. Default sorted in descending order, ties are equal.</dd></div>
    <div><dt>Pair accuracy</dt><dd>Answer format valid, normalized fact set matches reference exactly. Word-by-word transcription excluded..</dd></div>
    <div><dt>Target accuracy</dt><dd>Target field matches reference. Other fields scored separately. For standard and timed writing, submit ”item”; omitting ”negative” is considered affirmative.</dd></div>
    <div><dt>Fact F1</dt><dd>2 × number of correct key pairs / total number of predicted and reference key pairs.</dd></div>
    <div><dt>Transcription and CER</dt><dd>Normalize text for writing and lip reading; compare facts for sign language and gesture. Invalid submissions are fully removed. Character error rate may exceed 100%; lower is better.</dd></div>
    <div><dt>Original transcription diagnosis</dt><dd>Read individually text. Even if facts Format invalid, also verify transcription accuracy. For review only, does not affect official scores.</dd></div>
    <div><dt>Three-way accuracy</dt><dd>Same message, same round of lip reading, writing, and sign language all correct. Only for complete tri-modal data.</dd></div>
    <div><dt>Two-view accuracy</dt><dd>Same signer expressing the same word, video from front and left views fed to model; passes only if both responses are correct. Metric can be broken down by lexical category or signer..</dd></div>
    </dl>
    <h3>Run and verify</h3><p>Native Single receipt of original film. Agent Use tools. Development split supervised track trains a fixed classifier using development set labels and evaluates only on the test split. Compare tracks and splits separately. Show only one complete run per question under each task summary, independently validated and computable from original answers. List completed vs. incomplete experiments separately..</p>
    <p>This is the evaluator’s local interface, including reference answers. Hidden answers only affect display. Task list, pairing information, and experiment records are not input to the model..</p>
    <h3>Keyboard operations</h3><div class="shortcuts"><span><kbd>/</kbd> Search</span><span><kbd>Space</kbd> Play or pause</span><span><kbd>←</kbd> <kbd>→</kbd> Frame-by-frame review</span><span><kbd>Esc</kbd> Close popup</span></div>`,
  );
}
function dataset() {
  const s = current.page === 'tasks' ? asSuite(openTask) : boardView().s;
  const rows = group(s);
  dialog(
    'Task Set and Ranking Rules',
    `<p>${text(fmtFamily(s.family))} · ${splitName(s.split)} · ${text(s.language || modes[s.coverage])} · ${s.n} tasks</p>
    <p>${s.note ? text(s.note) : s.family === 'tasks-controlled' ? 'Each A/B Total frames align, shared writing geometry for each pair. Pen shaft marks preserved.' : s.source === 'synthetic' ? 'Synthetic inkless writing using Chinese character stroke order to drive pen. Stroke onset, fixed character spacing, and video duration may provide cues.' : 'Real-world tasks are shown only locally. Use according to collection license.'}</p>
    ${keyValues(
      Object.fromEntries(
        Object.entries(dims)
          .filter(([k]) => rows.some((t) => t.dimension === k))
          .map(([k, [v]]) => [v, rows.filter((t) => t.dimension === k).length + ' tasks']),
      ),
    )}
    ${s.audit ? `<h3>Video audit</h3>${keyValues(auditInfo(s.audit))}` : ''}
    ${s.source === 'public' ? `<h3>Scoring criteria</h3><p>${scoreNote(s)}</p>` : ''}<h3>Episode Summary</h3>${snippet(s.id)}
    <p>Summary contains each question Harbor Content, splits, and reference fields. Full splits validated and answer recalculation completed for ranking.Native, Agent Sort development split supervision separately. Development split supervision model knows optional categories in advance and trains weights on the development split. Multiple runs of the same model are shown sequentially without selecting the highest score. Default sorted by pair accuracy. Click header to switch comparison metric.</p>
    ${getAction('guide', 'book-open', 'Full protocol')}`,
  );
}
function chooseFirst() {
  const first = taskPairs()[0]?.A || group(cohort(family, selectedSplit)).sort(sortTask)[0];
  if (first) navigate(taskLink(first));
}
function updateFilter() {
  fillPairs();
  const filtered = taskPairs();
  if (filtered.length && !filtered.some((p) => p[openTask.side].name === openTask.name)) chooseFirst();
}
function toggleRail(value) {
  const work = $('.workspace');
  if (!work) return;
  if (matchMedia('(max-width: 850px)').matches) {
    work.classList.toggle('drawer', value);
    if (value) $('[data-action="collapse"]')?.focus();
  } else {
    compact = !value;
    work.classList.toggle('compact', compact);
  }
}
document.addEventListener('click', (e) => {
  const a = e.target.closest('a');
  if (a?.hash === '#content') {
    e.preventDefault();
    main.focus();
    return;
  }
  if (a?.closest('#rail')) {
    $('.workspace')?.classList.remove('drawer');
  }
  if (a && a.closest('.progress-cells,.wall-scroll,.trial-row,.trial-rail,.joint-result')) {
    if (a.matches('.wall-row,.progress-cells a,.joint-result'))
      $('.inspector')?.scrollIntoView({ block: 'start' });
    if (a.matches('.trial-row') && matchMedia('(max-width: 750px)').matches)
      $('#trial-detail').scrollIntoView({ block: 'start' });
  }
  if (a && a.hash === location.hash) {
    e.preventDefault();
    return;
  }
  if (e.target === $('dialog')) {
    $('#dialog').close();
    return;
  }
  if ($('.workspace.drawer') && !e.target.closest('#rail,[data-action="directory"]')) {
    toggleRail(false);
    e.preventDefault();
    return;
  }
  const el = e.target.closest('[data-action]');
  if (!el) return;
  const { action, value } = el.dataset;
  switch (action) {
    case 'practice':
      main.querySelectorAll('video').forEach((v) => v.pause());
      dialog('Try a task', '');
      closeMonitor = practice($('#dialog .dialog-body'), data, { text, icon, fmtFamily });
      break;
    case 'view-input': {
      const img = el.querySelector('img');
      dialog('Model actual input', '<div class="input-zoom"></div>');
      $('#dialog .input-zoom').append(img.cloneNode(true));
      $('#dialog').classList.add('wide');
      break;
    }
    case 'watch':
      watchVideos();
      break;
    case 'watch-group':
      watchVideos(value);
      break;
    case 'compare':
      comparison = { left: '', right: '', filter: 'all' };
      compareDialog();
      break;
    case 'read-comparison':
      readComparison(value);
      break;
    case 'compare-back':
      compareDialog();
      if ($('.compare-scroll')) $('.compare-scroll').scrollTop = comparison.listPosition || 0;
      break;
    case 'compare-filter':
      comparison.filter = comparison.filter === value ? 'all' : value;
      compareDialog();
      break;
    case 'guide':
      guide();
      break;
    case 'dataset':
      dataset();
      break;
    case 'close':
      $('#dialog').close();
      break;
    case 'refresh':
      refresh(true);
      break;
    case 'copy-comparison':
      copy(location.href).then(() => {
        if (el.isConnected) {
          el.innerHTML = icon('check');
          el.setAttribute('aria-label', 'Comparison link copied');
          setTimeout(() => {
            el.innerHTML = icon('link');
            el.setAttribute('aria-label', 'Copy comparison link');
          }, 2000);
        }
      });
      break;
    case 'copy-link':
      copy(location.href);
      break;
    case 'collapse':
      toggleRail(false);
      break;
    case 'directory':
      toggleRail(true);
      break;
    case 'previous':
    case 'next': {
      const pairs = taskPairs();
      const i = pairs.findIndex((p) => p[openTask.side].name === openTask.name);
      const item = pairs[i + (action === 'next' ? 1 : -1)];
      if (item) navigate(taskLink(item[openTask.side]));
      break;
    }
    case 'split':
      selectedSplit = value;
      query = modeFilter = dimFilter = '';
      chooseFirst();
      break;
    case 'reset-filter':
      query = modeFilter = dimFilter = '';
      render();
      break;
    case 'reference':
      dialog(
        'Reference answer · ' + text(identifier(openTask)),
        snippet({ text: openTask.text, facts: openTask.facts }) +
          getAction('copy-reference', 'copy', 'Copy JSON'),
      );
      break;
    case 'copy-reference':
      copy(JSON.stringify({ text: openTask.text, facts: openTask.facts }, null, 2));
      break;
    case 'copy-instruction':
      copy(detailsCache.get(openTask.name)?.instruction);
      break;
    case 'copy-run':
      copy(executable(openTask));
      break;
    case 'task-tab':
      tab = value;
      taskTabs(openTask);
      break;
    case 'hide-ref':
      hiddenRef = !hiddenRef;
      prefs.overlay = !hiddenRef;
      canonicalRoute(taskLink(openTask));
      render();
      break;
    case 'select-diagnosis': {
      filterTrial(value, el.dataset.group || '');
      $('.inspector').scrollIntoView({ block: 'start' });
      break;
    }
    case 'reset-trials':
      filterTrial('', '');
      break;
    case 'run-track':
      runTrack = value;
      fillRuns();
      $$('[data-action="run-track"]').forEach((b) =>
        b.setAttribute('aria-pressed', String(b.dataset.value === value)),
      );
      break;
    case 'export-job':
      if (openRun?.trials)
        download(openRun.id + '.json', JSON.stringify(openRun, null, 2), 'application/json');
      break;
    case 'matrix-split':
      navigate(matrixRoute(value));
      break;
    case 'matrix-csv': {
      const { groups } = performanceTable(data, boardSplit, metric);
      download(
        `motion2meaning-${boardSplit}-all-${metric}.csv`,
        csvBody(groups, metric),
        'text/csv;charset=utf-8',
      );
      break;
    }
    case 'board-split':
      boardSplit = value;
      renderBoard();
      break;
    case 'board-track':
      boardTrack = value;
      renderBoard();
      break;
    case 'metric':
      metric = value;
      renderBoard();
      break;
    case 'csv':
      exportCSV();
      break;
  }
});
document.addEventListener('change', (e) => {
  const { value, dataset } = e.target;
  switch (dataset.set) {
    case 'matrix-metric':
      navigate(matrixRoute(boardSplit, value));
      break;
    case 'run-scene':
      runScene = value;
      fillRuns();
      break;
    case 'compare-left':
      comparison.left = value;
      comparison.right = '';
      comparison.filter = 'all';
      compareDialog();
      break;
    case 'compare-right':
      comparison.right = value;
      comparison.filter = 'all';
      compareDialog();
      break;
    case 'compare-filter':
      comparison.filter = value;
      compareDialog();
      break;
    case 'dimension':
      dimFilter = value;
      updateFilter();
      break;
    case 'mode':
      modeFilter = value;
      updateFilter();
      break;
    case 'family':
      family = value;
      if (current.page === 'board') {
        renderBoard();
        break;
      }
      if (!cohort(family, selectedSplit)) selectedSplit = data.suites.find((s) => s.family === family).split;
      modeFilter = query = dimFilter = '';
      const t = group(cohort(family, selectedSplit)).find(
        (t) =>
          t.pair === openTask.pair &&
          t.mode === openTask.mode &&
          t.side === openTask.side &&
          t.take === openTask.take,
      );
      if (t) navigate(taskLink(t));
      else chooseFirst();
      break;
    case 'trials':
      filterTrial(value, scope);
      $('select[data-set="trials"]').focus({ preventScroll: true });
      break;
    case 'breakdown':
      breakdown = value;
      renderBoard();
      break;
    case 'scope':
      filterTrial(trialFilter, value);
      $('select[data-set="scope"]').focus({ preventScroll: true });
      break;
    case 'metric':
      metric = value;
      renderBoard();
      break;
  }
});
document.addEventListener('input', (e) => {
  if (e.target.id === 'search-tasks') {
    query = e.target.value;
    fillPairs();
  }
  if (e.target.id === 'search-runs') {
    runQuery = e.target.value;
    fillRuns();
  }
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') $('.workspace')?.classList.remove('drawer');
  if ($('#dialog').open || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key === '/' && !e.target.matches('input,textarea,select') && $('#rail input')) {
    e.preventDefault();
    toggleRail(true);
    $('#rail input').focus();
  }
  if (e.key === 'Enter' && e.target.matches('.search input')) $('#rail .rail-scroll a')?.click();
});
function scrollList(container, selected) {
  if (!container || !selected) return;
  const item = selected.getBoundingClientRect(),
    bounds = container.getBoundingClientRect();
  if (item.top < bounds.top) container.scrollTop += item.top - bounds.top;
  if (item.bottom > bounds.bottom) container.scrollTop += item.bottom - bounds.bottom;
}
function renderOverview() {
  const { id, params } = whichPage();
  if (id === 'matched' && data.matched) {
    removePlayer = matchedPage(main, params, { text, icon, canonicalRoute });
    return;
  }
  if (id === 'newwords' && data.newwords) {
    removePlayer = newwordsPage(main, params, { text, icon, canonicalRoute });
    return;
  }
  if (id === 'transfer' && data.transfer) {
    removePlayer?.();
    removePlayer = transferPage(main, params, { text, icon, canonicalRoute });
    return;
  }
  if (id === 'probes') return evidence(main, data, params, { text, icon, taskLink, sortTask, splitName });
  document.title = 'Data · Motion2Meaning';
  main.innerHTML = overview(data, {
    icon,
    text,
    stat,
    fmtFamily,
    dims,
    modes,
    splitName,
    taskLink,
    sortTask,
    qty,
  });
}
function render() {
  if (!data) return;
  const next = whichPage();
  const seq = ++generation;
  if (next.page === 'runs' && current?.page === 'runs' && next.id === openRun?.id && openRun?.trials) {
    current = next;
    showTrial(openRun, next.trial);
    return;
  }
  if (next.page !== current?.page) {
    if (next.page === 'tasks') query = modeFilter = dimFilter = '';
    if (next.page === 'runs') runQuery = runTrack = runScene = trialFilter = scope = '';
  }
  const previous = current?.page;
  const prevScroll = $('.rail-scroll')?.scrollTop;
  current = next;
  if (removePlayer) {
    removePlayer();
    removePlayer = null;
  }
  if ($('#dialog').open) $('#dialog').close();
  $$('#nav a').forEach((a) =>
    a.dataset.page === next.page ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'),
  );
  if (next.page === 'scenes') {
    document.title = 'Scenes · Motion2Meaning';
    removePlayer = scenesPage(main, data, {
      icon,
      text,
      fmtFamily,
      taskLink,
      sortTask,
      initial: next.params.get('demo'),
      onPick: (t) => canonicalRoute('#/scenes?demo=' + t.name),
    });
  } else if (next.page === 'tasks') renderTasks(next.id);
  else if (next.page === 'data') renderOverview();
  else if (next.page === 'runs') renderRuns(next.id, next.trial, seq);
  else if (next.id === 'all') {
    boardSplit = next.params.get('split') === 'dev' ? 'dev' : 'test';
    metric = Object.hasOwn(measures, next.params.get('metric')) ? next.params.get('metric') : 'pair';
    renderMatrix();
  } else {
    const suite = data.suites.find((s) => s.id.slice(0, 12) === next.params.get('suite'));
    if (suite) {
      family = suite.family;
      boardSplit = suite.split;
    }
    if (['all', ...rankTracks].includes(next.params.get('track'))) boardTrack = next.params.get('track');
    if (Object.hasOwn(axes, next.params.get('breakdown'))) breakdown = next.params.get('breakdown');
    if (Object.hasOwn(measures, next.params.get('metric'))) metric = next.params.get('metric');
    renderBoard();
    openComparison(next.params);
  }
  if (previous === next.page && prevScroll != null && $('.rail-scroll')) {
    $('.rail-scroll').scrollTop = prevScroll;
    scrollList($('.rail-scroll'), $('.rail-scroll a[aria-current]'));
  }
  window.scrollTo(0, 0);
}
async function refresh(manual = false) {
  if (busy) return;
  busy = true;
  const button = $('[data-action="refresh"]');
  if (manual) button.classList.add('spinning');
  try {
    const result = await load('/api/data' + (manual ? '?refresh' : ''));
    const old = data;
    const differs = (filter) =>
      JSON.stringify(result.runs.filter(filter)) !== JSON.stringify(old?.runs.filter(filter));
    const changed = differs(() => true)
      || JSON.stringify(old?.probes) !== JSON.stringify(result.probes)
      || JSON.stringify(old?.collection) !== JSON.stringify(result.collection);
    data = result;
    if (!old && offline && data.open_probes && !location.hash) canonicalRoute('#/data/probes');
    if (!old && offline && data.open_matched && !location.hash) canonicalRoute('#/data/matched');
    if (!old && offline && data.open_newwords && !location.hash) canonicalRoute('#/data/newwords');
    if (!old && offline && data.open_transfer && !location.hash) canonicalRoute('#/data/transfer');
    byId = new Map(data.tasks.map((t) => [t.name, t]));
    if (!family) family = familiesIn(data)[0]?.[0]?.family;
    if (!family) throw new Error('empty');
    const running = data.runs.filter((r) => r.state === 'running').length;
    $('#running').hidden = !running;
    $('#running').title = running + ' Experiment in progress';
    const warn = $('#banner');
    warn.hidden = !data.issues.length;
    warn.textContent = data.issues.length
      ? 'Skipped records that could not be read or verified · ' + data.issues.map((i) => i.id).join(', ')
      : '';
    if (manual) detailsCache.clear();
    if (!current || JSON.stringify(old?.suites) !== JSON.stringify(data.suites)) render();
    else if (changed || manual) {
      const { page, id, trial } = whichPage();
      if (page === 'scenes') {
        for (const el of $$('[data-scene-count]'))
          el.textContent =
            data.runs.filter((r) => r.eligible && asSuite(r).family === el.dataset.sceneCount).length +
            ' results';
      } else if (page === 'data') renderOverview();
      else if (page === 'tasks') {
        if (
          manual ||
          (tab === 'history' &&
            differs(
              (r) => r.suite === openTask.suite && (openTask.name in r.outcomes || openTask.name in r.active),
            ))
        )
          taskTabs(openTask);
      } else if (page === 'board') {
        if (id === 'all') {
          const y = window.scrollY;
          const active = document.activeElement?.dataset.set;
          renderMatrix();
          if (active === 'matrix-metric') $('[data-set="matrix-metric"]')?.focus({ preventScroll: true });
          window.scrollTo(0, y);
        } else if (manual || differs((r) => r.suite === boardView().s.id)) {
          const x = $$('.table-scroll').map((el) => el.scrollLeft),
            y = window.scrollY;
          const expanded = $('.excluded')?.open;
          renderBoard();
          $$('.table-scroll').forEach((el, i) => (el.scrollLeft = x[i] || 0));
          if ($('.excluded') && expanded != null) $('.excluded').open = expanded;
          window.scrollTo(0, y);
        }
      } else if (data.runs.find((r) => r.id === id)) {
        if (manual || differs((r) => r.id === id)) await renderRuns(id, trial, ++generation, true);
        else fillRuns();
      } else render();
    }
    if (manual) toast('Reloaded Harbor Record');
  } catch (err) {
    console.error(err);
    if (!current)
      main.innerHTML = empty('Evaluation data unavailable', 'Please confirm the local service is running, then refresh the page.', 'circle-alert');
    $('#banner').hidden = false;
    $('#banner').textContent = 'Local data read failed, will automatically retry later.';
  } finally {
    busy = false;
    button.classList.remove('spinning');
  }
}
window.addEventListener('hashchange', render);
if (offline) {
  $('[data-action="refresh"]').hidden = true;
  $('.tools').classList.add('offline');
  $('.tools').insertAdjacentHTML('beforeend', '<span class="offline-label">Offline snapshot</span>');
} else {
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) refresh();
  });
  setInterval(() => {
    if (!document.hidden) refresh();
  }, 8000);
}
refresh();
