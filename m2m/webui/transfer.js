import { load } from './source.js';
import { attachMonitor, monitorMarkup } from './sync.js';

const modalities = { lip: '口型', write: '笔杆', sign: '国家通用手语' };
const modes = Object.keys(modalities);
const groups = {
  balanced: '新人员复验', conditions: '同人换条件', sensitivity: '去掉鹅与驴', initial: '首轮测试',
};
const originalLabels = { lip: '普通发音', write: '均匀采样', sign: '正面手语' };
const changedLabels = { lip: '耳语', write: '变速笔杆', sign: '侧面手语' };
const methods = {
  specialized: '分路处理',
  arc_only: '事后 · 只改笔杆',
  mixed: '事后 · 两种条件合训',
  routed: '事后 · 已知条件分开训练',
  extended_temporal: '扩大训练 · 时间金字塔',
  extended_pooled: '扩大训练 · 无序运动',
  specialized_shuffle: '分路处理 · 乱序',
  temporal: '时间金字塔',
  pooled: '无序运动',
  shuffle: '时间金字塔 · 乱序',
  middle: '中帧重复',
  duration: '仅用帧数',
};
const descriptions = {
  balanced: '5 位说话人、2 种笔杆变换、5 位手语者。每人覆盖相同的 16 个词。',
  conditions: '与新人员复验一一配对。固定词、人员和模型，改为耳语、变速笔杆和侧面手语。下方五项计改变后的成绩。',
  sensitivity: '6 位说话人、2 种笔杆变换、5 位手语者。所有人均去掉标签有冲突的那一对，保留 14 个词。16 类打分不变。',
  initial: '2 位说话人、2 种笔杆变换、3 位手语者。16 个词在训练和测试中都出现，表达人按分集隔离。',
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
    <div class="section-title"><h2>换条件后，哪些判断保留了？</h2></div>
    <div class="table-scroll"><table><thead><tr><th>原条件 → 新条件</th><th>都答对</th>
      <th>对转错</th><th>错转对</th><th>同样答错</th><th>两次均成对全对</th>
      </tr></thead><tbody>${rows}</tbody></table></div>
    <p>三路全对从 ${original.three} 变为 ${changed.three}，同一组合两次都答对
      <strong>${both.three} / ${totals.three.n}</strong>。A、B 六项全对从 ${original.six} 变为 ${changed.six}，
      两次都通过 <strong>${both.six} / ${totals.six.n}</strong>。同样答错只包括两次给出同一错误词的判断。</p>
    </section>`;
}

export function transferPage(main, params, { text, icon, canonicalRoute }) {
  document.title = '同词换人 · Motion2Meaning';
  const root = document.createElement('div');
  root.className = 'board xfer';
  main.replaceChildren(root);
  root.innerHTML = '<div class="loading">正在核对视频和分类结果…</div>';
  const controller = new AbortController();
  const opts = { signal: controller.signal };
  let stop, study, state;
  const back = '<a class="button" href="#/data">数据概览</a>';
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
      ['三路全对', totals.three], ['六项全对', totals.six]];
    const metric = ([name, value]) => `<div><small>${name}</small>
      <div><b>${hitText(value)}</b> <span>${pct(value)}</span></div>
      <progress aria-label="${name}" value="${value.exact}" max="${value.n}"></progress></div>`;
    const caption = (item) => {
      const answer = item.answers[method][scope];
      const hit = answer === item.text;
      const names = group !== 'conditions' ? modalities :
        item.split === 'conditions' ? changedLabels : originalLabels;
      return `<small>${item.side} · ${names[item.mode]}</small><strong>${text(item.text)}</strong>
        <span class="xfer-result ${hit ? 'good' : 'miss'}">${hit ? '命中' : answer ? '预测 ' + text(answer) : '平分'}</span>`;
    };
    const selectors = modes.map((m, i) => select(m, ['说话人', '笔杆变换', '手语者'][i],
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
    const views = group === 'conditions' ? select('view', '画面对照', {
      pair: '新条件 · A 与 B', A: words[0].word + ' · 原与新', B: words[1].word + ' · 原与新',
    }) : '';
    const actorRows = modes.flatMap((m) => Object.entries(totals.by_actor[m]).map(([id, value]) =>
      `<tr><th scope="row">${modalities[m]} · ${text(id)}</th><td>${hitText(value)}</td>
       <td>${value.exact_pairs} / ${value.pairs}</td><td>${value.ties}</td></tr>`)).join('');
    stop?.();
    root.innerHTML = `
      <div class="page-title">
        <div><h1>同词换人</h1><span class="tag neutral">监督诊断 · 不入榜</span></div>
        <div class="actions">${back}</div>
      </div>
      <div class="xfer-filter">
        ${select('group', '样本', groups)}
        ${select('method', '方法', Object.fromEntries(options.map((m) => [m, methods[m]])))}
        ${select('scope', '候选', { full: '固定 16 词', options: '配对二选一' })}
      </div>
      <div class="xfer-note">${n} 段视频。 ${descriptions[group]}
        ${scope === 'options' ? '<b>仅在计分时比较参考词与同对另一词，已提供含答案的候选。</b>' : '分类分数并列最高时不给分。'}
        ${adapted ? '<b>看过换条件结果后追加，使用逐笔等弧长匹配。' +
          (method === 'routed' ? '此项推理时额外提供发音条件或机位。' :
            method === 'mixed' ? '此项将两条件合训，推理时不给条件标签。' : '口型与手语保留原模型。') + '</b>' : ''}</div>
      <section class="panel xfer-metrics" aria-label="全组结果">${metrics.map(metric).join('')}</section>
      <div class="xfer-note">每词有 ${totals.three.n / (pairs.length * 2)} 种人员与笔杆组合。联合分数会复用同一段视频，独立内容只有 ${pairs.length} 对。六项全对要求同一组合把 A、B 两侧的三路都答对。各组合三路全对 ${totals.three.range.join('–')} 词，六项全对 ${totals.six.range.join('–')} 对。</div>
      ${group === 'conditions' ? changePanel(study.changes[scope][method], totals) : ''}
      <section class="panel xfer-lab">
        <div class="xfer-filter"><h2>逐对看结果</h2>${selectors}${views}
          <span class="xfer-total">${group === 'conditions' ? '新条件' : '当前组合'} · 三路 ${three} / ${pairs.length * 2}　六项 ${six} / ${pairs.length}</span>
        </div>
        <div class="xfer-pairs" role="group" aria-label="选择内容对，每字显示三路命中数">${pairTabs}</div>
        <div class="xfer-screen">${monitorMarkup(items, { icon, caption })}</div>
        <p class="tiny">播放的是原始评测片段。乱序、中帧与帧数对照只改变分类器的输入。手语为有序图片，播放速度不代表实际速度。${group === 'conditions' ? '耳语和普通发音录制于不同次，手语机位的采样时刻可能不同。' : ''}</p>
      </section>
      <section class="panel xfer-table"><div class="section-title"><h2>同一批视频，各种方法</h2></div>
        <div class="table-scroll"><table><thead><tr><th>切换方法</th><th>口型</th><th>笔杆</th><th>手语</th><th>三路全对</th><th>六项全对</th></tr></thead>
        <tbody>${comparison}</tbody></table></div>
        <p>原模型每词每路用 2 个开发样本。时间金字塔使用分段变化，无序运动只汇总整段变化。
        ${group === 'initial' ? '' : '扩大训练和分路处理使用首轮全部数据。分路处理在口型上定位口部并对齐时间，书写上匹配笔影轨迹，手语沿用无序运动。'}
        ${options.includes('mixed') ? '事后对照采用等弧长笔迹。合训与分开训练增加首轮人员的耳语和侧面手语。分开训练需要已知条件。' : ''}</p>
        <details><summary>按表达人和笔杆变换查看本方法</summary>
        <div class="table-scroll"><table><thead><tr><th>来源</th><th>单题</th><th>成对</th><th>并列</th></tr></thead>
        <tbody>${actorRows}</tbody></table></div></details>
      </section>
      <section class="xfer-credit"><h2>材料与边界</h2>
      <p>三路都在同一批词上训练和测试，换人时保持词表不变。合成笔杆改变几何参数，变速对照另改变停留时间。复验中有一段“鹅”的声调标注与词表冲突，未计分。主分析只纳入词表完整者。去掉“鹅／驴”整对后可纳入所有复验人员。</p>
      <p>单音节口型由 Jian Zhou 提供，取自 <a href="https://zenodo.org/records/17424107">An Audio-Visual Whisper Database in Chinese</a>，固定框裁剪并去音轨。国家通用手语由 Siyuan Jing 提供，取自 <a href="https://doi.org/10.6084/m9.figshare.27261843.v3">NationalCSL-DP v3</a>，按原序转为视频。两者均按 <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> 署名。书写按 Hanzi Writer Data 2.0.1 的笔顺中线合成，见配套项目中的文鼎公共授权书。</p></section>`;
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
    if (!controller.signal.aborted) root.innerHTML = '<div class="notice warn">换人实验的素材或记录未通过核对。' + back + '</div>';
  });
  return () => { controller.abort(); stop?.(); };
}
