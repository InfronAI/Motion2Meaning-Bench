import { load, media } from './source.js';
import { attachMonitor, monitorMarkup } from './sync.js';
import { hasTrace, tracePainter } from './player.js';
export const publicFamilies = [
  'tasks',
  'tasks-controlled',
  'tasks-words',
  'tasks-digits',
  'tasks-lip',
  'tasks-syllables',
  'tasks-grid',
  'tasks-csl',
  'tasks-csl-sparse',
  'tasks-sign',
  'tasks-gesture',
];

export const glyph = { all: 'layers', lip: 'audio-lines', sign: 'hand', gesture: 'hand', write: 'pen-line' };
export const modes = { write: '无墨迹书写', sign: '手语', lip: '唇读', gesture: '隔空手势', all: '三路对照' };
export const hasViews = (s) => ['csl-v1', 'csl-sparse-v1'].includes(s.profile);
export const viewLabel = (key) => ({ front: '正面', left: '左侧' })[key];
export const recordingLabel = (t) =>
  t.view ? viewLabel(t.view) + ' · 手语者 ' + t.signer : '第 ' + t.take + ' 轮';
export const modeLabel = (t) =>
  t.mode === 'lip'
    ? t.profile === 'grid-v1'
      ? '英语唇读'
      : '普通话唇读'
    : t.mode === 'sign'
      ? t.source === 'public' || t.profile === 'continuous-digits-v1'
        ? hasViews(t) || t.profile === 'words-v1'
          ? '国家通用手语'
          : '台湾手语'
        : '中国手语'
      : modes[t.mode];
export const stimulus = (t) =>
  hasTrace(t)
    ? '合成书写'
    : t.stimulus === 'frames'
      ? '实拍抽帧'
      : t.stimulus === 'sequence'
        ? '真人片段拼接'
        : '真人实拍';
export const sourceLabel = (s) =>
  s.source === 'synthetic'
    ? '合成书写'
    : s.source === 'human'
      ? '本地采集'
      : s.coverage === 'all'
        ? '实拍 + 合成'
        : s.profile === 'csl-sparse-v1'
          ? '实拍抽帧'
          : '公开实拍';
export const canTranscribe = (mode) => ['write', 'lip', 'all'].includes(mode);
export const auditInfo = (a) => ({
  时长不同的对照组: a.pairs_with_different_lengths + ' / ' + a.pairs,
  已解码视频帧: a.frames.toLocaleString('zh-CN'),
  ...(a.source_clips != null
    ? {
        来源片段: a.source_clips + ' 段',
        ...(a.stimuli?.sequence ? { 实拍片段拼接: a.stimuli.sequence + ' 题' } : {}),
      }
    : { 接触状态错误: a.contact_errors + ' 帧', 平均定位偏差: a.mean_error_px + ' px' }),
});

export function scoreNote(s) {
  return (
    {
      'words-v1':
        '三路共用 16 个候选词，词表公开且排序固定。按提交的词义评分。同一个词的口型、笔杆和手语都答对才算三路全对。单音节可能存在相近口型。',
      'digits-v1':
        '号码逐位核对，保留顺序和重复数字。三路全对要求同一号码的口型、书写和手语独立作答且全部正确。文字指标只统计唇读和书写。',
      'syllables-v1':
        '在固定的 12 字词表中选出读音对应的汉字。每对使用同一个声母和声调，只改变韵母。第 1、2 轮分别为两位说话人。测试时换人，词表保持一致。',
      'mandarin-v1': '正式成绩看主要动词是否正确。整句转录另计全对率和字符错误率。动词答对不等于读出整句。',
      'csl-v1':
        '按词义和列出的同义表达评分。同一人、同一词的正面和左侧分别作答，两次都正确才计入双视角全对数。两个机位无需逐帧对齐。',
      'csl-sparse-v1':
        '按词义和列出的同义表达评分。同一人、同一词的正面和左侧都正确才算双视角全对。图片按顺序播放，播放速度仅供查看。',
      'tsl-v1':
        '正式成绩核对中文词义。接受事先列出的同义词和部分繁简写法，不按逐字转录评分。样本没有按不同手语者划分。',
      'gesture-v1':
        '动作类型和方向都正确才算全对。关键命中率只核对方向。忽略预备和收手动作，以观看者视角为准。',
      'grid-v1': '同时核对动作、颜色、字母和数字。关键命中率单看数字。整句转录与字符错误率另计。',
    }[s.profile] || ''
  );
}
export function creditsPanel(t, s, d, blind, { text, icon }) {
  const citation = (r) => `<article class="citation">
    <h3><a class="link" href="${text(r.link)}" target="_blank" rel="noreferrer">${text(r.title)} ${icon('arrow-up-right')}</a></h3>
    <p>${text(r.credit)} · <a class="link" href="${text(r.terms)}" target="_blank" rel="noreferrer">${text(r.license)}</a></p>
    <p>${text(r.change)}</p>
  </article>`;
  return `<div class="padded references">
    <h3>${icon('badge-check')}${text(s.title)} · ${text(stimulus(t))}</h3>
    <p>${text(s.note)}</p><p>${scoreNote(s)}</p>
    ${
      blind
        ? '<p>显示参考答案后可查看素材出处与可接受的答案。</p>'
        : `
      ${d.accepted?.length ? `<p>本题「${text(t.target)}」也接受 ${d.accepted.map(text).join('、')}。</p>` : ''}
      ${hasTrace(t) ? `<article class="citation"><a class="link" href="https://registry.npmjs.org/hanzi-writer-data/-/hanzi-writer-data-2.0.1.tgz" target="_blank" rel="noreferrer">hanzi-writer-data 2.0.1 ${icon('arrow-up-right')}</a> · Make Me a Hanzi · Arphic Public License<p>根据汉字笔顺中线生成笔杆运动。轨迹由播放界面从像素中复原。</p></article>` : d.references.map(citation).join('')}
    `
    }
  </div>`;
}

const cards = {
  'syllables-v1': [3.5, 'v04', 'B', '区分声母、声调相同的单音节，换一位说话人再试。'],
  'mandarin-v1': [1, 'l03', 'A', '看嘴部动作，转录完整短句并找出主要动词。'],
  'csl-v1': [1.5, 'c03', 'A', '看正面和左侧的完整动作，识别同一个手语词。'],
  'csl-sparse-v1': [2.5, 'f10', 'A', '从有序图片识别词义，对照不同手语者的表达。'],
  'tsl-v1': [2, 's02', 'A', '结合手形、位置和动作，翻译独立手语词条。'],
  'gesture-v1': [3, 'h06', 'A', '从观看者视角，分辨滑动、升降和推拉。'],
  'grid-v1': [4, 'g01', 'A', '读出六词口令，核对动作、颜色、字母和数字。'],
  standard: [5, 'q01', 'A', '跟随笔杆的运动，还原没有留下墨迹的中文。'],
  'matched-v1': [6, 'd01', 'B', '同组两题时长相同，检验模型是否依赖时间线索。'],
  'kinematic-v1': [6.2, 'q01', 'A', '笔端不变色，观察笔杆与阴影之间的距离，区分落笔和抬笔。'],
  'kinematic-matched-v1': [6.4, 'd01', 'B', '去掉落笔颜色标记，匹配同组时长，检查能否从笔影恢复笔迹。'],
};

export function familiesIn(data) {
  const groups = new Map();
  for (const s of data.suites) {
    if (!groups.has(s.family)) groups.set(s.family, []);
    groups.get(s.family).push(s);
  }
  const priority = (s) =>
    s.profile === 'words-v1'
      ? -1
      : s.profile === 'digits-v1'
        ? 0
        : s.source === 'human'
          ? 7
          : (cards[s.profile]?.[0] ?? 8);
  return [...groups.values()].sort((a, b) => priority(a[0]) - priority(b[0]));
}

export function scenesPage(root, data, { icon, text, fmtFamily, taskLink, sortTask, initial, onPick }) {
  const groups = familiesIn(data);
  const featured = groups.filter((pair) => ['words-v1', 'digits-v1'].includes(pair[0].profile));
  const tasksOf = (s) => data.tasks.filter((t) => t.suite === s.id);
  const all = (list) => list.reduce((count, s) => count + s.n, 0);
  const board = (list) =>
    `#/board?suite=${(list.find((s) => s.split === 'test') || list[0]).id.slice(0, 12)}&track=all&metric=pair`;
  const controller = new AbortController();
  const opts = { signal: controller.signal };
  const eligible = data.runs.filter((r) => r.eligible);
  let stopSync;
  const book = groups.filter((g) => !featured.includes(g));
  const cardsMarkup = book
    .map((list) => {
      const s = list[0];
      const [, id, side, summary] = s.source === 'human' ? [] : cards[s.profile] || [];
      const choices = tasksOf(s).sort(sortTask);
      const t = choices.find((x) => x.pair === id && x.side === side && x.take === 1) || choices[0];
      const desc =
        s.source === 'human' ? '本地采集并审核的视频。仅供授权评测使用。' : summary || s.note || '';
      const results = eligible.filter((r) => list.some((part) => part.id === r.suite));
      const leaderboard = board(list);
      const title = text(fmtFamily(s.family));
      return `<article class="collection-card panel" data-mode="${s.coverage}">
      <a href="${taskLink(t)}" class="preview-link" aria-label="浏览${title}任务">
        <div class="clip-preview" data-type="${t.mode}">
          <video muted playsinline preload="metadata" aria-hidden="true" data-preview="${t.name}" src="${media('/media/' + t.name)}"></video>
          ${hasTrace(t) ? '<canvas width="1280" height="720" aria-hidden="true"></canvas>' : ''}
          <span class="sample-type">${icon(glyph[t.mode])}${hasTrace(t) ? '合成 · 轨迹预览' : text(modeLabel(t)) + (t.stimulus === 'frames' ? ' · 抽帧' : ' · 实拍')}</span>
        </div>
        <div class="card-name"><h2>${title}</h2>${icon('arrow-up-right')}</div>
        <p>${text(desc)}</p>
      </a>
      <footer><span>${all(list)} 题</span><span data-scene-count="${text(s.family)}">${results.length} 项成绩</span>
        <a class="link" href="${leaderboard}" aria-label="查看${title}排行榜">排行榜${icon('chevron-right')}</a>
      </footer>
    </article>`;
    })
    .join('');
  const filterNames = [...new Set(book.map((g) => g[0].coverage))];
  const filters =
    filterNames.length > 1
      ? `<div class="segmented scene-filter">${['', ...filterNames]
          .map(
            (k) => `<button data-scenes-filter="${k}" aria-pressed="${!k}">${k ? modes[k] : '全部'}</button>`,
          )
          .join('')}</div>`
      : '';
  root.innerHTML = `<div class="board scenes-home">
    <div class="page-title"><div><h1>评测场景</h1><span class="tiny scene-totals">${groups.length} 个任务集 <i></i> ${data.tasks.length} 道 Harbor 任务</span></div>
    <div class="actions scene-actions">${groups.some(([s]) => s.source !== 'human') ? `<button class="button" data-action="practice">${icon('circle-help')}试答一题</button>` : ''}
    <a class="link" href="#/data">数据与采集进度 ${icon('arrow-up-right')}</a></div></div>
    ${featured.length ? '<section class="panel triad" aria-label="同一信息的三种表达"></section>' : ''}
    ${book.length ? `<div class="scene-heading"><h2>分场景评测</h2>${filters}</div><div class="scene-grid">${cardsMarkup}</div>` : ''}
  </div>`;
  if (featured.length) {
    const candidates = featured.flat().flatMap((s) =>
      tasksOf(s)
        .filter((t) => t.mode === 'lip')
        .sort(sortTask),
    );
    const region = root.querySelector('.triad');
    const remember = new Map(
      featured.map(([s]) => [
        s.profile,
        candidates.find((t) => t.profile === s.profile && (t.text === '猫' || t.facts['号码'] === '5')) ||
          candidates.find((t) => t.profile === s.profile),
      ]),
    );
    function demo(first) {
      stopSync?.();
      const current = featured.find(([s]) => s.profile === first.profile);
      const suite = current.find((s) => s.id === first.suite);
      const words = suite.profile === 'words-v1';
      remember.set(suite.profile, first);
      const items = ['lip', 'write', 'sign'].map((mode) =>
        tasksOf(suite).find((t) => t.pair === first.pair && t.side === first.side && t.mode === mode),
      );
      const caption = (t) =>
        `<a href="${taskLink(t)}">${icon(glyph[t.mode])}${text(modeLabel(t))} <span>${text(stimulus(t))}</span> ${icon('arrow-up-right')}</a>`;
      const ref = first.facts[first.target];
      const tabs =
        featured.length > 1
          ? `<div role="group" aria-label="三路任务集" class="segmented triad-tabs">
        ${featured.map(([s]) => `<button data-triad="${s.profile}" aria-pressed="${suite.profile === s.profile}">${text(s.title)}</button>`).join('')}
        </div>`
          : `<h2>${text(suite.title)}</h2>`;
      const sample = candidates
        .filter((t) => t.profile === suite.profile)
        .map(
          (t) =>
            `<option value="${t.name}" ${t.name === first.name ? 'selected' : ''}>${words ? '词语' : '号码'} ${text(t.facts[t.target])} · ${t.split === 'dev' ? '开发集' : '测试集'}</option>`,
        )
        .join('');
      region.innerHTML = `<div class="triad-head">
        <div>${tabs}<span class="tag subtag">${all(current)} 题</span>
        <p>${words ? '同一个词，分别看口型、笔尖和手语。' : ref.length > 1 ? '同一串号码，口型与手语由单个数字片段拼接。' : '同一个数字，分别看口型、笔尖和手语。'}</p></div>
        <div class="actions"><label class="select"><select aria-label="切换三路内容">${sample}</select>${icon('chevron-down')}</label>
        <a class="button primary" href="${taskLink(first)}">浏览任务${icon('chevron-right')}</a></div>
      </div>
      ${monitorMarkup(items, { caption, icon })}
      <a class="link featured-board" href="${board(current)}">${icon('trophy')}三路排行榜${icon('chevron-right')}</a>`;
      region.querySelector('.sync-footer').append(region.querySelector('.featured-board'));
      stopSync = attachMonitor(
        region.querySelector('.monitor'),
        items,
        { overlay: true, speed: 1, relative: true, previewAt: ref.length === 1 ? 0.55 : 0.5 },
        icon,
      );
      for (const tab of region.querySelectorAll('[data-triad]')) {
        tab.addEventListener('click', () => {
          const profile = tab.dataset.triad;
          if (profile === suite.profile) return;
          const next = remember.get(profile);
          onPick(next);
          demo(next);
          region.querySelector('[data-triad][aria-pressed="true"]').focus({ preventScroll: true });
        });
      }
      const picker = region.querySelector('.triad-head select');
      picker.addEventListener(
        'change',
        () => {
          const next = candidates.find((t) => t.name === picker.value);
          onPick(next);
          demo(next);
          region.querySelector('.triad-head select').focus({ preventScroll: true });
        },
        { once: true },
      );
    }
    demo(candidates.find((t) => t.name === initial) || remember.get(featured[0][0].profile));
  }
  for (const button of root.querySelectorAll('[data-scenes-filter]')) {
    button.addEventListener(
      'click',
      () => {
        root
          .querySelectorAll('[data-scenes-filter]')
          .forEach((el) => el.setAttribute('aria-pressed', String(el === button)));
        for (const card of root.querySelectorAll('.collection-card'))
          card.hidden = !!button.dataset.scenesFilter && card.dataset.mode !== button.dataset.scenesFilter;
      },
      opts,
    );
  }
  const previews = [...root.querySelectorAll('video[data-preview]')];
  for (const video of previews) {
    const row = data.tasks.find((t) => t.name === video.dataset.preview);
    const link = video.closest('.preview-link');
    let paint = null;
    function draw() {
      if (paint) paint(Math.min(row.frames - 1, Math.floor(video.currentTime * (row.fps || 30))), true);
    }
    function preview() {
      if (Number.isFinite(video.duration)) video.currentTime = video.duration * (hasTrace(row) ? 0.84 : 0.53);
    }
    video.addEventListener('loadedmetadata', preview, opts);
    video.addEventListener('seeked', draw, opts);
    if (video.readyState > 0) preview();
    if (hasTrace(row)) {
      load('/api/trace/' + row.name, opts)
        .then((value) => {
          if (controller.signal.aborted || value.sha256 !== row.sha256) return;
          paint = tracePainter(video, link.querySelector('canvas'), value.points);
          draw();
        })
        .catch(() => {});
    }
    if (matchMedia('(hover: hover) and (prefers-reduced-motion: no-preference)').matches) {
      link.addEventListener(
        'pointerenter',
        () => {
          video.currentTime = 0;
          video.loop = true;
          video.play().catch(() => {});
        },
        opts,
      );
      video.addEventListener('timeupdate', draw, opts);
      link.addEventListener(
        'pointerleave',
        () => {
          video.pause();
          preview();
        },
        opts,
      );
    }
  }
  return () => {
    controller.abort();
    stopSync?.();
    for (const v of previews) {
      v.pause();
      v.removeAttribute('src');
      v.load();
    }
  };
}
