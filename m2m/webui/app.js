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
const qty = (n) => (n == null ? '—' : n.toLocaleString('zh-CN'));
const time = (n) =>
  n == null
    ? '—'
    : n < 0.01
      ? '< 0.01 秒'
      : n < 60
        ? n.toFixed(2) + ' 秒'
        : Math.floor(n / 60) + ' 分 ' + Math.floor(n % 60) + ' 秒';
const date = (v) =>
  v
    ? new Date(v).toLocaleString('zh-CN', {
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        hour12: false,
      })
    : '—';
const money = (n) => (n == null ? '未报告' : '$' + n.toFixed(4));
const uniq = (xs) => [...new Set(xs)];
const display = (v, fallback = '—') => (v == null ? fallback : text(v));
const dims = {
  quantity: ['数量', 'hash'],
  time: ['时间', 'clock-3'],
  direction: ['方向', 'compass'],
  negation: ['否定', 'ban'],
  correction: ['更正', 'square-pen'],
  location: ['地点', 'map-pin'],
  animal: ['动物', 'layers'],
  quality: ['特征', 'layers'],
  sensation: ['感觉', 'activity'],
  material: ['材料', 'layers'],
  digit: ['单个数字', 'hash'],
  substitution: ['数字替换', 'arrow-right-left'],
  order: ['顺序', 'git-compare-arrows'],
  verb: ['动词', 'activity'],
  final_m: ['m 声母 · 韵母变化', 'audio-lines'],
  final_l: ['l 声母 · 韵母变化', 'audio-lines'],
  final_n: ['n 声母 · 韵母变化', 'audio-lines'],
  final_r: ['r 声母 · 韵母变化', 'audio-lines'],
  activity: ['活动', 'hand'],
  concept: ['概念', 'layers'],
  temporal: ['时间词', 'clock-3'],
  numeral: ['数词', 'hash'],
  orientation: ['方位词', 'compass'],
  object: ['物件', 'layers'],
  place: ['场所', 'map-pin'],
  person: ['人物', 'hand'],
  swipe: ['手掌滑动', 'arrow-right-left'],
  fingers: ['双指滑动', 'hand'],
  vertical: ['平掌升降', 'arrow-up-down'],
  depth: ['推拉', 'scan-line'],
  coordinate: ['口令数字', 'hash'],
};

const families = { tasks: '标准书写', 'tasks-controlled': '等时书写' };
const methodLabels = {
  'm2m-native': '原片直读',
  'm2m-board': '时序拼图 / 笔迹',
  'm2m-board-left-control': '拼图对照 · 示例改为左',
  'm2m-trace': '轨迹图 · 通用提示',
  'm2m-trace-examples': '轨迹图 · 8 条示例',
  'm2m-react': '多轮沙箱视觉 Agent',
};
const method = (r) =>
  r.agent === 'm2m-ridge'
    ? r.model?.endsWith('-temporal')
      ? '岭回归 · 时序分段'
      : '岭回归 · 整段汇总'
    : r.agent === 'm2m-board' && asSuite(r)?.coverage !== 'all'
      ? '16 帧时序拼图'
      : methodLabels[r.agent] || r.agent;
const tracks = { native: 'Native', agent: 'Agent', supervised: '开发集监督', control: '对照' };

const states = { running: '进行中', finished: '已完成', failed: '有异常' };
const phases = {
  environment_setup: '环境准备',
  agent_setup: 'Agent 初始化',
  agent_execution: '模型执行',
  verifier: '独立验证',
};
const outcomes = {
  pass: '全对',
  miss: '事实错误',
  invalid: '格式无效',
  error: '执行异常',
  verifying: '验证中',
  finalizing: '收尾中',
  running: '执行中',
  pending: '排队中',
  missing: '未完成',
};
const failures = {
  unavailable: '未保留提交',
  too_large: '超过 16 KiB',
  empty: '没有提交答案',
  fenced: '提交含 Markdown 围栏',
  json: '无法解析 JSON',
  duplicate: 'JSON 含重复键',
  shape: '顶层字段不符合要求',
  text: '缺少有效转录',
  facts: 'facts 不是一个对象',
  slot: '字段类型或取值无效',
  unknown_keys: '字段名未在题面定义',
};
const reasons = {
  control: '对照实验',
  running: '尚在运行',
  failed: '试验异常',
  partial: '未覆盖整个分集',
  unknown_model: '模型未标识',
  retry: '含重试',
  verifier: '验证环境不独立',
  artifact: '缺少答案文件',
  native_protocol: '视频调用记录不符',
  supervised_protocol: '训练来源、权重或输入记录不符',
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
const splitName = (split) => (split === 'dev' ? '开发集' : '测试集');
const label = (task) => task.pair.toUpperCase() + '-' + task.side;
const identifier = (task) =>
  `${label(task)}${task.view ? ' · ' + viewLabel(task.view) : task.take > 1 ? ' · ' + task.take : ''}`;
const jobName = (r) => r.model?.split('/').at(-1) || { oracle: 'Oracle', nop: 'Nop' }[r.agent] || r.agent;
const sourceLabel = (r) => (r.origin === 'snapshot' ? '存档' : '本地');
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
    `<header><h2 id="dialog-title">${title}</h2>${iconBtn('close', 'x', '关闭')}</header><div class="dialog-body">${body}</div>`;
  if (!$('#dialog').open) $('#dialog').showModal();
}
async function copy(value) {
  try {
    await navigator.clipboard.writeText(value);
    toast('已复制到剪贴板');
  } catch {
    dialog('复制内容', snippet(value));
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
  return Object.keys(choices).length > 1 ? select('family', '评测场景', choices, family, 'family') : '';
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
  return `<aside id="rail" class="rail" aria-label="任务目录">
    <div class="rail-head">
      <div class="section-title"><h2>任务目录 <span class="counter">${s.n}</span></h2>
      ${iconBtn('collapse', 'panel-left-close', '收起目录')}</div>
      ${familySelect()}
      ${splitSelect('split', selectedSplit)}
      ${search('search-tasks', '搜索消息或任务 ID', query)}
      <div class="rail-filters">
        ${select(
          'dimension',
          '变化类型',
          {
            '': '全部变化类型',
            ...Object.fromEntries(
              Object.entries(dims)
                .filter(([k]) => rows.some((t) => t.dimension === k))
                .map(([k, a]) => [k, a[0]]),
            ),
          },
          dimFilter,
        )}
        ${available.length > 1 ? select('mode', '模态', { '': '全部模态', ...Object.fromEntries(available.map((k) => [k, modes[k]])) }, modeFilter) : '<span id="pair-count" class="tiny"></span>'}
      </div>
    </div>
    <div class="rail-scroll" id="pair-list"></div>
    <div class="rail-foot">${icon('layers')}<span>${text(fmtFamily(family))} · ${datasetSource(s)}</span>
      ${iconBtn('dataset', 'info', '查看数据集与评分说明')}</div>
  </aside>`;
}
function fillPairs(scroll = false) {
  const pairs = taskPairs();
  if ($('#pair-count')) $('#pair-count').textContent = `${pairs.length} 对 · ${pairs.length * 2} 题`;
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
    `${empty('没有匹配的任务', '试试其他编号或消息', 'search')}${getAction('reset-filter', 'rotate-ccw', '清除筛选')}`;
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
    pair: 'A/B 差异对',
    versions: '同题不同版本',
    modes: '三路同步',
    takes: openTask.view ? '双视角' : '不同录制',
    signers: '不同手语者',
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
              ? '手语者 ' + t.signer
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
    '同步对照 · ' + text(openTask.pair.toUpperCase()),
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
  const frameCount = (clip) => clip.frames + ' 帧' + (mixed ? ' · ' + clip.fps + ' fps' : '');
  return `<section class="panel contrast">
    <div class="section-title"><h2>${icon('git-compare-arrows')}${text(asSuite(t).contrast || '最小差异对')}</h2>${getAction('watch', 'play', '同步对照', 'link')}</div>
    <div class="alternatives">${['A', 'B']
      .map((side) => {
        const item = pair[side],
          other = pair[side === 'A' ? 'B' : 'A'];
        return `<a href="${taskLink(item)}" class="alternative" ${item.name === t.name ? 'aria-current="true"' : ''}>
        <span class="letter mono">${side}</span>
        <span>${hiddenRef ? '点击查看样本 ' + side : compare(item.text, other.text)}</span>
        ${icon(item.name === t.name ? 'circle-check' : 'chevron-right')}
      </a>`;
      })
      .join('')}</div>
    <div class="pair-time">${gap != null ? `${icon('film')} <span>A ${frameCount(pair.A)}</span><span>B ${frameCount(pair.B)}</span><span>${gap < 1e-6 ? '等时长' : '相差 ' + gap.toFixed(2) + ' 秒'}</span>` : ''}</div>
    <div class="line"></div>
    <div class="section-title facts-title"><h2>参考事实</h2>${hiddenRef ? '' : getAction('reference', 'braces', 'JSON', 'link mono')}</div>
    ${hiddenRef ? empty('参考答案已隐藏', '点击上方眼睛图标显示。', 'eye-off') : factList(t)}
  </section>`;
}
function taskHistory(t) {
  const runs = data.runs
    .filter((r) => r.suite === t.suite && (t.name in r.outcomes || t.name in r.active))
    .sort((a, b) => Number(a.track === 'control') - Number(b.track === 'control'));
  if (!runs.length) return empty('该题还没有运行记录', '可在「Harbor 配置」中复制试跑命令。', 'activity');
  return `<div class="table-scroll"><table class="history"><thead><tr><th>实验 / 模型</th><th>赛道</th><th>本题结果</th><th>分集成对全对率</th><th>开始时间</th><th></th></tr></thead>
    <tbody>${runs
      .map(
        (
          r,
        ) => `<tr><td><a class="row-link" href="${jobLink(r, t)}"><strong>${text(jobName(r))}</strong><small class="mono">${text(r.id)}</small></a></td>
    <td>${trackTag(r)}</td><td>${tag(r.outcomes[t.name] || r.active[t.name])}</td>
    <td class="num">${r.report?.complete ? pct(r.report.overall.pair.accuracy) : '—'}</td><td class="muted">${date(r.started_at)}</td>
    <td><a class="link" href="${jobLink(r, t)}">复盘${icon('arrow-up-right')}</a></td></tr>`,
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
    <span>${set === 'modes' ? '同一消息' : t.view ? '手语者 ' + text(t.signer) : '同一内容'}</span>
    ${available[set].map((row) => `<a href="${taskLink(row)}" ${row.name === t.name ? 'aria-current="true"' : ''}>${set === 'modes' ? icon(glyph[row.mode]) + text(modeLabel(row)) : text(row.view ? viewLabel(row.view) : recordingLabel(row))}</a>`).join('')}
    <button class="link" data-action="watch-group" data-value="${set}">${icon('play')}${set === 'modes' ? '三路同步' : t.view ? '双视角' : '对比录制'}</button>
    ${available.signers ? `<button class="link" data-action="watch-group" data-value="signers">不同手语者</button>` : ''}</div>`;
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
      history: `同题实验 <span>${count}</span>`,
      prompt: '任务说明',
      ...(t.source === 'public' ? { references: '来源与评分' } : {}),
      config: 'Harbor 配置',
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
      body.innerHTML = `<div class="padded"><div class="section-title"><h3>${icon('file-text')}instruction.md</h3>${getAction('copy-instruction', 'copy', '复制题面', 'link')}</div>${snippet(d.instruction)}</div>`;
    } else {
      const cmd = executable(t);
      body.innerHTML = `<div class="padded">
        ${keyValues({ 任务标识: 'motion2meaning/' + t.name, 'Harbor Schema': d.schema, 资源: d.resources.cpus + ' CPU · ' + d.resources.memory_mb + ' MB RAM · ' + d.resources.storage_mb + ' MB 磁盘', 网络: d.resources.network_mode, 独立验证: d.verifier_mode, 时间限制: `Agent ${d.agent_timeout} 秒 · 验证 ${d.verifier_timeout} 秒`, 输入文件: '/app/input.mp4 · ' + (d.bytes / 1024).toFixed(1) + ' KiB', 输出文件: '/app/output/answer.json', ...(d.media ? { 视频规格: `${d.media.width} × ${d.media.height} · ${d.media.fps} fps · ${d.media.frames} 帧` } : {}), '视频 SHA-256': t.sha256, 'Harbor 任务摘要': d.digest })}
        ${d.audit ? `<h3>${icon('scan-line')}像素审计</h3>${keyValues({ 总帧数: d.audit.frames, 落笔帧数: d.audit.contacts, 识别笔画: d.audit.detected_strokes + ' / ' + d.audit.strokes, 状态错误: d.audit.contact_errors + ' 帧', 平均定位偏差: d.audit.mean_error_px + ' px' })}` : ''}
        ${cmd ? `<div class="section-title"><h3>${icon('terminal')}用 Oracle 试跑单题</h3>${getAction('copy-run', 'copy', '复制命令', 'link')}</div>${snippet(cmd)}` : ''}</div>`;
    }
  } catch {
    if (body.isConnected) body.innerHTML = empty('无法获取题面', '请刷新后重试。', 'circle-alert');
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
    if (id) toast('未找到该任务，已切换至当前分集');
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
  document.title = `${label(t)} · 任务浏览 · Motion2Meaning`;
  main.innerHTML = `<div class="workspace ${compact ? 'compact' : ''}">
    ${taskRail()}
    <section class="work-area">
      <div class="crumbs"><div>${getAction('directory', 'panel-left', '目录', 'link mobile-dir')}
        <span>${splitName(t.split)}</span>${icon('chevron-right')}<span>${dims[t.dimension][0]}</span>${icon('chevron-right')}<b class="mono">${text(identifier(t))}</b></div>
        <div class="pager">${iconBtn('previous', 'chevron-left', '上一对')}<span id="pair-pos" class="mono"></span>${iconBtn('next', 'chevron-right', '下一对')}</div>
      </div>
      <div class="page-title task-title"><div>
        <h1>${hiddenRef ? text(label(t)) : text(t.text)}</h1>
        <span class="tag subtag">${icon(glyph[t.mode])}${text(modeLabel(t))}</span>
        <span class="tag plain">${text(stimulus(t))}</span>
      </div><div class="actions">${iconBtn('hide-ref', hiddenRef ? 'eye-off' : 'eye', hiddenRef ? '显示参考答案' : '隐藏参考答案')}${iconBtn('copy-link', 'link', '复制任务链接')}</div></div>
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
  return `<aside class="rail" id="rail" aria-label="实验目录">
    <div class="rail-head">
      <div class="section-title"><h2>实验记录 <span class="counter" id="runs-count">${data.runs.length}</span></h2>${iconBtn('collapse', 'panel-left-close', '收起目录')}</div>
      ${select('run-scene', '按场景筛选实验', { '': '全部场景', ...Object.fromEntries(familiesIn(data).map(([s]) => [s.family, fmtFamily(s.family)])) }, runScene, 'family')}
      ${search('search-runs', '搜索模型或实验名称', runQuery)}
      ${segments('run-track', { '': '全部', ...tracks }, runTrack, 'splits runs-split')}
    </div><div class="rail-scroll runs-scroll" id="run-list"></div>
    <div class="rail-foot">${icon(offline ? 'archive' : 'refresh-cw')}<span>${offline ? '离线快照 · 实验归档' : '本地记录 · 自动刷新'}</span>${iconBtn('guide', 'circle-help', '查看说明')}</div>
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
      .join('') || empty('无匹配实验', '可调整筛选或运行新的 Harbor 作业。', 'activity');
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
  const clock = (stamp) => new Date(stamp).toLocaleTimeString('zh-CN', { hour12: false });
  return `<details class="wall-time">
    <summary>并行时间轴 <span>并发上限 ${display(run.concurrency)} · ${active.length} 条已完成</span></summary>
    <div class="wall-key"><span><i></i>准备与切换</span><span><i></i>模型执行</span><span><i></i>独立验证</span></div>
    <div class="wall-scroll">
      <div class="wall-row wall-labels"><span>任务</span><div><span>${clock(start)}</span><span>${clock(end)}</span></div><span>历时</span></div>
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
    <p class="tiny">按试验开始时间排列，点选一行查看该题。时间轴覆盖第一条试验启动至最后一条完成。</p>
  </details>`;
}

const fieldKinds = { match: '一致', missing: '漏填', extra: '多填', wrong: '取值错误' };
const axes = {
  by_dimension: '变化类型',
  by_mode: '模态',
  by_role: '采集轮次',
  by_view: '拍摄角度',
  by_signer: '手语者',
};
function groupsFor(run, stats) {
  const keys = { '': '所有样本' };
  for (const item of run.planned.map((id) => byId.get(id)).sort(sortTask)) {
    keys['by_dimension/' + item.dimension] = dims[item.dimension][0];
    if (asSuite(item).coverage === 'all') keys['by_mode/' + item.mode] = modes[item.mode];
    if (item.view) {
      keys['by_signer/' + item.signer] = groupLabel('by_signer', item.signer);
      keys['by_view/' + item.view] = viewLabel(item.view);
    }
    if (hasRounds(asSuite(item)))
      keys['by_role/' + item.mode + '-' + item.take] = modes[item.mode] + ' · 第 ' + item.take + ' 轮';
  }
  if (stats)
    for (const row of stats.rows) keys['by_target/' + row.value] = '参考' + stats.field + ' · ' + row.value;
  return keys;
}
const pairLabels = {
  both: '两题全对',
  a_only: '仅 A 全对',
  b_only: '仅 B 全对',
  neither: '两题都错',
  invalid: '至少一题格式无效',
  unavailable: '缺少提交',
};
const patternLabels = {
  same: '两题同答',
  swapped: '两题答反',
  correct_order: '目标值都对',
  other: '其他不同值',
  absent: '缺少目标值',
};
const inspectable = (run) => run.track !== 'control' || run.agent === 'm2m-board-left-control';

function filtersFor(run, stats) {
  const options = {
    '': '全部试验',
    pass: '全对',
    loss: '未通过',
    invalid: '格式无效',
    miss: '事实错误',
    error: '异常',
  };
  const d = run.report?.diagnostics;
  if (d && inspectable(run)) {
    const limited = run.trials.filter(atOutputLimit).length;
    if (limited) options['output-limit'] = '输出达到上限 · ' + limited + ' 题';
    if (d.contrasts) {
      for (const [k, n] of Object.entries(d.contrasts.outcomes))
        if (n && k !== 'unavailable') options['pair/' + k] = 'A/B · ' + pairLabels[k];
      for (const [k, n] of Object.entries(d.contrasts.target_patterns))
        if (n) options['pattern/' + k] = '目标字段 · ' + patternLabels[k];
    }
    if (d.transcripts)
      Object.assign(options, { read: '原始文本一致', schema: '文本对格式错', fact: '文本对事实错' });
    for (const [k, n] of Object.entries(d.format_failures)) if (n) options['format/' + k] = failures[k] || k;
    for (const [field, counts] of Object.entries(d.fact_fields)) {
      for (const [k, n] of Object.entries(counts))
        if (n) options['field/' + field + '/' + k] = field + ' · ' + fieldKinds[k];
    }
  }
  if (stats)
    for (const { value, total } of stats.predictions)
      options['answer/' + value] = `回答「${value}」 · ${total} 题`;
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
    <summary>字段与格式诊断 <span class="tiny">${total} 处字段差异 · ${errors.reduce((n, [, v]) => n + v, 0)} 条无法比较</span></summary>
    ${errors.length ? `<div class="format-counts">${errors.map(([k, n]) => pick('format/' + k, n, failures[k] + '，' + n + ' 条', failures[k] + ' · ' + n)).join('')}</div>` : ''}
    ${
      fields.length
        ? `<p class="tiny">仅统计可复算且格式有效的 ${d.graded_facts} 条提交，按评分规则归一化。一条提交可能有多处差异。点击数字筛选样本。</p>
    <div class="table-scroll"><table><thead><tr><th>字段</th>${Object.values(fieldKinds)
      .map((k) => `<th>${k}</th>`)
      .join('')}</tr></thead><tbody>
      ${fields
        .sort((a, b) => misses(b) - misses(a))
        .map(
          ([field, counts]) =>
            `<tr><td>${text(field)}</td>${Object.entries(fieldKinds)
              .map(
                ([k, kind]) =>
                  `<td>${pick('field/' + field + '/' + k, counts[k], field + ' · ' + kind + ' ' + counts[k] + ' 条')}</td>`,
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
            ? `data-action="select-diagnosis" data-value="${kind}/${k}" aria-label="${label} · 筛选这 ${n} 对的两侧回答" title="筛选这 ${n} 对的两侧回答"`
            : 'disabled';
        return `<button ${state}>${label} <b>${n}</b></button>`;
      })
      .join('');
  const patterns = d.target_patterns;
  const note = d.comparable_targets
    ? `目标值相同 ${patterns.same} / ${d.comparable_targets} 对 · 答反 ${patterns.swapped} 对`
    : '暂无可比较的目标值';
  return `<details class="paired-diagnosis"><summary>A/B 作答分析 <span>${note}</span></summary>
    <h4>整题判分 · 共 ${d.n} 对</h4>
    <div class="diagnostic-nums">${blocks(d.outcomes, pairLabels, 'pair')}</div>
    <p>先排除缺少提交或格式无效的对，再区分 A、B 是否全对。点数字可同时查看这组的两侧提交。</p>
    <h4>目标字段 · ${d.comparable_targets} 对可以比较</h4>
    <div class="diagnostic-nums">${blocks(patterns, patternLabels, 'pattern')}</div>
    <p>比较两个格式有效的回答。两题同答表示目标字段相同，答反表示恰好交换了 A、B 的目标值。缺少目标值时另列。目标值都对时，其他事实仍可能出错。</p>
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
    <a class="link" href="${text(href)}">查看 ${peer.side} 侧提交 ${icon('arrow-right-left')}</a></div>`;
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
    const label = `回答「${value}」的 ${total} 题中，${field}命中 ${match} 题`;
    return `<button data-action="select-diagnosis" data-value="answer/${text(value)}" aria-label="${text(label)}" title="${text(label)}">
        <b>${text(value)}</b>${total} 题 · 命中 ${match}</button>`;
  });
  const row = ({ value, total, match, wrong, invalid, missing, errors }) => {
    const cell = (count, filter, hint, content = count) =>
      count
        ? `<button data-action="select-diagnosis" data-group="by_target/${text(value)}" data-value="${text(filter)}" aria-label="${text(value + ' · ' + hint + ' ' + count + ' 题')}">${text(String(content))}</button>`
        : '0';
    const fieldCell = (count, kind) => cell(count, 'field/' + field + '/' + kind, fieldKinds[kind]);
    const mistakes = errors
      .slice(0, 3)
      .map(([answer, n]) => cell(n, 'answer/' + answer, `答成「${answer}」`, `${answer} × ${n}`))
      .join('');
    return `<tr><td>${cell(total, '', '查看全部', value)}</td><td>${total}</td>
      <td>${fieldCell(match, 'match')}</td><td>${fieldCell(wrong, 'wrong')}</td>
      <td>${fieldCell(missing, 'missing')}</td><td>${cell(invalid, 'invalid', '格式无效')}</td>
      <td><div class="mistakes">${mistakes || '—'}</div></td></tr>`;
  };
  return `<details class="target-report">
    <summary>按参考${text(field)}复盘 <span>${rows.length} 种取值 · ${run.total} 题</span></summary>
    ${
      answered
        ? `<p>有 ${answered} 题格式有效且填写了「${text(field)}」，归一化后共 ${predictions.length} 种回答。${predictions.length > 5 ? '下列为最常见的五种，全部回答可在试验筛选中查看。' : '点击回答查看对应提交。'}</p>
          <div class="frequent-answers">${frequent.join('')}</div>`
        : `<p>没有格式有效且填写了「${text(field)}」的回答。</p>`
    }
    <p class="tiny">只看「${text(field)}」这一项。点击参考值或数字筛选提交。点常见误答可同时限定参考值和回答，每行最多显示三种。</p>
    <div class="table-scroll"><table>
      <thead><tr><th>参考${text(field)}</th><th>题数</th><th>命中</th><th>误答</th><th>漏填</th><th>格式无效</th><th>常见误答</th></tr></thead>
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
        ? `<div class="diagnostic-head"><h3>${icon('scan-text')}原始转录诊断</h3><span class="tiny">已读取 ${d.artifacts} 份转录提交${d.text_only_cer != null ? ' · 解耦格式 CER ' + pct(d.text_only_cer) : ''}${d.fenced_recoverable_valid ? ' · 去围栏可恢复 ' + d.fenced_recoverable_valid + ' 份（全对 ' + d.fenced_recoverable_exact + ' 份）' : ''} · 不参与排名</span></div>
      <div class="diagnostic-nums">
        <button data-action="select-diagnosis" data-value="read">${icon('check-check')}仅看文本一致 <b>${d.text_only_exact}</b></button>
        <button data-action="select-diagnosis" data-value="schema">其中文本对、格式错 <b>${d.text_exact_but_invalid}</b></button>
        <button data-action="select-diagnosis" data-value="fact">其中文本对、事实错 <b>${d.text_exact_but_wrong_facts}</b></button>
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
    ? `${correct} / ${joint.n} 条全对 · ${pct(joint.accuracy)}`
    : `已评完 ${done.length} / ${groups.length} 组`;
  const title = (item) =>
    text(
      label(item) +
        (dual ? ' · 手语者 ' + item.signer : hasRounds(asSuite(item)) ? ' · 第 ' + item.take + ' 轮' : ''),
    );
  function result(entry) {
    if (!entry) return '<td>—</td>';
    const { item, trial, status } = entry;
    const value = trial?.facts?.[item.target];
    const heading = modeLabel(item) + ' · ' + identifier(item) + ' · ' + outcomes[status];
    return `<td><a class="joint-result" href="${jobLink(run, item)}" title="${text(heading)}" aria-label="${text(heading)}">${tag(status)}${value != null ? `<span>${text(value)}</span>` : ''}</a></td>`;
  }
  return `<details class="joint-table">
    <summary>${dual ? '双视角' : '三路'}联合复盘 <span>${summary}</span></summary>
    <div class="tiny">${dual ? '按手语者和词义配对，两个角度独立提交。' : '同一条消息分别提交三次。'}每列显示该题结果与归一化后的关键字段。点击结果查看提交和评分。</div>
    <div class="table-scroll"><table><thead><tr><th>参考消息</th>${dual ? '<th>正面</th><th>左侧</th>' : '<th>口型</th><th>书写</th><th>手语</th>'}<th>全对题数</th></tr></thead>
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
      ? '<div class="notice">开发集提示对照。将格式示例中的两个「右」改为「左」。这组结果不参与排名。两组实验完整且输入核验通过后可对照。</div>'
      : '';
  const changes = {
    invalid: '格式无效',
    absent: '缺少方向',
    same: '相同',
    right_to_left: '右 → 左',
    left_to_right: '左 → 右',
    other: '其他变化',
  };
  const results = new Map(c.rows.map((r) => [r.name, r]));
  const direction = (item, row, key) => {
    const value = row[key] || '—';
    const hint = `${identifier(item)} · 示例${key === 'original' ? '右' : '左'} · 回答${value}`;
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
    <summary>格式示例对照 <span>${c.comparable} / ${c.n} 题可比较 · 方向相同 ${c.changes.same} 题 · 右 → 左 ${c.changes.right_to_left} 题</span></summary>
    <div class="tiny">仅在开发集将格式示例中的两个「右」换成「左」。已逐题核对拼图、提示词差异和模型设置。点击方向可查看原始提交。改动后的运行不参与排名。</div>
    <div class="table-scroll"><table><thead><tr><th>任务</th><th>参考方向</th><th>示例为右</th><th>示例为左</th><th>变化</th></tr></thead>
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
    ? `${report.overall.pair.n} 组 A/B` + (pairCi ? ` · 二项 95% CI [${pct(pairCi[0])}, ${pct(pairCi[1])}]` : '')
    : '完整分集后统计';
  return `<div class="panel run-summary">
    <div class="stat-grid">
      ${stat('已完成', `${run.done}<em> / ${run.total}</em>`, run.errors ? `${run.errors} 题异常` : `进度 ${pct(run.done / run.total)}`)}
      ${stat('事实全对', `${correct}<em> / ${n}</em>`, '已评分样本')}
      ${stat('格式有效', `${n - invalid}<em> / ${n}</em>`, `${invalid} 条无效`)}
      ${stat('成对全对率', report?.complete ? pct(report.overall.pair.accuracy) : '—', pairHint)}
      ${stat('平均执行时间', report?.agent_seconds_mean != null ? report.agent_seconds_mean.toFixed(2) + '<em> 秒</em>' : '—', `${report?.timed_trials || 0} 题有计时`)}
      ${stat('已知费用', money(report?.cost_usd_observed), `${report?.priced_trials || 0} 题有费用`)}
    </div>
    ${exampleControl(run)}
    ${jointResults(run)}
    ${diagnostics(run)}
    <div class="progress-head"><h3>试验进度</h3>
      <div class="legend">${['pass', 'miss', 'invalid', 'running', 'pending', 'error'].map((k) => `<span><i class="dot ${k}"></i>${outcomes[k]}</span>`).join('')}</div>
    </div>
    <div class="progress-cells" aria-label="按任务跳转">${orderRun(run)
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
      .join('') || empty('暂无匹配样本', '请调整上方两项筛选。', 'filter');
  $$('.progress-cells a,.wall-row[href]').forEach((a) =>
    a.setAttribute('aria-current', String(Boolean(name) && a.hash.endsWith('/' + name))),
  );
}
function diffTable(t, trial) {
  const truth = trial.reference || t.facts;
  const answer = trial.facts || {};
  return `<div class="table-scroll"><table class="comparison"><thead><tr><th>事实字段</th><th>参考值</th><th>提交值</th><th>匹配</th></tr></thead><tbody>
  ${uniq([...Object.keys(truth), ...Object.keys(answer)])
    .map((k) => {
      const ok = truth[k] === answer[k];
      return `<tr><td>${text(k)}${k === t.target ? '<small class="key-indicator">变化项</small>' : ''}</td>
      <td>${display(truth[k])}</td><td class="${ok ? '' : 'bad'}">${display(answer[k])}</td>
      <td>${!trial.facts ? '—' : `<span aria-label="${ok ? '正确' : '错误'}" class="${ok ? 'good' : 'bad'}">${icon(ok ? 'check' : 'x')}</span>`}</td></tr>`;
    })
    .join('')}</tbody></table></div>`;
}
function timing(trial) {
  const entries = Object.entries(trial.phases);
  if (!entries.length) return '';
  const start = new Date(trial.started_at).getTime();
  const width = Math.max(1, (trial.seconds || Math.max(...entries.map(([, p]) => p.seconds))) * 1000);
  return `<div class="timeline-head"><h3>${icon('workflow')}执行过程</h3><span>总计 ${time(trial.seconds)}</span></div>
    <div class="gantt">${entries
      .map(([k, p]) => {
        const offset = Math.max(0, Math.min(100, ((new Date(p.started_at).getTime() - start) / width) * 100));
        return `<div><label>${phases[k]}</label><span class="track"><i class="${k}" style="margin-left:${offset}%;width:${Math.max(0.65, (p.seconds * 100000) / width)}%"></i></span><span class="mono">${time(p.seconds)}</span></div>`;
      })
      .join('')}</div>
    <p class="tiny">空白间隔包含容器切换与文件传递。图中只绘制 Harbor 记录的阶段。</p>`;
}
function diagnosis(t, trial) {
  const m = trial.metrics;
  if (!m || trial.answer == null) return '';
  const d = trial.diagnostic || {};
  if (!m.valid) {
    const keys = d.unknown_keys?.length ? ' · ' + d.unknown_keys.join(' / ') : '';
    const cap = atOutputLimit(trial) ? '。输出达到上限（' + trial.output_tokens + ' tokens）' : '';
    const msg = (failures[d.failure] || '答案不符合题面约束') + keys + cap;
    return `<div class="notice warn">${icon('circle-alert')}<span>${text(msg)}。正式计分按无效答案处理。</span></div>
      ${d.text ? `<div class="transcripts"><div><label>参考文本</label><span>${text(t.text)}</span></div><div><label>原始 text</label><span>${text(d.text)} ${d.text_match ? '<small class="text-match">转录一致</small>' : ''}</span></div></div>` : ''}`;
  }
  return `<div class="transcripts"><div><label>参考文本</label><span>${text(t.text)}</span></div>
    <div><label>提交文本</label><span>${!canTranscribe(t.mode) ? text(trial.transcript) : compare(trial.transcript, t.text)}</span></div></div>
    ${diffTable(t, trial)}
    <div class="score-line"><span>正确事实 <b>${m.matches} / ${m.expected}</b></span><span>关键字段 <b>${m.target_hit ? '命中' : '未命中'}</b></span>${canTranscribe(t.mode) ? `<span>编辑距离 <b>${m.edits}</b></span>` : ''}</div>`;
}
function trialDetail(run, entry) {
  const { item: t, trial, status } = entry;
  const info = trial?.metadata || {},
    infer = info.inference || {},
    board = info.board,
    trace = info.trace || {};
  return `<article class="trial-detail">
    <div class="section-title"><h2><span class="mono">${text(identifier(t))}</span>${tag(status)}</h2>
    <a class="link" href="${taskLink(t)}">${icon('video')}回看任务${icon('arrow-up-right')}</a></div>
    ${
      !trial
        ? empty(
            outcomes[status],
            run.state === 'running' ? '完成后自动显示提交与评分。' : '没有收到完整的试验结果。',
            'hourglass',
          )
        : `
      ${contrastPeer(run, trial)}
      <div class="trial-byline">${text(run.agent)} · ${info.classifier ? text(method(run)) + ' · ' + text(info.classifier.frames) + ' 帧' : info.react ? `沙箱多轮交互 · ${text(info.react.turns)} 轮 · ${text(info.react.exec_calls)} 次执行` : info.video_requests ? '原始视频' : board?.tiles ? '时序拼图 · ' + board.frames + ' 帧中抽取 ' + board.tiles + ' 帧' : info.image_requests ? (info.stylus_tool === 'kinematics.py' ? '笔影轨迹' : '轨迹图') : run.track === 'control' ? '封装对照' : 'Agent 执行'}${infer.sampled_frames && info.video_requests ? ` · 采样 ${text(infer.sampled_frames)} 帧` : ''}${trace.frames ? ` · 解码 ${text(trace.frames)} 帧 · ${text(trace.strokes)} 笔` : ''}</div>
      ${info.calls?.length ? `<details><summary>适配器调用 · ${info.calls.length} 次 · ${info.calls[0].transport === 'agy' ? 'CLI' : 'HTTP'}</summary>
        <p class="tiny">记录主机端请求和返回内容的摘要。CLI 的视频读取次数按指令声明，未独立核验后端调用次数。</p>
        ${info.calls.map((c, i) => keyValues({ 轮次: i + 1, 请求结构约束: c.schema_requested ? '是' : '否', 操作: c.action, 退出码: c.exit_code, 请求摘要: c.request_sha256, 回答摘要: c.response_sha256, 代码摘要: c.code_sha256, 工具结果摘要: c.observation_sha256, 新图像摘要: c.image_sha256 })).join('')}</details>` : info.video_requests || info.image_requests || info.react ? '<p class="tiny">历史记录仅含适配器声明，缺少逐次请求摘要。</p>' : ''}
      ${trial.verified_image ? `<div class="trace-image ${board?.tiles ? 'board-image' : ''}"><button data-action="view-input" aria-label="放大查看模型输入" title="放大查看模型输入"><img src="${media('/api/input/' + info.media_sha256)}" alt="本次模型请求的${board?.tiles ? '时序拼图' : '笔迹图'}">${icon('maximize')}</button><span>${icon('badge-check')}${board?.tiles ? '从左到右、从上到下 · ' : ''}请求图像 · 摘要一致</span></div>` : ''}
      ${trial.error ? `<div class="notice warn">${icon('circle-alert')}执行异常 · ${text(trial.error)}</div>` : diagnosis(t, trial)}
      ${trial.answer != null ? `<details ${status === 'invalid' ? 'open' : ''}><summary>原始提交 <span class="mono">answer.json</span></summary>${snippet(trial.answer || '（空文件）')}</details>` : ''}
      ${run.prompts?.[info.prompt_sha256] ? `<details><summary>题面提示词 <span class="mono">SHA-256 已核对</span></summary>${snippet(run.prompts[info.prompt_sha256])}</details>` : ''}
      ${
        info.classifier
          ? `<details open class="classifier-info">
        <summary>开发集监督模型 <span>${text(info.classifier.training_clips)} 段训练视频</span></summary>
        <p>在同场景开发集上拟合。测试时只读本题视频、固定权重和类别表。${info.classifier.bins === 1 ? '按像素统计整段视频的亮度和色度变化，不使用帧序。' : '在整段变化量上增加二等分、四等分时各段相对均值的偏差。'}</p>
        ${keyValues({ 类别数: info.classifier.classes, 特征维数: info.classifier.features, 前两名分差: info.classifier.margin, 权重摘要: infer.revision?.slice(0, 12) })}
        <p>分差是前两名的线性打分之差，不能当作置信概率。</p>
      </details>`
          : ''
      }
      ${timing(trial)}
      <details><summary>运行环境与消耗</summary>
      ${keyValues({ 模型: trial.model || trial.agent, 'Agent 版本': trial.version, 'Harbor 版本': run.harbor, 验证模式: trial.verifier_mode, '输入 tokens': qty(trial.input_tokens), '输出 tokens': qty(trial.output_tokens), 输出上限: infer.max_tokens ? qty(infer.max_tokens) + ' tokens' : null, 计费: money(trial.cost_usd), 推理引擎: infer.runtime, 模型修订号: infer.revision, '视觉 tokens': infer.visual_tokens, ...(infer.requested_fps ? { 目标采样率: infer.requested_fps + ' fps', 最多采样: infer.max_frames + ' 帧' } : {}), '提示 SHA-256': info.prompt_sha256, ...(board?.tiles ? { 图像预处理: `${board.columns} × ${board.tiles / board.columns} 等间隔抽帧` } : {}), '媒体 SHA-256': info.media_sha256, 任务摘要: trial.digest })}</details>`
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
    select('scope', '样本分组', groups, scope) + select('trials', '试验筛选', choices, trialFilter);
  trialList(run, items, entry?.item.name);
  $('#trial-detail').innerHTML = entry
    ? trialDetail(run, entry)
    : `<div class="no-trials">${empty('筛选范围内没有试验', '可查看其他样本或清除筛选。', 'filter')}${getAction('reset-trials', 'rotate-ccw', '清除筛选')}</div>`;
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
  document.title = `${selected?.id || '实验记录'} · Motion2Meaning`;
  const previousScroll = $('#run-list')?.scrollTop || 0;
  if (!auto) {
    main.innerHTML = `<div class="workspace ${compact ? 'compact' : ''}">${runRail()}<section class="work-area run-area">
      <div id="run-head"></div><div id="run-data"><div class="loading"><span class="spinner"></span>读取试验…</div></div></section></div>`;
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
      `<div class="panel">${empty('还没有实验记录', '运行 Harbor 后，作业会显示在这里。', 'activity')}${snippet('.venv/bin/harbor run -p ' + example + ' -a oracle -k 1')}</div>`;
    return;
  }
  if (!auto) scrollList($('#run-list'), $('.run-card[aria-current]'));
  if (id && id !== selected.id) toast('该实验不存在，已打开最近的记录');
  const suite = asSuite(selected);
  const header = `<div class="crumbs"><div>${getAction('directory', 'panel-left', '目录', 'link mobile-dir')}
    <span>实验记录</span>${icon('chevron-right')}<span>${text(fmtFamily(suite.family))}</span>${icon('chevron-right')}${splitName(suite.split)}</div>
    <div class="actions">${iconBtn('copy-link', 'link', '复制实验链接')}${getAction('export-job', 'download', '导出 JSON')}</div></div>
    <div class="page-title"><div><h1>${text(selected.id)}</h1>${stateTag(selected)}</div></div>
    <div class="byline">${trackTag(selected)}<span>${text(jobName(selected))}</span><span title="${text(selected.agent)}">${text(method(selected))}</span><span>${sourceLabel(selected)} · Harbor ${text(selected.harbor)}</span>
    ${selected.report?.sampling ? `<span>${selected.report.sampling.requested_fps} fps · 最多 ${selected.report.sampling.max_frames} 帧</span>` : ''}<span>${date(selected.started_at)} – ${selected.finished_at ? date(selected.finished_at) : '进行中'}</span></div>`;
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
        <section class="trial-rail"><div class="section-title"><h2>单题复盘 <span class="counter" id="trial-count"></span></h2>
        ${getAction('reset-trials', 'rotate-ccw', '重置', 'link')}</div>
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
      $('#run-data').innerHTML = empty('暂时无法读取试验详情', '请刷新数据后重试。', 'circle-alert');
  }
}

// The overview and each cohort's table share the same ranking and CSV rules.
function matrixRoute(split = boardSplit, key = metric) {
  return '#/board/all?' + new URLSearchParams({ split, metric: key });
}
function renderMatrix() {
  if (!data.suites.some((s) => s.split === boardSplit)) boardSplit = data.suites[0].split;
  if (!data.suites.some((s) => s.split === boardSplit && supportsMetric(s, metric))) metric = 'pair';
  document.title = '排行榜 · 全部场景 · Motion2Meaning';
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
    <span class="minor">${track === 'native' ? '单次原片直读' : track === 'supervised' ? '固定词表 · 仅开发集训练' : '允许工具与代码'}</span></div>
    ${
      !rows.length
        ? empty('还没有完整成绩', '完整覆盖本分集并通过核对的运行会出现在这里。', 'hourglass')
        : `
    <div class="table-scroll"><table class="leaders"><thead><tr><th>排名</th><th>模型 / 实验</th>
    ${keys.map((k) => `<th class="${k === metric ? 'sorted' : ''}"><button data-action="metric" data-value="${k}">${measures[k]}${icon(k === metric ? (k === 'cer' ? 'arrow-up' : 'arrow-down') : 'arrow-up-down')}</button></th>`).join('')}
    <th>格式有效</th><th>平均用时</th><th>已知费用</th></tr></thead><tbody>
    ${sorted
      .map(({ run: r, rank }) => {
        const d = r.report.overall;
        return `<tr><td>${rows.length === 1 ? '<span class="tiny" title="本分榜仅有一项成绩">基线</span>' : `<span class="rank ${rank === 1 ? 'first' : ''}">${rank ?? '—'}</span>`}</td>
        <td><a class="row-link" href="${jobLink(r)}"><strong>${text(jobName(r))}${icon('arrow-up-right')}</strong><small>${text(method(r))} · ${text(r.id)}</small></a></td>
        ${keys.map((k) => `<td data-title="${measures[k]}" class="num ${k === metric ? 'sorted' : ''}">${pct(measure(d, k))}${k === 'pair' ? `<small>${Math.round(d.pair.n * d.pair.accuracy)} / ${d.pair.n} 对</small>` : ['three_way', 'two_view'].includes(k) ? `<small>${Math.round(d[k].n * d[k].accuracy)} / ${d[k].n} 条</small>` : ''}</td>`).join('')}
        <td data-title="格式有效">${d.valid} / ${d.n}</td><td data-title="平均用时">${r.report.agent_seconds_mean == null ? '—' : r.report.agent_seconds_mean.toFixed(2) + ' s'}</td>
        <td data-title="已知费用">${money(r.report.cost_usd_observed)}${r.report.priced_trials ? `<small>${r.report.priced_trials}/${d.n} 题</small>` : ''}</td></tr>`;
      })
      .join('')}</tbody></table></div>`
    }
  </section>`;
}
function groupLabel(axis, key) {
  if (axis === 'by_dimension') return dims[key][0];
  if (axis === 'by_mode') return modes[key];
  if (axis === 'by_view') return viewLabel(key);
  if (axis === 'by_signer') return '手语者 ' + key;
  const [mode, take] = key.split('-');
  return modes[mode] + ' · 第 ' + take + ' 轮';
}
function heatmap(entries, options) {
  const report = entries[0].report;
  const columns =
    breakdown === 'by_dimension'
      ? Object.keys(dims).filter((k) => report.by_dimension[k])
      : Object.keys(report[breakdown]).sort();
  const orderedRows = rankTracks.flatMap((track) => ranked(entries.filter((r) => r.track === track)));
  return `<section class="panel heat"><div class="section-title"><h2>${icon('layout-grid')}${axes[breakdown]}分解</h2>
    <div class="actions">${Object.keys(options).length > 1 ? select('breakdown', '分解维度', options, breakdown) : ''}
    ${select('metric', '分解指标', Object.fromEntries(Object.entries(measures).filter(([k]) => entries.some((r) => measure(r.report.overall, k) != null))), metric)}</div></div>
    <div class="table-scroll"><table><thead><tr><th>实验</th>${columns.map((k) => `<th>${text(groupLabel(breakdown, k))}</th>`).join('')}</tr></thead>
    <tbody>${orderedRows
      .map(
        ({ run: r }) => `<tr><td><a class="row-link" href="${jobLink(r)}">${trackTag(r)}${text(r.id)}</a></td>
    ${columns
      .map((k) => {
        const d = r.report[breakdown][k],
          n = measure(d, metric);
        if (n == null) return '<td title="该组不适用此指标">—</td>';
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
            ? Math.round(n * d.pair.n) + ' / ' + d.pair.n + ' 对'
            : ['three_way', 'two_view'].includes(metric)
              ? Math.round(n * d[metric].n) + ' / ' + d[metric].n + ' 条'
              : d.n + ' 题') +
          ' · 点击筛选该组';
        return `<td><a class="heat-cell" href="${text(url)}" aria-label="${text(r.id + ' · ' + title + ' · ' + pct(n))}" title="${text(title)}" style="--level:${Math.round(score * 100)}%;color:${score > 0.6 ? 'white' : '#204a3f'}">${pct(n)}</a></td>`;
      })
      .join('')}</tr>`,
      )
      .join('')}</tbody></table></div>
    <div class="heat-foot tiny">点击色块仅查看该组试验。颜色越深，表现越好。${metric === 'cer' ? ' 字符错误率越低越好，超过 100% 也以最浅色显示。' : ''}</div>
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
  document.title = '排行榜 · Motion2Meaning';
  main.innerHTML = `<div class="board">
    <div class="page-title"><div><a class="matrix-back" href="${matrixRoute()}">${icon('layout-grid')}全部场景</a><h1>模型排行榜</h1><span class="tag subtag">${datasetSource(s)}</span></div>
      <div class="actions">${getAction('dataset', 'info', '排名规则')}${possibleLeft().length ? getAction('compare', 'git-compare-arrows', '对比实验') : ''}${entries.length ? getAction('csv', 'download', '导出 CSV', 'button primary') : ''}</div></div>
    <div class="board-filter">
      <div>${familySelect()}${splitSelect('board-split', boardSplit)}</div>
      ${segments('board-track', { all: '全部赛道', ...Object.fromEntries(available.map((k) => [k, tracks[k]])) }, boardTrack)}
      ${entries.length ? select('metric', '排名指标', Object.fromEntries(Object.entries(measures).filter(([k]) => entries.some((r) => measure(r.report.overall, k) != null))), metric, 'small-sort') : ''}
    </div>
    <div class="dataset-line">${icon('layers')}<b>${text(fmtFamily(s.family))}</b><span>${text(s.language || modes[s.coverage])}</span>
      <span>${s.n} 题 · ${s.n / 2} 对 A/B</span><span class="mono" title="${s.id}">${s.id.slice(0, 10)}</span>
      <span class="right">${boardSplit === 'dev' ? '开发集仅供调试' : '按同一分集独立排名'} · ${measures[metric]}${metric === 'cer' ? ' ↑' : ' ↓'}</span>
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
        ? `<details class="panel excluded" open><summary>未参与排名的实验 <span class="counter">${excluded.length}</span></summary>
      <div class="table-scroll"><table><thead><tr><th>实验记录</th><th>赛道</th><th>进度</th><th>原因</th><th>状态</th></tr></thead>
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
    <div class="notice">${icon('info')}<span>每次运行独立展示。成对全对要求同一模态、同一轮的 A、B 两题全部事实匹配。${s.note ? text(s.note) : ''}${s.source === 'synthetic' ? '合成书写结果仅验证公开题库，不能代表真人唇读、书写或手语能力。' : ''}</span></div>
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
  close.insertAdjacentHTML('beforebegin', iconBtn('copy-comparison', 'link', '复制对比链接'));
}
function openComparison(params) {
  const left = params.get('left'),
    right = params.get('right');
  if (!left && !right) return;
  const one = boardView().entries.find((r) => r.id === left);
  const other = data.runs.find((r) => r.id === right);
  const pairs = align(one, other, data.tasks);
  if (!pairs) {
    toast('未找到这两次可对比的实验，请核对本机数据与分集');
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
  if (!left) return toast('请等待第二个可对比的实验完成');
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
  ) => `<div class="compare-choice"><div class="section-title"><h3>${side}侧实验</h3>${trackTag(r)}</div>
    ${select(side === '左' ? 'compare-left' : 'compare-right', side + '侧实验', opts(side === '左' ? choices : peers), r.id)}
    <div class="tiny">${text(fmtFamily(asSuite(r).family))} · ${splitName(asSuite(r).split)} · ${text(method(r))}</div>
    <div class="compare-stat"><span>成对全对 <b>${pct(r.report.overall.pair.accuracy)}</b></span><span>单题全对 <b>${pct(r.report.overall.accuracy)}</b></span></div></div>`;
  const groups = { both: '两侧全对', left: '仅左侧全对', right: '仅右侧全对', neither: '两侧均未全对' };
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
    <td><a href="${taskLink(task)}" title="回看视频">${smallLabel(task)}</a></td>
    <td class="message-cell"><button data-action="read-comparison" data-value="${task.name}" title="对照两份提交">${text(task.text)}${icon('chevron-right')}</button></td>
    <td><a href="${jobLink(left, task)}" aria-label="左侧试验 ${text(identifier(task))}">${tag(a)}${icon('arrow-up-right')}</a></td>
    <td><a href="${jobLink(right, peer)}" aria-label="右侧试验 ${text(identifier(peer))}">${tag(b)}${icon('arrow-up-right')}</a></td>
    ${first ? `<td rowspan="2">${groups[group]}</td>` : ''}</tr>`;
  const pValue = mcnemarP(
    pairs.filter((p) => p.group === 'left').length,
    pairs.filter((p) => p.group === 'right').length,
    6,
  );
  dialog(
    '逐对比较 · ' + pairs.length + ' 组',
    `
    <div class="compare-choices">${summary(left, '左')}${summary(right, '右')}</div>
    <p class="minor compare-note">${left.suite !== right.suite ? '两种合成视频按相同参考消息配对。时长、书写缩放和位置均可能变化。' : '同一分集、同一批任务。'}按计分对计算的双侧 McNemar p ${pValue === 0 ? '&lt; 0.000001' : '= ' + pValue.toFixed(6)}。多机位、多人和多路可能重复同一事实对，按内容聚类的结果见 m2m compare。${left.track !== right.track ? '跨赛道仅用于诊断，名次分开计算。' : ''}</p>
    <div class="compare-groups">${columns}</div>
    <div class="section-title"><h3>样本明细 · ${items.length} 组</h3>${select('compare-filter', '对比筛选', { all: '全部消息对', changed: '单题结果有变化', ...groups }, filter)}</div>
    <p class="tiny">点击参考消息并排看两份提交，也可以点击得分标签单独复盘。</p>
    ${items.length ? `<div class="table-scroll compare-scroll"><table><thead><tr><th>任务</th><th>参考消息</th><th>左侧</th><th>右侧</th><th>成对结果</th></tr></thead><tbody>${items.map((p) => row(p.A, p.group, true) + row(p.B, p.group, false)).join('')}</tbody></table></div>` : empty('没有符合条件的消息对', '可切换到全部消息对。', 'git-compare')}`,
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
    { [group.A.task.name]: 'A 侧', [group.B.task.name]: 'B 侧' },
    task.name,
  );
  if ($('.compare-scroll')) comparison.listPosition = $('.compare-scroll').scrollTop;
  dialog(
    '对照两份提交 · ' + text(identifier(task)),
    `<div class="section-title">
    ${getAction('compare-back', 'chevron-left', '返回逐对比较', 'link')}${pairButtons}</div>
    <div id="pair-output" aria-live="polite"><div class="loading"><span class="spinner"></span>读取两次提交…</div></div>`,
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
      if (!t.facts) return '<td class="muted">未计分</td>';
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
        <div class="section-title"><h3>${i ? '右' : '左'}侧 · ${text(method(run))}</h3>${tag(state)}</div>
        <a class="link" href="${jobLink(run, item)}">${text(run.id)}${icon('arrow-up-right')}</a>
        <div class="tiny">${text(jobName(run))} · ${text(fmtFamily(asSuite(run).family))}</div>
        <div class="comparison-text">${transcript ? (!canTranscribe(item.mode) ? text(transcript) : compare(transcript, item.text)) : '无法提取独立转录'}</div>
        ${diagnostic.failure ? `<div class="bad">${text(failures[diagnostic.failure])} ${text(diagnostic.unknown_keys.join('、'))}</div>` : ''}
        <p class="tiny">模型执行 ${time(trial.phases.agent_execution?.seconds)}</p>
        ${snippet(trial.answer || '（空文件）')}
      </section>`;
    };
    target.innerHTML = `<div class="reference-message"><span>参考消息</span><strong>${text(task.text)}</strong>
      <a class="link" href="${taskLink(task)}">${icon('video')}回看</a></div>
      <div class="compare-choices">${trials.map(submission).join('')}</div>
      <h3>归一化事实</h3>
      <div class="table-scroll"><table class="compare-fields"><thead><tr><th>字段</th><th>参考值</th><th>左侧</th><th>右侧</th></tr></thead>
      <tbody>${keys
        .map(
          (
            k,
          ) => `<tr><td>${text(k)}${task.target === k ? '<small class="key-indicator">变化项</small>' : ''}</td>
      <td>${display(truth[k])}</td>${trials.map((t) => value(t, k)).join('')}</tr>`,
        )
        .join('')}</tbody></table></div>
      <p class="tiny compare-note">格式无效的回答不作逐字段计分。点击实验名可查看实际输入、提示和执行过程。</p>`;
  } catch {
    if (target.isConnected)
      target.innerHTML = empty(
        '无法同时读取两次试验',
        '记录可能已更新。请刷新后重新选择实验。',
        'circle-alert',
      );
  }
}

function smallLabel(t) {
  return `<span class="mono">${text(label(t))}</span>${trialCaption(t)}`;
}

function guide() {
  dialog(
    '评测协议 · 见意',
    `<p>模型独立观察一段无声视频，转录、翻译或描述动作，再把任务指定的事实填写为 JSON。对照组按语义、数字、顺序或动作方向划分，具体规则见各场景。</p>
    <h3>如何读榜</h3>
    <dl class="definitions">
    <div><dt>成对全对率</dt><dd>A/B 全部事实均正确才记为一组通过。默认按此项降序，数值相同并列。</dd></div>
    <div><dt>单题全对率</dt><dd>答案格式有效，归一化事实集合与参考完全一致。逐字转录另计。</dd></div>
    <div><dt>关键命中率</dt><dd>有效提交中的目标字段与参考一致。其他字段单独计分。标准和等时书写须提交“事项”，省略“否定”视为肯定。</dd></div>
    <div><dt>事实 F1</dt><dd>全体正确键值对数的两倍除以预测与参考键值对总数。</dd></div>
    <div><dt>转录与 CER</dt><dd>仅书写和唇读比较归一化文字，手语和操作手势只比较事实。无效提交作全删处理。字符错误率可大于 100%，越低越好。</dd></div>
    <div><dt>原始转录诊断</dt><dd>单独读取唯一的 text。即使 facts 格式不合格，也可检查转录是否正确。只供复盘，不改变正式成绩。</dd></div>
    <div><dt>三路全对率</dt><dd>同一消息、同一轮的唇读、书写和手语均全对。只用于完整三模态数据。</dd></div>
    <div><dt>双视角全对率</dt><dd>同一手语者表达同一个词，正面和左侧录像分别交给模型，两次都答对才算通过。这项指标可按词义类别或手语者分解。</dd></div>
    </dl>
    <h3>运行与复核</h3><p>Native 单次接收原片。Agent 可以使用工具。开发集监督赛道使用开发集标签训练固定分类器，只在测试集上评估。各赛道与分集分别比较。只显示同一任务摘要下每题一次、独立验证并能从原始答案复算的完整运行。对照与未完成实验单列。</p>
    <p>这是评测方的本地界面，包含参考答案。隐藏答案只改变显示。任务列表、配对信息和实验记录不输入模型。</p>
    <h3>键盘操作</h3><div class="shortcuts"><span><kbd>/</kbd> 搜索</span><span><kbd>空格</kbd> 播放或暂停</span><span><kbd>←</kbd> <kbd>→</kbd> 逐帧查看</span><span><kbd>Esc</kbd> 关闭弹窗</span></div>`,
  );
}
function dataset() {
  const s = current.page === 'tasks' ? asSuite(openTask) : boardView().s;
  const rows = group(s);
  dialog(
    '任务集与排名规则',
    `<p>${text(fmtFamily(s.family))} · ${splitName(s.split)} · ${text(s.language || modes[s.coverage])} · ${s.n} 题</p>
    <p>${s.note ? text(s.note) : s.family === 'tasks-controlled' ? '每个 A/B 对的总帧数一致，同一对共用书写几何变化。仍保留落笔标记。' : s.source === 'synthetic' ? '合成无墨迹书写使用汉字笔顺驱动的笔杆。落笔标记、固定字距和视频时长都可能提供线索。' : '真人任务只在本地展示。请按采集许可使用。'}</p>
    ${keyValues(
      Object.fromEntries(
        Object.entries(dims)
          .filter(([k]) => rows.some((t) => t.dimension === k))
          .map(([k, [v]]) => [v, rows.filter((t) => t.dimension === k).length + ' 题']),
      ),
    )}
    ${s.audit ? `<h3>成片审计</h3>${keyValues(auditInfo(s.audit))}` : ''}
    ${s.source === 'public' ? `<h3>评分口径</h3><p>${scoreNote(s)}</p>` : ''}<h3>分集摘要</h3>${snippet(s.id)}
    <p>摘要包含每题 Harbor 内容、分组和参考字段。完整分集经过单独验证和答案复算后入榜。Native、Agent 与开发集监督分开排序。开发集监督模型事先知道可选类别，使用开发集训练权重。同一模型的多次运行逐次展示，不挑选最高分。默认按成对全对率排序，点击表头可切换比较项。</p>
    ${getAction('guide', 'book-open', '查看完整协议')}`,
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
      dialog('试答一题', '');
      closeMonitor = practice($('#dialog .dialog-body'), data, { text, icon, fmtFamily });
      break;
    case 'view-input': {
      const img = el.querySelector('img');
      dialog('模型实际输入', '<div class="input-zoom"></div>');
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
          el.setAttribute('aria-label', '对比链接已复制');
          setTimeout(() => {
            el.innerHTML = icon('link');
            el.setAttribute('aria-label', '复制对比链接');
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
        '参考答案 · ' + text(identifier(openTask)),
        snippet({ text: openTask.text, facts: openTask.facts }) +
          getAction('copy-reference', 'copy', '复制 JSON'),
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
  document.title = '数据概览 · Motion2Meaning';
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
    document.title = '评测场景 · Motion2Meaning';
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
    $('#running').title = running + ' 个实验进行中';
    const warn = $('#banner');
    warn.hidden = !data.issues.length;
    warn.textContent = data.issues.length
      ? '以下记录暂未通过读取或一致性核对，已跳过 · ' + data.issues.map((i) => i.id).join('、')
      : '';
    if (manual) detailsCache.clear();
    if (!current || JSON.stringify(old?.suites) !== JSON.stringify(data.suites)) render();
    else if (changed || manual) {
      const { page, id, trial } = whichPage();
      if (page === 'scenes') {
        for (const el of $$('[data-scene-count]'))
          el.textContent =
            data.runs.filter((r) => r.eligible && asSuite(r).family === el.dataset.sceneCount).length +
            ' 项成绩';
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
    if (manual) toast('已重新读取 Harbor 记录');
  } catch (err) {
    console.error(err);
    if (!current)
      main.innerHTML = empty('暂时无法读取评测数据', '请确认本地服务正在运行，再刷新页面。', 'circle-alert');
    $('#banner').hidden = false;
    $('#banner').textContent = '本地数据读取失败，稍后将自动重试。';
  } finally {
    busy = false;
    button.classList.remove('spinning');
  }
}
window.addEventListener('hashchange', render);
if (offline) {
  $('[data-action="refresh"]').hidden = true;
  $('.tools').classList.add('offline');
  $('.tools').insertAdjacentHTML('beforeend', '<span class="offline-label">离线快照</span>');
} else {
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) refresh();
  });
  setInterval(() => {
    if (!document.hidden) refresh();
  }, 8000);
}
refresh();
