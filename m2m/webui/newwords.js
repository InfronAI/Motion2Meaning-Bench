import { attachMonitor, monitorMarkup } from './sync.js';
import { concise, delta, hit, menu, openLab, pick, strip } from './lab.js';

const cohorts = { primary: '主分析 · 10 字', drop_word: '敏感性 · 9 字' };
const modes = { lip: '口型', sign: '国家通用手语', write: '合成笔杆' };
const phases = { original: '首批逐人留出', holdout: '另组复验' };
const liveModes = { lip: modes.lip, sign: modes.sign };
const scopes = { shared: '两路共有字', all: '本路全部可用字', without_e: '共有字去掉饿' };
const conditions = { lip: ['普通发音', '耳语'], sign: ['正面', '左侧'], write: ['均匀采样', '局部变速'] };
const methods = {
  original: '原条件', balanced: '等量混合', duplicate: '双份原条件', combined: '完整混合', changed: '仅新条件',
  arc: '逐笔等弧长', count: '仅用笔画数',
};
const steps = {
  full: '5 人 10 字', score_nine: '计分去掉“饿”', mask_one: '候选也去掉“饿”', fit_nine: '重训 9 字',
  swap_one: '替换一位训练者', add_training: '增加一位训练者', add_test: '也测试第 6 人',
};

export function classify(axis, scores) {
  const active = scores.filter((v) => v !== null);
  if (!active.length) return '无匹配';
  const best = Math.max(...active);
  return active.filter((v) => v === best).length === 1 ? axis[scores.indexOf(best)] : '并列';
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
  return `<section class="panel xfer-table"><div class="section-title"><h2>各方法在${later ? '另组人员' : '所有留出折'}上的表现</h2></div>
    <div class="table-scroll"><table><thead><tr><th>切换方法</th><th>${names[0]}</th><th>${names[1]}</th>
    <th>都对</th><th>都错</th><th>都对的比例变化</th></tr></thead><tbody>${options.map((key) => {
      const result = group[mode][key];
      const difference = (result.both - group[mode][options[0]].both) * 100 / result.n;
      return `<tr class="${method === key ? 'current' : ''}">
      <th scope="row"><button data-choice="method" data-top value="${key}" aria-pressed="${method === key}">${methods[key]}</button></th>
      ${['original', 'changed', 'both', 'neither'].map((k) => `<td>${concise(result[k])} / ${result.n}</td>`).join('')}
      <td>${key === options[0] ? '基准' : delta(difference) + ' 个百分点'}</td></tr>`;
    }).join('')}</tbody></table></div>
    <p>${mode === 'write' ? '合成轨迹按不同几何参数留出。两个方法仅用均匀采样训练。笔画相同的多个候选并列时均不给分。' :
      '双份原条件是原样重复。完整混合为每位训练者加入另一条件的录像。等量混合保持片数，每位训练者只提供一种条件，穷举两边人数最接近的分法。先逐次判分再平均，小数为期望命中数。'}</p>
    </section>`;
}

function overlapReference(data) {
  const rows = Object.entries(data).map(([key, { single, pair }]) => {
    const other = single.without_leaders;
    return `<tr><th scope="row">${methods[key]}</th>
      <td>${concise(single.observed)} / ${concise(single.mean)}</td>
      <td>${delta(single.excess)}</td><td>${concise(single.quantiles['5'])} 至 ${concise(single.quantiles['95'])}</td>
      <td>${concise(other.observed)} / ${concise(other.mean)}</td>
      <td>${concise(pair.observed)} / ${concise(pair.mean)}</td></tr>`;
  }).join('');
  return `<details class="lab-overlap"><summary>如果各路认对的总数不变，交集还有多大？</summary>
    <p>固定口型和合成书写，把手语的每个字在所有人、两种条件和训练分配下的成败整列移动。
    共 ${data.original.single.permutations.toLocaleString('zh-CN')} 种对应。每格先列实际次数，再列对应关系打散后的均值。</p>
    <div class="table-scroll"><table><thead><tr><th>训练</th><th>同字实际 / 重排均值</th>
      <th>差值</th><th>重排第 5 至 95 百分位</th><th>去掉我、耳</th><th>两字同时命中</th></tr></thead>
    <tbody>${rows}</tbody></table></div>
    <p>“我、耳”根据已知贡献选出，只从统计中同时移除，未重训。各字难度可能不同。这里是描述性的参照，分位范围不代表置信区间。</p></details>`;
}

function joint(group, text, overlap) {
  const byContent = (key) => group.joint[key].single;
  const jointRows = Object.entries(group.joint).map(([key, g]) => {
    const { single, pair } = g;
    const perWord = Object.entries(single.by_content).sort((a, b) => b[1].both - a[1].both);
    const leading = perWord.filter(([, count]) => count.both > 0).slice(0, 2);
    return `<tr><th scope="row">${methods[key]}</th><td>${concise(single.original)}</td><td>${concise(single.changed)}</td>
    <td>${concise(single.both)} / ${single.n}</td><td>${concise(pair.both)} / ${pair.n}</td>
    <td>${leading.map(([w, c]) => text(w) + ' ' + concise(c.both)).join(' · ') || '无'}</td></tr>`;
  }).join('');
  return `<section class="panel xfer-table"><div class="section-title"><h2>换条件后，哪些字三路都认对？</h2></div>
    <div class="table-scroll"><table><thead><tr><th>口型与手语训练</th><th>原三路对</th><th>新三路对</th>
    <th>两次三路对</th><th>两个字均两次三路对</th><th>贡献最高的两个字</th></tr></thead><tbody>${jointRows}</tbody></table></div>
    <p>笔杆固定用逐笔等弧长。每字有 ${byContent('original').n / group.words.length} 种人员与渲染组合，同一段会被多次使用。两字遍历所有无序组合，要求同一组人员和模型认对全部 12 项。这里没有语义最小对。</p>
    <details><summary>按字查看两次三路都对的组合数</summary><div class="table-scroll"><table>
    <thead><tr><th>训练</th>${group.words.map((w) => '<th>' + text(w) + '</th>').join('')}</tr></thead><tbody>
    ${Object.keys(group.joint).map((k) => `<tr><th scope="row">${methods[k]}</th>${group.words.map((w) =>
      '<td>' + concise(byContent(k).by_content[w].both) + '</td>').join('')}</tr>`).join('')}
    </tbody></table></div></details>${overlapReference(overlap)}</section>`;
}

function diagnosis(history) {
  return `<section class="panel xfer-table"><div class="section-title"><h2>口型的改善对哪些选择敏感？</h2><span class="tag neutral">事后追查</span></div>
    <p>对比等量混合与原条件训练，两次都对的比例差用百分点表示。第 2 到第 6 步固定在同样的 45 个测试项上。从第 5 步开始引入第 6 人，先逐一替换并平均，再加入训练，最后也纳入测试。步骤顺序可能影响归因。</p>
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
    `<details><summary>所选字在本次训练下的等帧回答</summary>
      <div class="table-scroll"><table><thead><tr><th>条件与输入</th><th>预测</th>${axis.map((w) =>
        '<th>' + text(w) + '</th>').join('')}</tr></thead><tbody>
      ${items.map((item, i) => ['fixed', 'shuffled'].map((key, j) => {
        const answer = classify(axis, item[key]);
        return `<tr><th scope="row">${conditions[mode][i]} · ${j ? '乱序' : '等帧'}</th>
        <td>${hit(answer === item.text, text(answer))}</td>${item[key].map((v) =>
          '<td>' + String(v) + '</td>').join('')}</tr>`;
      }).join('')).join('')}</tbody></table></div></details>` :
    '<p>选择“原条件”或“等量混合”可查看所选字的等帧回答。</p>';
  return `<section class="panel xfer-table lab-timing">
    <div class="section-title"><h2>统一为 ${n} 帧后，还能两次都认对吗？</h2><span class="tag neutral">事后对照</span></div>
    <div class="table-scroll"><table><thead><tr><th>训练</th><th>原分析</th><th>只看帧数</th>
    <th>并列均分</th><th>等帧重训</th><th>测试乱序</th><th>乱序失去 / 新增</th></tr></thead>
    <tbody>${rows}</tbody></table></div>
    <p>所有折的两次命中数。只看帧数时按每字最近训练片判断，并列算错，另列两次独立均匀选取并列字的期望。
    训练和测试都等分取中点重训，再单独打乱测试特征。${mode === 'lip' ?
      '口型不再裁去静止段，乱序发生在定位和归一化之后。' :
      '手语照片张数不代表原始时长。特征与顺序无关，乱序时逐类分数应相同。'}</p>${local}</section>`;
}

function jointPeople(report, word, text) {
  if (!report) return '';
  const n = report.words.length;
  return `<section class="panel xfer-table lab-shared">
    <div class="section-title"><h2>同一字的口型和手语能同时读对吗？</h2><span class="tag neutral">事后分析</span></div>
    <p>4 位说话人与 4 位手语者组成 16 种搭配。两路各两次都对才算一次。选中“${text(word)}”，可以查看它的贡献和从统计中去掉它的结果。每行是对全部训练配置的平均。</p>
    <div class="table-scroll"><table><thead><tr>
    <th>口型训练</th><th>手语训练</th><th>同字全对</th><th>打散字对应的均值</th><th>“${text(word)}”贡献</th><th>去掉“${text(word)}”</th><th>两字全对</th>
    </tr></thead><tbody>${Object.entries(report.methods).map(([key, { single, pair }]) => {
      const [lip, sign] = key.split('-');
      return `<tr><th>${methods[lip]}</th><th>${methods[sign]}</th><td>${concise(single.observed)} / ${single.n}</td>
        <td>${concise(single.reordered)}</td><td>${concise(single.contributions[word])}</td>
        <td>${concise(single.drop_one[word])} / ${(n - 1) * 16}</td>
        <td>${concise(pair.observed)} / ${pair.n}</td></tr>`;
    }).join('')}</tbody></table></div>
    <p>打散时只移动手语的整列字，保留每路各自的成绩。两字全对要求相同的两个人与训练配置通过全部八条。搭配会重复使用人和字。</p>
  </section>`;
}

function followup(group, state, row, text) {
  const heading = state.mode === 'lip' ? '说话人' : '手语者';
  const strata = (label, rows, selected) => `<div class="table-scroll"><table>
    <thead><tr><th>${label}</th><th>原条件训练</th><th>${methods[state.method]}</th><th>变化（百分点）</th></tr></thead>
    <tbody>${Object.entries(rows).map(([key, v]) => `<tr class="${key === selected ? 'current' : ''}">
      <th scope="row">${text(key)}</th><td>${concise(v.baseline)} / ${v.n}</td>
      <td>${concise(v.both)} / ${v.n}</td><td>${delta(v.delta_pp)}</td></tr>`).join('')}</tbody></table></div>`;
  const ref = group[state.mode].original;
  const balanced = group[state.mode].balanced;
  const priorDiff = (balanced.prior.both - ref.prior.both) * 100 / ref.prior.n;
  const signs = row.fit_signs;
  return `<section class="panel xfer-table lab-held">
    <div class="section-title"><h2>同一批识别器换人后，改善方向保留了吗？</h2></div>
    <p>以下两行只比较原条件训练与等量混合。计分字相同，人数不同。每个字在两种条件都正确才计一次。</p>
    <div class="table-scroll"><table><thead><tr><th>测试组</th><th>原条件训练</th><th>等量混合</th><th>变化（百分点）</th></tr></thead>
    <tbody><tr><th>首批逐人留出</th><td>${concise(ref.prior.both)} / ${ref.prior.n}</td>
    <td>${concise(balanced.prior.both)} / ${balanced.prior.n}</td><td>${delta(priorDiff)}</td></tr>
    <tr class="current"><th>另组 4 人</th><td>${concise(ref.both)} / ${ref.n}</td>
    <td>${concise(balanced.both)} / ${balanced.n}</td><td>${delta(balanced.delta_pp)}</td></tr></tbody></table></div>
    <details><summary>${methods[state.method]} · 按人员和字查看两次命中</summary>
    <p>相对相同训练人员的原条件基准，${row.fits} 个配置里 ${signs.better} 个提高，${signs.same} 个不变，${signs.worse} 个下降。
    平均保留 ${concise(row.kept)}，新增 ${concise(row.gained)}，失去 ${concise(row.lost)}。各次训练反复使用相同素材。</p>
    ${strata(heading, row.by_actor, state.actor)}${strata('字', row.by_word, state.word)}</details>
    </section>`;
}

function drawWords({ state, group, options, assignments, current, items, byWord, history, control, overlap, later, training }, { icon, text, select }) {
  const { study, mode, method, word } = state;
  const row = group[mode][method];
  const labels = conditions[mode];
  const metrics = [
    [labels[0] + '认对', row.original, row.n], [labels[1] + '认对', row.changed, row.n],
    ['两次都对', row.both, row.n], ['由对转错', row.original_only, row.n], ['由错转对', row.changed_only, row.n],
  ];
  const caption = (r) => `<small>${labels[Number(r.altered)]} · ${r.frames} 帧</small>
    <strong>${text(r.text)}</strong>${hit(r.correct, r.correct ? '命中' : '预测 ' + text(r.answer))}`;
  const scoreRows = items.map((r) =>
    `<tr><th scope="row">${labels[Number(r.altered)]}</th>${r.scores.map((score, i) => {
      const name = current.axis[i];
      return `<td class="${r.answer === name ? 'lab-best' : ''}">${score === null ? '—' : String(score)}</td>`;
    }).join('')}</tr>`).join('');
  const total = byWord.filter((r) => r.hits === 2).length;
  const body = `
    <div class="xfer-filter">
      ${select('phase', '测试组', phases)}${select('study', '候选表', cohorts)}${select('mode', '表达', later ? liveModes : modes)}
      ${later ? select('scope', '计分范围', Object.fromEntries(Object.entries(scopes).filter(([k]) => later[k]))) : ''}
      ${select('method', mode === 'write' ? '方法' : '训练', Object.fromEntries(options.map((k) => [k, methods[k]])))}
    </div>
    ${later ? `<div class="xfer-note">另取 4 位${mode === 'lip' ? '说话人' : '手语者'}，均未参与这批识别器的训练。每人测试 ${group.words.length} 字，
       <b>仍在全部 ${current.axis.length} 个候选中选答。</b>同一人同一字换条件，先判两次命中，再对 ${row.fits} 个训练配置等权平均。
       下方视频对应其中一个配置。</div>` :
      `<div class="xfer-note">${group.videos} 段 · ${study === 'primary' ?
      '移除一位标注有冲突的说话人，保留全部 10 字。' : '三路都移除“饿”，保留所有人，按 9 字重新训练。'}
      每次留出一位的全部录像，合成笔杆按渲染参数留出。下方统计所有留出折，分母为人或参数组数 × 字数。
      ${method === 'balanced' ? `<b>每折取 ${row.assignments_per_actor} 种训练分配的平均。</b>` : ''}</div>`}
    ${strip(metrics)}
    <section class="panel xfer-lab">
      <div class="xfer-filter"><h2>同一字换条件</h2>
       ${select('actor', mode === 'write' ? '留出参数' : later ? '测试人员' : '留出人员', menu(group.people[mode]))}
       ${later ? select('omitted', '训练时省去', menu(later.omissions)) : ''}
       ${method === 'balanced' ? select('fold', '用' + labels[1] + '训练的人员', assignments) : ''}
       <span class="xfer-total">本次训练 ${current.training_clips} 段次　两次都对 ${total} / ${group.words.length}</span>
      </div>
      <div class="xfer-pairs lab-words" role="group" aria-label="选择字，显示两种条件中认对的次数">
        ${byWord.map((r) => `<button data-choice="word" value="${text(r.w)}" aria-pressed="${r.w === word}">
          ${text(r.w)}<small>${r.hits} / 2</small></button>`).join('')}</div>
      <div class="xfer-screen lab-duo">${monitorMarkup(items, { icon, caption })}</div>
      <p class="tiny">${{
        lip: '普通发音与耳语分开录制，口型可能对应多个同音字。模型比较对齐时间后的口部运动。',
        sign: '同词正面与侧面图片按原序播放。图片的采样时刻可能不同，播放速度不代表实际速度。模型汇总整段运动。',
        write: '两段均为合成笔杆，变速只改变沿笔画移动的时间分配。两种方法都不使用真人书写。',
      }[mode]}</p>
      <details class="lab-scores"><summary>逐类分数与训练记录</summary>
        <p>绿色表示唯一最高分。并列或没有可比候选时不给分，横线表示缺少同笔画数模板。分数不代表概率。</p>
        <div class="table-scroll"><table><thead><tr><th>条件</th>${current.axis.map((w) => '<th>' + text(w) + '</th>').join('')}</tr></thead>
        <tbody>${scoreRows}</tbody></table></div>
        <p>训练名单　${training.map((a) => text(a) + ' · ' +
          (method === 'combined' ? '两种' : method === 'duplicate' ? labels[0] + ' 两遍' : labels[Number(current.changed_actors.includes(a))])).join('　')}</p>
        <p>训练摘要　<code>${text(current.training_sha256)}</code></p>
        ${items.map((r, i) => `<p>${labels[i]}　<code>${text(r.sha256)}</code></p>`).join('')}
      </details>
    </section>
    ${comparison(group, mode, options, method, later)}
    ${later ? followup(group, state, row, text) + jointPeople(overlap, word, text) :
      timing(state, control, items, group.words, text) + joint(group, text, overlap) + diagnosis(history)}
    <section class="xfer-credit"><h2>材料与边界</h2>
      <p>这批字与原认词任务的 16 个字不重合。原有语料中的人仍会出现，所有测试字均在该折训练中出现。重复留出和人员组合不能当成独立样本。</p>
      <p>口型取自 Jian Zhou 的 <a href="https://zenodo.org/records/17424107">An Audio-Visual Whisper Database in Chinese</a>，以固定框裁剪并去音轨。手语取自 Siyuan Jing 的 <a href="https://doi.org/10.6084/m9.figshare.27261843.v3">NationalCSL-DP v3</a>，按原序合成视频。二者按 <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> 署名。笔杆按 Hanzi Writer Data 2.0.1 的笔顺中线渲染，详见随附文鼎公共授权书。</p></section>`;
  return {
    body,
    attach: (root) => attachMonitor(root.querySelector('.xfer-screen'), items, { speed: 1, relative: true, previewAt: 0.53 }, icon),
  };
}

export function newwordsPage(main, params, helpers) {
  return openLab(main, params, helpers, 'newwords', '新词复验', wordSelection, drawWords);
}
