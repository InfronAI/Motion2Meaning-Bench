// An unranked, local exercise. The two alternatives never enter the Harbor task.
import { media } from './source.js';
import { modeLabel, stimulus, viewLabel } from './scenes.js';

export function practicePairs(data) {
  const suites = new Map(data.suites.filter((s) => s.source !== 'human').map((s) => [s.id, s]));
  const pairs = new Map();
  for (const t of data.tasks) {
    if (!suites.has(t.suite)) continue;
    const key = JSON.stringify([t.suite, t.pair, t.mode, t.take]);
    if (!pairs.has(key)) pairs.set(key, { key, s: suites.get(t.suite), tasks: [] });
    pairs.get(key).tasks.push(t);
  }
  return [...pairs.values()].filter(
    ({ tasks }) => tasks.length === 2 && tasks[0].side !== tasks[1].side && tasks[0].text !== tasks[1].text,
  );
}

// Choose a family first so a large signer collection doesn't dominate the mix.
export function drawPractice(pairs, family, seen, random = Math.random) {
  const pick = (a) => a[Math.floor(random() * a.length)];
  const pool = pairs.filter((p) => !family || p.s.family === family);
  if (!pool.length) return null;
  let rest = pool.filter((p) => !seen.has(p.key));
  if (!rest.length) {
    pool.forEach((p) => seen.delete(p.key));
    rest = pool;
  }
  const selected = family || pick([...new Set(rest.map((p) => p.s.family))]);
  const pair = pick(rest.filter((p) => p.s.family === selected));
  seen.add(pair.key);
  const task = pick(pair.tasks);
  const options = random() < 0.5 ? pair.tasks.slice() : pair.tasks.slice().reverse();
  return { task, options, s: pair.s };
}

export function practice(root, data, { text, icon, fmtFamily }) {
  const pairs = practicePairs(data);
  const seen = new Set();
  let answered = 0,
    correct = 0,
    stopped = false;
  const families = [...new Set(pairs.map((p) => p.s.family))];
  root.innerHTML = `<div class="practice">
  <header><label class="select"><select aria-label="选择练习场景"><option value="">全部公开场景</option>${families.map((f) => `<option value="${text(f)}">${text(fmtFamily(f))}</option>`).join('')}</select>${icon('chevron-down')}</label>
  <span class="tiny" data-total></span></header>
  <div data-exercise></div>
  <p class="tiny">二选一仅供练习，正式任务独立作答。练习结果留在当前窗口，关闭即清空。</p></div>`;
  const picker = root.querySelector('select');
  const area = root.querySelector('[data-exercise]');
  const total = root.querySelector('[data-total]');
  const progress = () => (total.textContent = answered ? `本轮答对 ${correct} / ${answered}` : '仅本地练习');
  function reset() {
    const video = area.querySelector('video');
    if (!video) return;
    video.pause();
    video.removeAttribute('src');
    video.load();
  }
  function next(focus = false) {
    reset();
    progress();
    const choice = drawPractice(pairs, picker.value, seen);
    if (!choice) {
      area.textContent = '当前没有可练习的公开对照题。';
      return;
    }
    const { task, options, s } = choice;
    const meta = [
      s.title || fmtFamily(s.family),
      s.coverage === 'all' ? modeLabel(task) : null,
      task.view ? viewLabel(task.view) : null,
      task.stimulus === 'frames' && task.view ? null : stimulus(task),
      task.split === 'dev' ? '开发集' : '测试集',
    ];
    area.innerHTML = `<div class="practice-meta">${meta.filter(Boolean).map(text).join(' · ')}</div>
    <video controls playsinline muted aria-label="本题无声视频" preload="auto" src="${media('/media/' + task.name)}"></video>
    <div class="practice-ask">这段动作表达了什么？</div>
    <div class="practice-options">${options.map((item, i) => `<button type="button" data-answer="${i}"><b>${i + 1}</b><span>${text(item.text)}</span></button>`).join('')}</div>
    <div class="practice-feedback" role="status" aria-live="polite"></div>
    <footer><span></span><button type="button" class="button" data-next>换一题 ${icon('chevron-right')}</button></footer>`;
    const video = area.querySelector('video');
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!reduced) video.play().catch(() => {});
    const buttons = [...area.querySelectorAll('[data-answer]')];
    const advance = area.querySelector('[data-next]');
    advance.addEventListener('click', () => next(true));
    for (const [i, button] of buttons.entries()) {
      button.addEventListener('click', () => {
        if (stopped || button.disabled) return;
        const hit = options[i].name === task.name;
        answered++;
        if (hit) correct++;
        progress();
        buttons.forEach((btn, index) => {
          btn.disabled = true;
          if (options[index].name === task.name) btn.classList.add('right-choice');
          else if (index === i) btn.classList.add('wrong-choice');
        });
        const feedback = area.querySelector('.practice-feedback');
        feedback.innerHTML = `<strong>${hit ? '答对了' : '正确答案是「' + text(task.text) + '」'}</strong>
          ${task.target ? ' · ' + text(task.target) + ' ' + text(task.facts[task.target]) : ''}`;
        area.querySelector('footer span').innerHTML =
          `<a class="link" href="#/tasks/${task.name}">查看任务与对照 ${icon('arrow-up-right')}</a>`;
        advance.classList.add('primary');
        advance.innerHTML = '下一题 ' + icon('chevron-right');
        advance.focus({ preventScroll: true });
      });
    }
    if (focus) video.focus({ preventScroll: true });
    root.closest('dialog').scrollTop = 0;
  }
  picker.addEventListener('change', () => next());
  const shortcuts = (e) => {
    if (e.ctrlKey || e.altKey || e.metaKey || e.target === picker || e.target.tagName === 'VIDEO') return;
    if (e.key === '1' || e.key === '2') area.querySelector(`[data-answer="${Number(e.key) - 1}"]`)?.click();
  };
  root.closest('dialog').addEventListener('keydown', shortcuts);
  next();
  return () => {
    stopped = true;
    root.closest('dialog')?.removeEventListener('keydown', shortcuts);
    reset();
  };
}
