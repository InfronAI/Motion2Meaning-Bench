import { media } from './source.js';
import { concise, delta, hit, openLab, pick } from './lab.js';

const systems = { qwen: 'Qwen3-VL-2B', gemma: 'Gemma 4 E2B' };
const inputs = { ordered: '正序', shuffled: '乱序', 'white-video': '全白视频', board: '工具图', 'white-image': '全白图' };
const parts = { test: '测试集', dev: '开发集' };
const tasks = { words: '认词', digits: '报数' };
const labels = (f) => ({ lip: '口型', write: '合成笔杆', sign: f === 'words' ? '国家通用手语' : '台湾手语' });
const classify = (c) => JSON.parse(c.raw).text;
const results = { right: '正向', reversed: '反向', tie: '平局' };
const count = (x, k = 'exact', n = 'n') => x[k] + ' / ' + x[n];
const models = Object.keys(systems);

export function matchedSelection(data, params) {
  const split = pick(params, 'split', Object.keys(parts).filter((k) => k in data.details));
  const family = pick(params, 'family', Object.keys(tasks));
  const mode = pick(params, 'mode', Object.keys(labels(family)));
  const input = pick(params, 'input', Object.keys(inputs));
  const model = pick(params, 'model', models);
  const report = data.report[split];
  const { clips, probes, alphabet } = data.details[split];
  const cases = Object.values(clips).filter((r) => r.family === family && r.mode === mode);
  const ids = [...new Set(cases.map((r) => r.pair))].sort();
  const pair = pick(params, 'pair', ids);
  const pairs = ids.map((id) => {
    const items = cases.filter((c) => c.pair === id).sort((a, b) => a.side.localeCompare(b.side));
    if (items.length !== 2 || items[0].side !== 'A' || items[1].side !== 'B') throw Error('Missing paired inputs');
    const exact = items.filter((item) => classify(item.calls[input][model].free) === item.text).length;
    const evidence = probes[model][input].find((v) => v.family === family && v.pair === id && v.mode === mode);
    if (!evidence) throw Error('Missing paired evidence');
    return { id, items, exact, evidence };
  });
  const selected = pairs.find((p) => p.id === pair);
  return { state: { split, family, mode, input, model, pair }, pairs, ...selected, report,
    canvas: data.canvas, placement: data.placement, alphabet: alphabet[family] };
}

// A short source can contribute the same frame to several sampled positions.
// The atlas stores one thumbnail per ordered position, including repetitions.
export function atlasPositions(clip, input) {
  const original = clip.calls.ordered.qwen.free.indices;
  const list = clip.calls[input].qwen.free.indices;
  if (list.length !== 16 || original.length !== 16 || [...list].sort((a,b) => a-b).some((n,i) => n !== original[i])) {
    throw Error('Unequal frame sequences');
  }
  return list.map((index) => ({ tile: original.indexOf(index), frame: index + 1 }));
}

function preview(item, state, text) {
  const { input, model } = state;
  const call = item.calls[input][model].free;
  const [h, w] = call.shape.slice(-3, -1);
  const answer = classify(call);
  const art = input === 'board' ?
    `<a href="${media('/api/input/' + item.image)}" download="${text(item.image)}.png" title="保存原工具图">
      <img class="match-board" src="${media('/api/input/' + item.image)}" alt="${item.side} 的完整工具图"></a>` :
    input.startsWith('white') ? '<div class="match-white" aria-label="全白输入"></div>' :
      `<img class="match-sample" src="${media('/api/samples/' + item.name)}" alt="${item.side} 的采样帧缩略图">`;
  return `<figure>
    <figcaption><span>${item.side} · 参考</span><strong>${text(item.text)}</strong>
      ${hit(answer === item.text, '回答 ' + text(answer))}</figcaption>
    <div class="match-frame"><div style="--ratio:${w / h}">${art}</div></div>
    <div class="match-source"><a href="#/tasks/${text(item.name)}">查看原片</a>
    <small>${w} × ${h}　<output>${input === 'board' ? '工具输入' : '纯白输入'}</output></small></div>
    </figure>`;
}

function animate(root, items, input, icon) {
  const controller = new AbortController();
  const options = { signal: controller.signal };
  const control = root.querySelector('.match-scrub');
  const toggle = control.querySelector('button');
  const range = control.querySelector('input');
  const images = Array.from(root.querySelectorAll('.match-sample'));
  const counters = Array.from(root.querySelectorAll('.match-source output'));
  const positions = items.map((clip) => atlasPositions(clip, input));
  let step = 7, timer;
  function draw(next) {
    step = next;
    range.value = String(1 + step);
    control.querySelector('output').textContent = (step + 1) + ' / 16';
    images.forEach((image, i) => {
      const { tile, frame } = positions[i][step];
      image.style.transform = `translate(${-(tile % 4) * 25}%, ${-Math.floor(tile / 4) * 25}%)`;
      counters[i].textContent = '原片第 ' + frame + ' / ' + items[i].frames + ' 帧';
    });
  }
  function pause() {
    clearInterval(timer);
    timer = undefined;
    toggle.innerHTML = icon('play');
    toggle.setAttribute('aria-label', '按输入顺序播放');
  }
  toggle.addEventListener('click', () => {
    if (timer) return pause();
    draw(0);
    toggle.innerHTML = icon('pause');
    toggle.setAttribute('aria-label', '暂停');
    timer = setInterval(() => step < 15 ? draw(step + 1) : pause(), 125);
  }, options);
  range.addEventListener('input', () => { pause(); draw(Number(range.value) - 1); }, options);
  draw(step);
  return () => { controller.abort(); clearInterval(timer); };
}

function comparison(report, state, text) {
  const { family, mode, input, model } = state;
  const current = (key, value, label) => `<button data-choice="${key}" value="${value}" data-top aria-pressed="${state[key] === value}">${label}</button>`;
  const rows = models.flatMap((m) => Object.keys(inputs).map((key) => {
    const r = report[m].conditions[key][family].by_mode[mode];
    const e = r.paired_evidence;
    const top = Object.entries(r.most_frequent).sort((a,b) => b[1] - a[1])[0];
    return `<tr class="${key === input && m === model ? 'current' : ''}">
      <th scope="row">${current('model', m, systems[m])}</th><td>${current('input',key,inputs[key])}</td>
      <td>${count(r)}</td><td>${count(r, 'exact_pairs', 'pairs')}</td>
      <td>${e.right} / ${e.reversed} / ${e.tie}</td><td>${e.individually_right}</td>
      <td>${text(top[0])} × ${top[1]}</td></tr>`;
  })).join('');
  return `<section class="panel xfer-table"><div class="section-title"><h2>${tasks[family]} · ${labels(family)[mode]}的全部输入</h2></div>
    <div class="table-scroll"><table><thead><tr><th>模型</th><th>输入</th><th>单题</th><th>A/B 都对</th>
      <th>对应正向 / 反向 / 平局</th><th>各自倾向正确字</th><th>最常回答</th></tr></thead>
      <tbody>${rows}</tbody></table></div><p>点击模型名或输入名切换上方对照。报数的回答按阿拉伯数字汇总，前导零保留。最后一列在频数并列时列出其中一项。</p></section>`;
}

function detail(model, text) {
  const { state, items, alphabet, evidence: e } = model;
  const { input, model: selected } = state;
  const a = items[0].calls[input][selected];
  const b = items[1].calls[input][selected];
  const used = [a,b].map((d) => d.probe || d.free);
  const margins = [e.margin_a,e.margin_b];
  const letters = [e.A, e.B];
  const body = used.map((r,i) => `<tr><th scope="row">${items[i].side} · ${text(items[i].text)}</th>
    ${letters.map((letter) => '<td>'+r.logits[0][alphabet.indexOf(letter)]+'</td>').join('')}
    <td>${delta(margins[i])}</td><td>${margins[i] === 0 ? '并列' : text(letters[Number(margins[i] < 0)])}</td></tr>`).join('');
  return `<section class="panel xfer-table">
    <div class="section-title"><h2>首次分歧处的二选证据</h2><span class="tag neutral">对应${results[e.assignment]}</span></div>
    <p>${e.prefix ? '另开两次调用，强制输入正确的共同前缀“' + text(e.prefix) + '”。' : '没有共同前缀，直接读取自主回答的第一步。'}
    评估时只比较“${text(e.A)}”和“${text(e.B)}”。两段分差相减为 <strong>${delta(e.margin_a - e.margin_b)}</strong>，
    正数表示两段与两个候选的相对对应正确。两段各自${e.individually_right ? '都' : '未能同时'}严格倾向正确字。</p>
    <div class="table-scroll"><table><thead><tr><th>输入</th><th>${text(e.A)} 的分数</th><th>${text(e.B)} 的分数</th>
    <th>前者减后者</th><th>更偏向</th></tr></thead><tbody>${body}</tbody></table></div>
    <p>即使自主回答相同，二选时也可能相对对应正确。这里用到了正确候选，不能算作完整转录。不同模型的分数大小不可直接比较。</p></section>`;
}

function decoding({ items, state, alphabet, report }, text) {
  const { model, family, mode, input } = state;
  const control = input === 'board' ? 'white-image' : 'white-video';
  const stats = report.supplement[model][input]?.[family][mode];
  const rows = items.map((clip) => {
    const sample = clip.calls[input][model].free;
    const blank = clip.calls[control][model].free;
    const values = sample.logits[0];
    const centered = values.map((v,i) => v - blank.logits[0][i]);
    const show = (scores) => scores.map((v) => `<td class="${v === Math.max(...scores) ? 'lab-best' : ''}">${concise(v)}</td>`).join('');
    return `<tr><th scope="row">${clip.side} 原分</th>${show(values)}</tr>
      ${stats ? `<tr><th scope="row">${clip.side} 减白</th>${show(centered)}</tr>` : ''}`;
  }).join('');
  const logs = items.map((clip) => {
    const record = clip.calls[input][model];
    const list = [record.free,record.probe].filter(Boolean);
    return list.map((r) => {
      const order = r.indices.map((v) => v+1);
      const steps = r.logits.map((scores, i) => {
        const after = r.forced.length + i;
        const entries = scores.map((s,j) => (alphabet[j] || '结束') + ' ' + s).join('　');
        return `<p>第 ${after + 1} 步　${text(entries)}</p>`;
      }).join('');
      return `<h3>${clip.side} · ${r.forced ? '另给前缀“' + text(r.forced) + '”' : '自主回答'}</h3>
      <p><code>${text(r.raw)}</code></p>
      <p>视觉令牌 ${r.visual_tokens}，提示总令牌 ${r.prompt_tokens}，生成令牌 ${r.completion_tokens}。有 ${r.ties} 步并列。
      ${order.length ? '输入对应的原片帧号为 ' + order.join('、') + '。' : ''}</p>
      ${steps}
      <p>输入 RGB　<code>${text(r.rgb_sha256)}</code></p>
      <p>题面　<code>${text(r.prompt_sha256)}</code></p>
      <p>像素张量　<code>${text(r.pixels_sha256)}</code></p>`;
    }).join('');
  }).join('');
  return `<section class="panel xfer-table">
    <div class="section-title"><h2>第一步的全部候选</h2><span class="tag neutral">补充分析</span></div>
    <p>${stats ? `每个候选减去同尺寸${inputs[control]}上该候选的分数。当前筛选下，首字唯一正确从 ${stats.raw.correct} / ${stats.n} 变成
      ${stats.centered.correct} / ${stats.n}，新增 ${stats.gained}，失去 ${stats.lost}。首字正确无法保证号码完全正确。` : '本条件本身是白输入基准。'}
    绿色标出各行最高分。并列第一在首字补充分析中判错，自主回答照原输出判分。</p>
    <div class="table-scroll"><table><thead><tr><th>条件</th>${alphabet.map((a) => '<th>' + text(a) + '</th>').join('')}</tr></thead>
    <tbody>${rows}</tbody></table></div>
    <details class="lab-scores"><summary>核对原始回答、每一步分数和输入摘要</summary>
    <p>上表分数最多显示三位小数，以下保留记录精度。帧号从 1 开始。只列有分支的解码步。</p>${logs}</details></section>`;
}

function positionChecks({ answers, ...summary }, model, items, text) {
  const { positions, one_pixel: small, all } = summary[model];
  const rows = [...all.positions].sort((a,b) => a-b).map((x) => {
    const d = positions[x];
    return `<tr><th scope="row">${x ? delta(x) + ' 像素' : '居中'}</th>
      ${items.map((clip) => '<td>' + text(answers[clip.name][model][x]) + '</td>').join('')}
      <td>${count(d)}</td><td>${count(d,'exact_pairs','pairs')}</td>
      <td>${d.total_tokens.visual_tokens}</td></tr>`;
  }).join('');
  return `<details class="lab-shift-table"><summary>只平移笔迹，多少条始终答对？</summary>
    <p>固定画布、颜色、大小和视觉令牌数。负数向左，正数向右。居中与左右各移 1 像素，三次均正确
    ${count(small,'always_right')} 条。再加左右各移 16 像素，五次都对 ${count(all,'always_right')} 条，
    整对均通过 ${count(all,'all_pairs_right','pairs')} 对。有 ${all.changed} 条至少在一个位置回答不同。</p>
    <div class="table-scroll"><table><thead><tr><th>水平平移</th><th>A 回答</th><th>B 回答</th>
      <th>整条对</th><th>整对命中</th><th>视觉令牌合计</th></tr></thead><tbody>${rows}</tbody></table></div></details>`;
}

function imageControls({ state, canvas, placement, items }, text) {
  if (state.family !== 'digits' || state.mode !== 'write') return '';
  const { model, split } = state;
  const { clips } = canvas[split], [width, height] = canvas.size;
  const results = canvas[split][model];
  const names = { replay: '原图重放', padded: '固定画布', envelope: '实心矩形', blank: '固定白图' };
  const pc = (x, n) => (100 * x / n) + '%';
  function view(clip, key) {
    const entry = clips[clip.name];
    const [x, y, u, v] = entry.box;
    const [h, w] = clip.calls.board[model].free.shape;
    const layer = key === 'padded' ?
      `<img src="${media('/api/input/' + clip.image)}" style="width:${pc(w,width)};height:${pc(h,height)};
        left:${pc(Math.floor((width-w)/2),width)};top:${pc(Math.floor((height-h)/2),height)}" alt="居中、无缩放的笔迹">` :
      `<span style="left:${pc(x,width)};top:${pc(y,height)};width:${pc(u-x,width)};height:${pc(v-y,height)}"></span>`;
    return `<figure><div style="aspect-ratio:${width}/${height}">${layer}</div>
      <figcaption>${clip.side} · ${names[key]} · 回答 ${text(entry.answers[model][key])}</figcaption></figure>`;
  }
  const table = Object.entries(names).map(([k,label]) => {
    const row = results[k];
    return `<tr><th scope="row">${label}</th>
      ${items.map((clip) => '<td>' + text(clips[clip.name].answers[model][k]) + '</td>').join('')}
      <td>${count(row, 'length_hits')}</td><td>${count(row)}</td><td>${count(row,'exact_pairs','pairs')}</td>
      <td>${row.total_tokens.visual_tokens}</td></tr>`;
  }).join('');
  const t = results.vs_replay.padded.individual;
  return `<section class="panel xfer-table lab-canvas">
    <div class="section-title"><h2>改变画布后，号码还能读对吗？</h2><span class="tag neutral">事后对照</span></div>
    <p>${systems[model]} · ${parts[split]}。原图重放与第一轮有 ${results.replay_differences.raw} 条回答不同。
    固定画布相对本轮原图保留 ${t.retained} 条正确回答，失去 ${t.lost} 条，新增 ${t.gained} 条。</p>
    <div class="match-canvases">${['padded','envelope'].flatMap((k) => items.map((r) => view(r,k))).join('')}</div>
    <div class="table-scroll"><table><thead><tr><th>追加输入</th><th>A 回答</th><th>B 回答</th><th>位数对</th>
      <th>整条对</th><th>整对命中</th><th>视觉令牌合计</th></tr></thead><tbody>${table}</tbody></table></div>
    <p>回答仅针对所选一对，计数覆盖本分集全部合成书写号码。原工具图居中贴到 ${width} × ${height} 白底，
      另用实心矩形只保留笔迹的范围与位置。外图尺寸相同，内部宽度仍可提示位数。页面显示等比缩略图。</p>
    ${positionChecks(placement[split], model, items, text)}
    </section>`;
}

function drawMatched(model, { select, text, icon }) {
  const { state, pairs, items, report } = model;
  const { split, family, input, mode, model: id } = state;
  const { primary } = report;
  const current = report[id].conditions[input][family].by_mode[mode];
  const video = ['ordered','shuffled'].includes(input);
  const four = input === 'board' ? '口型和手语为 16 格，笔杆为重建轨迹。点击工具图可保存原图。' :
    video ? '预览按送入模型前的 RGB 帧缩小，按每秒 8 帧播放。短片可能重复取帧，帧号从 1 开始。' :
      '白输入清空画面并保留对应尺寸。白视频为 16 帧，白图为 1 张。';
  const body = `
    <div class="xfer-filter">${select('split', '分集', parts)}${select('family', '任务', tasks)}
      ${select('mode', '表达', labels(family))}${select('model', '模型', systems)}${select('input', '输入', inputs)}</div>
    <section class="panel match-primary">
      <div><small>${parts[split]}全体 · 两段都答对</small><h2>正序 16 帧 · 三种表达合计</h2></div>
      ${models.map((m) => `<div><small>${systems[m]}</small><b>${primary[m]} / ${primary.n}</b></div>`).join('')}
      <div><small>底层内容对</small><b>${primary.by_content.clusters}</b></div>
    </section>
    <div class="xfer-note">上方只随分集变化。预定主结果为测试集正序视频 A/B 完全正确，按内容对共同交换三路结果。
    ${primary.by_content.sign_flip_p_two_sided === null ? '组内没有净差异，检验无分辨力。' : '双侧精确 p = ' + primary.by_content.sign_flip_p_two_sided + '。'}
    认词在全部 16 个字中选择，报数可输出 1 至 4 位，不告诉模型号码长度。</div>
    <section class="panel xfer-lab">
      <div class="xfer-filter"><h2>${systems[id]} · ${labels(family)[mode]} · ${inputs[input]}</h2>
        <span class="xfer-total">单题命中 ${count(current)}　A/B 都对 ${count(current,'exact_pairs','pairs')}</span></div>
      <div class="xfer-pairs match-tabs" role="group" aria-label="选择参考内容对并查看自主命中数">
        ${pairs.map((e) => `<button data-choice="pair" value="${text(e.id)}" aria-pressed="${state.pair === e.id}"><span>
          ${e.items.map((r) => text(r.text)).join(' / ')}<small>${e.exact} / 2</small></span></button>`).join('')}</div>
      <div class="match-previews">${items.map((r) => preview(r, state, text)).join('')}</div>
      ${video ? `<div class="match-scrub">
        <button aria-label="按输入顺序播放" class="icon-button">${icon('play')}</button>
        <input type="range" aria-label="输入位置" min="1" max="16" step="1" value="8"><output></output></div>` : ''}
      <p class="tiny">${four} ${family === 'digits' ? '多位号码使用拼接或合成片段。' : ''}</p>
    </section>
    ${detail(model,text)}
    ${imageControls(model,text)}
    ${comparison(report,state,text)}
    ${decoding(model,text)}
    <section class="xfer-credit"><h2>判读范围</h2><p>两套四位量化模型接收相同的帧或图像，视觉编码器、聊天模板和实际预算仍有差别。工具图使用另一套提示。正序与乱序同时改变了时序和帧位置。白输入可能偏离训练分布，裁边后的图像尺寸也可能携带信息。</p>
    <p>点击“查看原片”可核对每题的来源、授权和处理方式。这里的测试题在早期研究中已经公开，整对判断共用人员和部分原片。</p></section>`;
  return { body, attach: video ? (root) => animate(root,items,input,icon) : undefined };
}

export function matchedPage(main, params, helpers) {
  return openLab(main, params, helpers, 'matched', '等帧对照', matchedSelection, drawMatched);
}
