import { media } from './source.js';
import { concise, delta, hit, openLab, pick } from './lab.js';

const systems = { qwen: 'Qwen3-VL-2B', gemma: 'Gemma 4 E2B' };
const inputs = { ordered: 'Original order', shuffled: 'Shuffled', 'white-video': 'White video', board: 'Tool image', 'white-image': 'Blank image' };
const parts = { test: 'Test', dev: 'Development' };
const tasks = { words: 'Words', digits: 'Digits' };
const labels = (f) => ({ lip: 'Lip reading', write: 'Pen shaft', sign: f === 'words' ? 'Chinese National Sign Language' : 'Taiwan Sign Language' });
const classify = (c) => JSON.parse(c.raw).text;
const results = { right: 'Positive', reversed: 'Reverse', tie: 'Tie' };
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
    `<a href="${media('/api/input/' + item.image)}" download="${text(item.image)}.png" title="Save original tool image">
      <img class="match-board" src="${media('/api/input/' + item.image)}" alt="${item.side} Complete toolkit diagram"></a>` :
    input.startsWith('white') ? '<div class="match-white" aria-label="All white input"></div>' :
      `<img class="match-sample" src="${media('/api/samples/' + item.name)}" alt="${item.side} Sample frame thumbnail">`;
  return `<figure>
    <figcaption><span>${item.side} · Reference</span><strong>${text(item.text)}</strong>
      ${hit(answer === item.text, 'Response ' + text(answer))}</figcaption>
    <div class="match-frame"><div style="--ratio:${w / h}">${art}</div></div>
    <div class="match-source"><a href="#/tasks/${text(item.name)}">View original clip</a>
    <small>${w} × ${h} <output>${input === 'board' ? 'Tool input' : 'White input'}</output></small></div>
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
      counters[i].textContent = 'Source frame ' + frame + ' / ' + items[i].frames + ' frames';
    });
  }
  function pause() {
    clearInterval(timer);
    timer = undefined;
    toggle.innerHTML = icon('play');
    toggle.setAttribute('aria-label', 'Play in input order');
  }
  toggle.addEventListener('click', () => {
    if (timer) return pause();
    draw(0);
    toggle.innerHTML = icon('pause');
    toggle.setAttribute('aria-label', 'Pause');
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
  return `<section class="panel xfer-table"><div class="section-title"><h2>${tasks[family]} · ${labels(family)[mode]} All input</h2></div>
    <div class="table-scroll"><table><thead><tr><th>Model</th><th>Input</th><th>Item</th><th>A/B All correct</th>
      <th>Positive / negative / neutral</th><th>Tend toward correct character</th><th>Most frequently answered</th></tr></thead>
      <tbody>${rows}</tbody></table></div><p>Click model name or input name to switch the upper comparison. Response counts are summed as Arabic numerals, with leading zeros preserved. The last column lists one item when frequencies are tied..</p></section>`;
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
    <td>${delta(margins[i])}</td><td>${margins[i] === 0 ? 'Tie' : text(letters[Number(margins[i] < 0)])}</td></tr>`).join('');
  return `<section class="panel xfer-table">
    <div class="section-title"><h2>First divergence two-evidence choice</h2><span class="tag neutral">Corresponds to ${results[e.assignment]}</span></div>
    <p>${e.prefix ? 'Launch two additional calls, enforce correct common prefix input“' + text(e.prefix) + '”.' : 'No common prefix, directly read the first step of the autonomous response.'}
    Compare only“${text(e.A)}”and“${text(e.B)}”.Difference between two segments subtracted <strong>${delta(e.margin_a - e.margin_b)}</strong>,
    Positive values indicate relative correspondence correctness between two segments and two candidates. each segment respectively ${e.individually_right ? 'both' : 'Not simultaneously'} Strictly biased toward correct character.</p>
    <div class="table-scroll"><table><thead><tr><th>Input</th><th>${text(e.A)} The score</th><th>${text(e.B)} The score</th>
    <th>First minus second</th><th>More biased towards</th></tr></thead><tbody>${body}</tbody></table></div>
    <p>Even with identical self-answers, binary selection may still correspond correctly. Here, correct candidates are used, not full transcriptions. Scores across models are not directly comparable..</p></section>`;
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
    return `<tr><th scope="row">${clip.side} Original split</th>${show(values)}</tr>
      ${stats ? `<tr><th scope="row">${clip.side} Whitening</th>${show(centered)}</tr>` : ''}`;
  }).join('');
  const logs = items.map((clip) => {
    const record = clip.calls[input][model];
    const list = [record.free,record.probe].filter(Boolean);
    return list.map((r) => {
      const order = r.indices.map((v) => v+1);
      const steps = r.logits.map((scores, i) => {
        const after = r.forced.length + i;
        const entries = scores.map((s,j) => (alphabet[j] || 'Done') + ' ' + s).join(' ');
        return `<p>No. ${after + 1} step ${text(entries)}</p>`;
      }).join('');
      return `<h3>${clip.side} · ${r.forced ? 'Another prefix“' + text(r.forced) + '”' : 'Answer autonomously'}</h3>
      <p><code>${text(r.raw)}</code></p>
      <p>Visual tokens ${r.visual_tokens}, Total token prompt ${r.prompt_tokens}, Generate tokens ${r.completion_tokens}.Yes ${r.ties} Side by side.
      ${order.length ? 'Input corresponding original frame number is ' + order.join(', ') + '.' : ''}</p>
      ${steps}
      <p>Input RGB <code>${text(r.rgb_sha256)}</code></p>
      <p>Problem statement <code>${text(r.prompt_sha256)}</code></p>
      <p>Pixel tensor <code>${text(r.pixels_sha256)}</code></p>`;
    }).join('');
  }).join('');
  return `<section class="panel xfer-table">
    <div class="section-title"><h2>All candidates in step one</h2><span class="tag neutral">Additional analysis</span></div>
    <p>${stats ? `Each candidate minus same size ${inputs[control]} Score the candidate. Under current filtering, first character uniquely correct from ${stats.raw.correct} / ${stats.n} Become
      ${stats.centered.correct} / ${stats.n}, Added ${stats.gained}, Lost ${stats.lost}.First character correct does not guarantee full number accuracy.` : 'This condition itself is a blind reading benchmark.'}
    Highlight each row with the highest score in green. For tied first place, evaluate error in the first character of the supplementary analysis; the autonomous response retains original output for scoring..</p>
    <div class="table-scroll"><table><thead><tr><th>Conditions</th>${alphabet.map((a) => '<th>' + text(a) + '</th>').join('')}</tr></thead>
    <tbody>${rows}</tbody></table></div>
    <details class="lab-scores"><summary>Verify original response, step scores, and input summary</summary>
    <p>The table shows scores up to three decimal places, with recorded precision retained. Frame numbers start at 1. Only branching decoding steps are listed..</p>${logs}</details></section>`;
}

function positionChecks({ answers, ...summary }, model, items, text) {
  const { positions, one_pixel: small, all } = summary[model];
  const rows = [...all.positions].sort((a,b) => a-b).map((x) => {
    const d = positions[x];
    return `<tr><th scope="row">${x ? delta(x) + ' Pixel' : 'Centered'}</th>
      ${items.map((clip) => '<td>' + text(answers[clip.name][model][x]) + '</td>').join('')}
      <td>${count(d)}</td><td>${count(d,'exact_pairs','pairs')}</td>
      <td>${d.total_tokens.visual_tokens}</td></tr>`;
  }).join('');
  return `<details class="lab-shift-table"><summary>Only translate stroke, how many always correct?</summary>
    <p>Fixed canvas, color, size, and visual token count. Negative: left; positive: right. Centered, shifted left/right by 1 pixel, all three attempts correct
    ${count(small,'always_right')} Five times correct. Add ±16 pixels left and right, all five correct. ${count(all,'always_right')} records,
    All pairs passed ${count(all,'all_pairs_right','pairs')} Yes. There is ${all.changed} Different at least at one position.</p>
    <div class="table-scroll"><table><thead><tr><th>Horizontal translation</th><th>A Response</th><th>B Response</th>
      <th>Entire pair</th><th>Pair accuracy</th><th>Total visual tokens</th></tr></thead><tbody>${rows}</tbody></table></div></details>`;
}

function imageControls({ state, canvas, placement, items }, text) {
  if (state.family !== 'digits' || state.mode !== 'write') return '';
  const { model, split } = state;
  const { clips } = canvas[split], [width, height] = canvas.size;
  const results = canvas[split][model];
  const names = { replay: 'Original image replay', padded: 'Fixed canvas', envelope: 'Solid rectangle', blank: 'Fixed white background' };
  const pc = (x, n) => (100 * x / n) + '%';
  function view(clip, key) {
    const entry = clips[clip.name];
    const [x, y, u, v] = entry.box;
    const [h, w] = clip.calls.board[model].free.shape;
    const layer = key === 'padded' ?
      `<img src="${media('/api/input/' + clip.image)}" style="width:${pc(w,width)};height:${pc(h,height)};
        left:${pc(Math.floor((width-w)/2),width)};top:${pc(Math.floor((height-h)/2),height)}" alt="Centered, unzoomed pen stroke">` :
      `<span style="left:${pc(x,width)};top:${pc(y,height)};width:${pc(u-x,width)};height:${pc(v-y,height)}"></span>`;
    return `<figure><div style="aspect-ratio:${width}/${height}">${layer}</div>
      <figcaption>${clip.side} · ${names[key]} · Response ${text(entry.answers[model][key])}</figcaption></figure>`;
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
    <div class="section-title"><h2>Can it still read the numbers after the canvas is changed??</h2><span class="tag neutral">Post-hoc comparison</span></div>
    <p>${systems[model]} · ${parts[split]}.Original image replay with round one ${results.replay_differences.raw} Different answer.
    Fixed canvas relative to current original image preserved ${t.retained} One correct answer, lost ${t.lost} Item, added ${t.gained} records.</p>
    <div class="match-canvases">${['padded','envelope'].flatMap((k) => items.map((r) => view(r,k))).join('')}</div>
    <div class="table-scroll"><table><thead><tr><th>Additional input</th><th>A Response</th><th>B Response</th><th>Bit count</th>
      <th>Entire pair</th><th>Pair accuracy</th><th>Total visual tokens</th></tr></thead><tbody>${table}</tbody></table></div>
    <p>Answer only for the selected pair, count covers all synthetic writing numbers in this subset. Original tool image centered pasted to ${width} × ${height} White background,
      Use a solid rectangle to retain only the stroke’s area and position. The outer image size is the same, and internal width still indicates digit count. Page displays scaled thumbnails.</p>
    ${positionChecks(placement[split], model, items, text)}
    </section>`;
}

function drawMatched(model, { select, text, icon }) {
  const { state, pairs, items, report } = model;
  const { split, family, input, mode, model: id } = state;
  const { primary } = report;
  const current = report[id].conditions[input][family].by_mode[mode];
  const video = ['ordered','shuffled'].includes(input);
  const four = input === 'board' ? 'Lip and sign: 16 frames, pen: reconstructed trajectory. Click tool image to save original image.' :
    video ? 'Preview before model input RGB Zoom in frames, play at 8 fps. Clips may sample frames repeatedly, frame numbers start at 1.' :
      'Clear screen with white input, retain corresponding size. White video: 16 frames, white image: 1 frame.';
  const body = `
    <div class="xfer-filter">${select('split', 'Episode', parts)}${select('family', 'Task', tasks)}
      ${select('mode', 'Expression', labels(family))}${select('model', 'Model', systems)}${select('input', 'Input', inputs)}</div>
    <section class="panel match-primary">
      <div><small>${parts[split]} Both segments answered correctly</small><h2>Sequential 16 frames · Three expressions total</h2></div>
      ${models.map((m) => `<div><small>${systems[m]}</small><b>${primary[m]} / ${primary.n}</b></div>`).join('')}
      <div><small>Base content</small><b>${primary.by_content.clusters}</b></div>
    </section>
    <div class="xfer-note">Only varies with the number of subsets. Prescribed main result is the sequential video in the test split A/B Correct, align three output streams by content.
    ${primary.by_content.sign_flip_p_two_sided === null ? 'No net difference within group, test has no discriminability.' : 'Bilateral precision p = ' + primary.by_content.sign_flip_p_two_sided + '.'}
    Choose a character from the 16 given characters. Report a number between 1 and 4 digits, without informing the model of the number length..</div>
    <section class="panel xfer-lab">
      <div class="xfer-filter"><h2>${systems[id]} · ${labels(family)[mode]} · ${inputs[input]}</h2>
        <span class="xfer-total">Single-item hit ${count(current)} A/B All correct ${count(current,'exact_pairs','pairs')}</span></div>
      <div class="xfer-pairs match-tabs" role="group" aria-label="Select reference content and view self-matched count">
        ${pairs.map((e) => `<button data-choice="pair" value="${text(e.id)}" aria-pressed="${state.pair === e.id}"><span>
          ${e.items.map((r) => text(r.text)).join(' / ')}<small>${e.exact} / 2</small></span></button>`).join('')}</div>
      <div class="match-previews">${items.map((r) => preview(r, state, text)).join('')}</div>
      ${video ? `<div class="match-scrub">
        <button aria-label="Play in input order" class="icon-button">${icon('play')}</button>
        <input type="range" aria-label="Input position" min="1" max="16" step="1" value="8"><output></output></div>` : ''}
      <p class="tiny">${four} ${family === 'digits' ? 'Multiple digits use splicing or synthesized clips.' : ''}</p>
    </section>
    ${detail(model,text)}
    ${imageControls(model,text)}
    ${comparison(report,state,text)}
    ${decoding(model,text)}
    <section class="xfer-credit"><h2>Reading scope</h2><p>Two four-digit quantization models receive the same frame or image, with differences remaining in visual encoder, chat template, and actual budget. Tool images use a different prompt. Both forward and backward orders alter both temporal order and frame positions. White inputs may deviate from training distribution, and cropped image sizes may also carry information.</p>
    <p>Click ”View Original” to verify source, licensing, and processing details. The test items have been publicly available in early research, with paired judgments using the same personnel and partial original clips..</p></section>`;
  return { body, attach: video ? (root) => animate(root,items,input,icon) : undefined };
}

export function matchedPage(main, params, helpers) {
  return openLab(main, params, helpers, 'matched', 'Frame-by-frame reference', matchedSelection, drawMatched);
}
