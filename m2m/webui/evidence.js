import { load, media } from './source.js';

const models = { qwen: 'Qwen3-VL 2B', smol: 'SmolVLM 500M', intern: 'InternVL 3.5 1B' };
const conditions = {
  board: '工具图 · 原提交',
  'board-json': '工具图 · 约束',
  'blank-json': '空白图 · 约束',
  'board-text': '工具图 · 只答内容',
  native: '原片 · 原提交',
  'video-json': '原片 · 约束',
  'middle-json': '单帧重复 · 约束',
  'shuffle-json': '乱序拼图 · 约束',
};
const modes = { lip: '口型', write: '书写', sign: '手语' };
const views = { board: '原工具图', blank: '白图', middle: '重复中间帧', shuffle: '乱序拼图' };
const route = (suite, name) => '#/data/probes?suite=' + suite.id.slice(0, 12) + (name ? '&clip=' + name : '');

function choiceTable(choice) {
  if (!choice) return '';
  const rows = Object.entries(choice).flatMap(([key, group]) =>
    Object.entries(group.by_mode).map(([mode, x]) =>
      `<tr><th scope="row">${views[key]}</th><td>${modes[mode]}</td>
        <td>${x.stable} / ${x.clips}</td><td>${x.strict_clips} / ${x.clips}</td>
        <td>${x.strict_pairs} / ${x.pairs}</td><td>${x.matched}</td><td>${x.reversed}</td><td>${x.tied}</td></tr>`));
  return `<details class="probe-choice"><summary>给出两个候选后能否分清 · Qwen3-VL 2B</summary>
    <p>同一对的两个答案放在选项里，每段视频各问两次，交换 A 和 B 的位置。选同一内容算稳定。两段、两种顺序都答对才算严格成对。</p>
    <div class="table-scroll"><table><thead><tr><th>图片</th><th>表达</th><th>换位稳定</th><th>两序均对</th><th>严格成对</th><th>正配</th><th>反配</th><th>并列</th></tr></thead>
    <tbody>${rows.join('')}</tbody></table></div>
    <p class="tiny">相对配对只比较正确和错误候选的首步分数差。两段视频、两种次序的分差之和为正记正配，为负记反配。微小分差也会改变配对结果。白图用于检查固定偏好。</p></details>`;
}

function choiceDetail(choice, name, text) {
  if (!choice) return '';
  const rows = Object.entries(choice).flatMap(([key, group]) => {
    const t = group.trials[name];
    if (!t) return [];
    const answer = x => `A ${text(x.choices[0])}　B ${text(x.choices[1])}　→ ${x.logits[0] === x.logits[1] ? '平分' : text(x.raw)}`;
    return [`<tr><th scope="row">${views[key]}</th>${t.calls.map(x => '<td>' + answer(x) + '</td>').join('')}
      <td>${t.strict ? '两序均对' : t.stable ? '两序均错' : '偏好不稳定'}</td><td>${t.correct_margin.toFixed(3)}</td></tr>`];
  });
  return `<h3>二选一 · Qwen3-VL 2B</h3>
    <div class="table-scroll"><table><thead><tr><th>图片</th><th>第一次</th><th>交换选项后</th><th>判定</th><th>正确项平均分差</th></tr></thead>
    <tbody>${rows.join('')}</tbody></table></div>
    <p class="tiny">分差取首步两个字母未经归一化的分数之差，按选项次序求均值。大于零表示平均更偏好正确内容。</p>`;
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
  const back = `<div class="actions">${data.transfer ? '<a class="button" href="#/data/transfer">同词换人</a>' : ''}<a class="button" href="#/data">返回数据概览</a></div>`;
  if (!suite) {
    main.innerHTML = '<div class="notice">当前目录没有三路诊断记录。' + back + '</div>';
    return;
  }
  document.title = '三路诊断 · Motion2Meaning';
  const tasks = data.tasks.filter(t => t.suite === suite.id).sort(sortTask);
  const container = document.createElement('div');
  container.className = 'board probe-page';
  main.replaceChildren(container);
  container.innerHTML = '<div class="loading">核对实验记录…</div>';
  let panel;
  try {
    panel = await load('/api/probes/' + suite.id);
  } catch {
    container.innerHTML = '<div class="notice warn">诊断记录无法读取，请检查实验文件与分集。' + back + '</div>';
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
    <div class="page-title"><div><h1>三路诊断</h1><p class="minor">独立诊断实验 · 新结果不参与 Harbor 排名</p></div>${back}</div>
    <nav class="probe-tabs" aria-label="诊断分集">${suites.map(s => `<a href="${route(s)}" class="button ${s === suite ? 'primary' : ''}">${text(s.title)} · ${splitName(s.split)}</a>`).join('')}</nav>
    <section class="panel probe-panel">
      <h2>输出格式和视觉输入如何影响成绩</h2>
      <p class="minor">绿色行为各模型的相同工具图和答案约束。口型、手语使用 16 帧拼图，书写使用恢复的轨迹图。各模型的分词和图像处理不同。</p>
      <div class="table-scroll"><table>
        <thead><tr><th>模型</th><th>输入与输出</th><th>可解析</th><th>口型正确</th><th>书写正确</th><th>手语正确</th><th>A/B 全对</th><th>三份合格</th><th>三路全对</th></tr></thead>
        <tbody>${all.map(row).join('')}</tbody>
      </table></div>
      <p class="tiny">原提交来自原有快照。约束条件只允许词表中的字或一至四位数字，并强制转录与事实一致。只答内容按纯文本匹配。单帧和乱序只测口型与手语，缺少第三路，相关项以横线表示。</p>
      ${suite.profile === 'digits-v1' ? '<p class="notice">多位号码由单数字片段拼接。在允许跨题查找单数字原片的对照中，仅凭逐帧亮度就能还原本分集全部口型和手语拼接顺序。此对照没有识别数字含义。</p>' : ''}
      ${choiceTable(panel.choice)}
    </section>
    <section class="panel probe-panel">
      <div class="section-title"><h2>${icon('scan-text')}逐题核对</h2><select aria-label="选择消息和表达" id="probe-clip">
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
      const outcome = item.exact ? '正确' : item.valid ? '答错' : '无法解析';
      return `<tr><th scope="row">${models[model]}</th><td>${conditions[c]}</td><td>${outcome}</td>
        <td>${item.visual_tokens}</td><td><pre>${text(item.raw || '（空提交）')}</pre></td></tr>`;
    };
    container.querySelector('#probe-trial').innerHTML = `
      <div class="probe-links">${related.map(o => `<button type="button" data-probe="${o.name}">${o.side === t.side ? '同一内容 · ' + modes[o.mode] : '对照题 · ' + text(o.text)}</button>`).join('')}</div>
      <div class="probe-media">
        <figure><video controls playsinline muted preload="metadata" src="${media('/media/' + t.name)}"></video><figcaption>原片 · ${modes[t.mode]}</figcaption></figure>
        <figure><img src="${media('/api/input/' + panel.inputs[t.name])}" alt="本题工具图"><canvas hidden aria-label="本题对照图预览"></canvas><figcaption>
          <label>切换输入　<select id="probe-view">${options.map(([c, label]) => `<option value="${c}">${label}</option>`).join('')}</select></label>
        </figcaption></figure>
      </div>
      <p>参考答案 <b>${text(t.text)}</b>　<a href="${taskLink(t)}">查看题面与来源 ${icon('arrow-up-right')}</a></p>
      <div class="table-scroll"><table><thead><tr><th>模型</th><th>输入与输出</th><th>判定</th><th>视觉 token</th><th>原始回答</th></tr></thead>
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
