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
        ? '每条记录分别封装为独立 Harbor 任务。'
        : controlled
          ? '同一对的 A/B 拉伸至相同总帧数，共用缩放、位置与倾斜参数。'
          : '笔尖沿汉字笔画移动。橙色表示落笔，灰色表示抬笔，原片不保留墨迹。';
    return `<article class="panel dataset-panel">
      <div class="section-title"><h2>${icon(modeIcon[sample.coverage])}${text(fmtFamily(name))}</h2>
      <span class="tag neutral">${label}</span></div>
      <p>${description}</p>
      ${join(
        suites.map((s) => {
          const selected = data.tasks.filter((t) => t.suite === s.id).sort(sortTask);
          const runs = eligible.filter((r) => r.suite === s.id);
          return `<div class="split-row">
        <a href="${taskLink(selected[0])}"><b>${splitName(s.split)}</b> <span>${s.n} 题 · ${s.pairs} 对 A/B</span>${icon('arrow-up-right')}</a>
        <a class="link" href="#/board?suite=${s.id.slice(0, 12)}&track=all&metric=pair" title="查看该分集的排行榜">${runs.length} 项成绩${icon('chevron-right')}</a>
      </div>`;
        }),
      )}
      ${
        reviewed
          ? `<div class="audit-grid">
        <div><small>已解码视频帧</small><b>${qty(stats('frames'))}</b></div>
        <div><small>时长不同的对照组</small><b>${stats('pairs_with_different_lengths')} / ${stats('pairs')}</b></div>
        ${sample.source === 'public' ? `<div><small>来源片段</small><b>${stats('source_clips')} 段</b></div>` : `<div><small>落笔状态错误</small><b>${stats('contact_errors')} 帧</b></div>`}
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
      <div class="section-title"><h2>${icon('clock-3')}只看时长能猜对多少？</h2><span class="tag neutral">数据审计</span></div>
      <p>用测试视频的时长，在开发集中找时长最接近的样本。若对应多个不同答案，按等概率选择。表中是预期单题全对率，不使用画面，也不参与排名。</p>
      <div class="table-scroll"><table>
        <thead><tr><th>任务集</th><th>类别</th><th>均匀猜测</th><th>只看时长</th><th>多种答案并列 / 测试题</th></tr></thead>
        <tbody>${groups
          .map(
            ([family, row]) => `<tr><td>${text(fmtFamily(family))}</td>
         <td>${row.classes}</td><td>${percentage(row.uniform_accuracy)}</td><td><b>${percentage(row.nearest_duration_accuracy)}</b></td>
         <td>${row.tied_labels} / ${row.test}</td></tr>`,
          )
          .join('')}</tbody>
      </table></div>
      <p>只比较开发集和测试集类别相同的跨人任务。抽帧手语的播放时长由采样图片数决定。时长与答案可能相关，不能据此推断模型使用了哪种线索。</p>
    </section>`;
  }
  function sources() {
    const rows = data.tasks.filter((t) => t.source !== 'human');
    if (!rows.some((t) => t.source === 'public')) return '';
    const all = rows.length;
    const figures = [
      ['连续实拍', 'recording'],
      ['实拍抽帧', 'frames'],
      ['片段拼接', 'sequence'],
      ['合成书写', 'synthetic'],
    ]
      .map(([label, type]) => ({
        label,
        type,
        n: rows.filter((t) => (t.stimulus || 'synthetic') === type).length,
      }))
      .filter((x) => x.n);
    return `<section class="panel stimuli" aria-label="公开题目构成">
      <div class="section-title"><h2>${icon('film')}公开题目构成</h2><span class="tiny">${all} 道题</span></div>
      <div class="media-proportions" aria-hidden="true">${figures.map(({ type, n }) => `<i class="${type}" style="flex:${n}"></i>`).join('')}</div>
      <div class="media-keys">${figures.map(({ type, n, label }) => `<span><i class="${type}"></i>${label}<b>${n}</b></span>`).join('')}</div>
      <p>${figures.some((x) => x.type === 'sequence') ? '多位号码重复使用同一分集的单个数字录像。拼接题不增加独立录制数量。' : ''}${rows.some((x) => x.view) ? '国家通用手语按人分集，同一词的两个机位各计一题。' : ''}${rows.some((x) => x.profile === 'tsl-v1') ? '台湾手语为词典词条，未按手语者划分。' : ''}</p>
    </section>`;
  }
  function dimensions() {
    const types = Object.keys(dims).filter((k) => data.tasks.some((t) => t.dimension === k));
    return `<section class="panel dimension-panel">
      <div class="section-title"><h2>${icon('git-compare')}对照类型</h2><span class="tiny">同一对照的不同模态、轮次与书写版本只计一次</span></div>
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
          <small>开发 ${unit('dev')} 对 · 测试 ${unit('test')} 对</small></a>`;
        }),
      )}</div></section>`;
  }
  function collection(plan) {
    if (!plan) return '';
    if (plan.error) return '<div class="notice warn">采集表暂不可用，请核对本地审核表和采集计划。</div>';
    const { groups, tracked, total, conflicts } = plan;
    const conflictLabels = {
      split: '参与者跨分集重复',
      actor: '同一角色分配给多名参与者',
      take: '同模态重复采集使用了相同参与者',
    };
    const table = unique(groups.map((g) => g.mode)).map((mode) => {
      const rows = groups.filter((g) => g.mode === mode);
      const n = (key, split) => rows.reduce((a, g) => a + (!split || g.split === split ? g[key] : 0), 0);
      return `<tr><td>${icon(modeIcon[mode])} ${{ lip: '普通话唇读', write: '无墨迹书写', sign: '中国手语' }[mode] || modes[mode]}</td>
        <td>${n('planned', 'dev')}</td><td>${n('planned', 'test')}</td><td><b>${n('planned')}</b></td>
        ${tracked ? `<td>${n('present')}</td><td>${n('reviewed')}</td><td>${n('ready')}</td>` : ''}</tr>`;
    });
    return `<section class="panel collection">
      <div class="section-title"><h2>${icon('clipboard-list')}${plan.kind === 'continuous-digits-v1' ? '连续报数' : '长句'}试采计划 <span class="counter">${total.planned} 段</span></h2>
        <span class="tag ${tracked && plan.ready_for_pack ? 'native' : 'neutral'}">${!tracked ? '计划数' : plan.ready_for_pack ? '可进行封装检查' : '本地进度'}</span></div>
      <div class="table-scroll"><table><thead><tr><th>模态</th><th>计划开发集</th><th>计划测试集</th><th>计划总量</th>${tracked ? '<th>有文件</th><th>审核通过</th><th>两项齐全</th>' : ''}</tr></thead><tbody>${join(table)}</tbody></table></div>
      ${tracked ? `<div class="review-gates">${join(Object.entries({ participant: '匿名编号', consent: '同意记录', visual_ok: '画面复核', meaning_ok: '语义复核' }).map(([k, v]) => `<div><span>${v}</span><b>${total[k]} / ${total.planned}</b></div>`))}</div>` : ''}
      ${conflicts.length ? `<div class="notice warn">${icon('circle-alert')}${conflicts.map((k) => conflictLabels[k]).join('、')}</div>` : ''}
      <p>${tracked ? '只检查非空录像文件和审核表。成片质量、转码与去重检查在封装时完成。' : '这里只展示采集计划，不计入已封装任务和模型排名。接入本地计划与录像目录后可查看匿名汇总。'}</p>
    </section>`;
  }
  return `<div class="board overview">
    <div class="page-title"><div><h1>数据概览</h1></div><div class="actions">${data.matched ? '<a class="button" href="#/data/matched">等帧对照</a>' : ''}${data.newwords ? '<a class="button" href="#/data/newwords">新词复验</a>' : ''}${data.transfer ? '<a class="button" href="#/data/transfer">同词换人</a>' : ''}${data.probes?.length ? '<a class="button primary" href="#/data/probes">三路诊断实验</a>' : ''}<button class="button" data-action="guide">${icon('book-open')}评测协议</button></div></div>
    <section class="panel overview-numbers stat-grid">
      ${stat('参考文本', articles.length, '按文字去重')}${stat('A/B 评测对', pairs, '按模态、轮次与任务版本分别计数')}
      ${stat('Harbor 任务', data.tasks.length, '每题一段无声视频')}${stat('完整模型实验', eligible.length, '已通过分集核对')}
    </section>
    ${sources()}<div class="dataset-grid">${join(familyNames.map(familyBlock))}</div>
    ${durationControl()}${dimensions()}${collection(data.collection)}
  </div>`;
}
