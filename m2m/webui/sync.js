import { load, media } from './source.js';
import { tracePainter, hasTrace } from './player.js';

// The longest video provides the clock. Percentage alignment is a viewing aid
// for clips recorded independently. Frame labels always refer to the source.
export function clipPosition(position, duration, longest, relative) {
  return Math.max(0, Math.min(duration, relative ? duration * (position / longest) : position));
}
const frameRate = (item) => item.fps || (hasTrace(item) ? 30 : 0);

export function durationGap(a, b) {
  if (!a.frames || !b.frames || !frameRate(a) || !frameRate(b)) return null;
  return Math.abs(a.frames / frameRate(a) - b.frames / frameRate(b));
}

// Seconds use the fastest native cadence. Percentage alignment uses the densest
// clip in normalized time so that stepping can't skip a frame of any clip.
export function stepGrid(items, longest, relative) {
  if (!(longest > 0) || !items.length) return null;
  const rates = items.map(frameRate);
  if (rates.some((rate) => !(rate > 0))) return null;
  const sizes = items.map((item, i) => item.frames || Math.round(item.duration * rates[i]));
  if (relative && sizes.some((n) => !(n > 0))) return null;
  const counts = relative ? sizes : rates.map((r) => r * longest);
  const ticks = Math.max(...counts);
  return {
    rate: ticks / longest,
    steps: Math.ceil(ticks - 1e-6),
    together: counts.every((n) => n === ticks),
  };
}

export function stepPosition(t, dir, grid) {
  if (!grid) return t + dir / 10;
  const last = grid.steps - 1;
  const n = Math.min(last, Math.floor(t * grid.rate + 0.0001));
  return (Math.min(last, Math.max(0, n + dir)) + 0.25) / grid.rate;
}

export function monitorMarkup(items, { icon, caption }) {
  const synthetic = items.some(hasTrace);
  const frameStep = items.every((item) => item.fps || hasTrace(item));
  const button = (key, id, title) =>
    `<button class="icon-button" data-sync="${key}" aria-label="${title}" title="${title}">${icon(id)}</button>`;
  return `<section class="monitor">
    <div class="multi-screen${items.length === 3 && items.every((t) => t.view) ? ' signer-comparison' : ''}" style="--clips:${items.length}">
    ${items
      .map(
        (t) => `<figure>
      <figcaption>${caption(t)}</figcaption>
      <div class="screen">
        <video muted playsinline preload="auto" src="${media('/media/' + t.name)}" aria-label="${t.name}"></video>
        <canvas width="1280" height="720" hidden aria-hidden="true"></canvas>
        <button data-sync="toggle" aria-label="同步播放或暂停" class="video-hit"></button>
      </div>
      <div class="monitor-time mono"></div>
    </figure>`,
      )
      .join('')}</div>
    <div class="sync-controls">
      <input type="range" id="sync-range" min="0" max="1" step="any" value="0" aria-label="同步播放位置" disabled>
      <div class="controls">
        ${button('toggle', 'play', '同步播放')}${button('reset', 'rotate-ccw', '回到开头')}
        <output class="mono"></output><span class="spacer"></span>
        ${button('prev', 'step-back', frameStep ? '同时退一帧' : '后退 0.1 秒')}
        ${button('next', 'step-forward', frameStep ? '同时进一帧' : '前进 0.1 秒')}
        <label class="speed"><select aria-label="同步播放速度">${[0.25, 0.5, 1, 1.5, 2, 4].map((x) => `<option value="${x}">${x}×</option>`).join('')}</select>${icon('chevron-down')}</label>
        ${synthetic ? `<button data-sync="trace" class="button" aria-pressed="false" disabled>${icon('pen-line')}轨迹</button>` : ''}
      </div>
    </div>
    <div class="sync-footer">
      <div class="segmented sync-alignment" role="group" aria-label="对齐方式">
        <button data-sync="absolute" aria-pressed="true">按秒</button>
        <button data-sync="relative" aria-pressed="false">按进度</button>
      </div>
      <div class="tiny sync-note" role="status">正在读取视频…</div>
    </div>
  </section>`;
}

export function attachMonitor(root, items, prefs, icon) {
  const events = new AbortController();
  const opts = { signal: events.signal };
  const $ = (s) => root.querySelector(s);
  const clips = Array.from(root.querySelectorAll('figure'), (figure, i) => ({
    item: items[i],
    movie: figure.querySelector('video'),
    canvas: figure.querySelector('canvas'),
    time: figure.querySelector('.monitor-time'),
  }));
  const toggle = $('.controls [data-sync="toggle"]'),
    trace = $('[data-sync="trace"]');
  const slider = $('input'),
    speed = $('select'),
    status = $('.sync-note');
  let master,
    relative = Boolean(prefs.relative),
    noTrace = false,
    overlay = false,
    playing = false,
    preview = Boolean(prefs.previewAt || (trace && prefs.overlay && items.every(hasTrace)));
  let grid = null;
  let tick = 0,
    broken = false;
  speed.value = String(prefs.speed);
  const at = (movie, t) => clipPosition(t, movie.duration, master.duration, relative);
  function setRates() {
    if (!master) return;
    for (const c of clips) {
      const { movie } = c;
      const factor = relative ? movie.duration / master.duration : 1;
      const rate = Number(speed.value) * factor;
      // Very short clips in percentage mode can fall below the browser's
      // native playback limit. Seek on frame changes instead of drifting.
      c.stepped = movie !== master && rate < 0.0625;
      if (c.stepped) movie.pause();
      else movie.playbackRate = rate;
    }
  }
  function describe() {
    for (const key of ['absolute', 'relative']) {
      $('[data-sync="' + key + '"]').setAttribute('aria-pressed', String((key === 'relative') === relative));
    }
    const explain = relative
      ? '各段按相同比例播放，动作不一定逐帧对齐。'
      : '按原片时间同步，短片播完后保留最后一帧。';
    status.textContent = explain + (noTrace ? '轨迹不可用。' : trace ? '轨迹由像素复原。' : '');
    if (!master) return;
    grid = stepGrid(
      clips.map((c) => ({ ...c.item, duration: c.movie.duration })),
      master.duration,
      relative,
    );
    const basis = grid?.together ? '同时' : relative ? '按帧数最多的视频' : '按最高帧率';
    for (const [key, step] of [
      ['prev', '退'],
      ['next', '进'],
    ]) {
      const el = $('[data-sync="' + key + '"]');
      el.setAttribute(
        'aria-label',
        (el.title = grid ? basis + step + '一帧' : (key === 'prev' ? '后退' : '前进') + ' 0.1 秒'),
      );
    }
  }
  function redraw(force = false) {
    if (!master || broken || events.signal.aborted) return;
    const position = master.currentTime;
    slider.value = position;
    slider.style.setProperty('--progress', (100 * position) / master.duration + '%');
    $('output').textContent = position.toFixed(2) + ' / ' + master.duration.toFixed(2) + ' s';
    for (const { movie, canvas, item, time, paint, stepped } of clips) {
      const fps = frameRate(item);
      const rate = fps || 30;
      const target = at(movie, position);
      if (
        playing &&
        movie !== master &&
        !movie.seeking &&
        (stepped
          ? Math.floor(movie.currentTime * rate) !== Math.floor(target * rate)
          : Math.abs(movie.currentTime - target) > 0.06)
      ) {
        movie.currentTime = target;
      }
      const frames = item.frames || Math.round(movie.duration * rate);
      const n = Math.min(frames - 1, Math.floor(movie.currentTime * rate + 0.0001));
      const label =
        (fps
          ? '第 ' + (n + 1) + ' / ' + frames + ' 帧' + (item.view && clips.length === 3 ? '\n' : ' · ')
          : '') +
        movie.currentTime.toFixed(2) +
        ' / ' +
        movie.duration.toFixed(2) +
        ' s';
      if (time.textContent !== label) time.textContent = label;
      canvas.hidden = !overlay || !paint;
      if (overlay && paint) paint(n, force);
    }
  }
  function loop() {
    if (!playing || broken) return;
    redraw();
    tick = requestAnimationFrame(loop);
  }
  function seek(time) {
    const position = Math.max(0, Math.min(master.duration, time));
    for (const { movie } of clips) movie.currentTime = at(movie, position);
    redraw(true);
  }
  function pause() {
    playing = false;
    cancelAnimationFrame(tick);
    for (const { movie } of clips) movie.pause();
    toggle.innerHTML = icon('play');
    toggle.setAttribute('aria-label', (toggle.title = '同步播放'));
    if (master && !broken) seek(master.currentTime);
  }
  function playPause() {
    if (!master || broken) return;
    if (playing) {
      pause();
      return;
    }
    if (preview || master.ended || master.currentTime >= master.duration - 0.005) seek(0);
    preview = false;
    playing = true;
    toggle.innerHTML = icon('pause');
    toggle.setAttribute('aria-label', (toggle.title = '同步暂停'));
    for (const { movie, stepped } of clips) {
      if (!stepped && movie.currentTime < movie.duration)
        movie.play().catch((err) => {
          if (!events.signal.aborted && err.name !== 'AbortError') {
            pause();
            status.textContent = '视频播放中断，请点击播放重试。';
          }
        });
    }
    loop();
  }
  function changeMode(show) {
    overlay = show;
    trace?.setAttribute('aria-pressed', String(show));
    redraw(true);
  }
  function action(key) {
    if (!master || broken) return;
    if (key === 'absolute' || key === 'relative') {
      const resume = playing;
      pause();
      relative = key === 'relative';
      setRates();
      describe();
      seek(master.currentTime);
      if (resume) playPause();
    }
    if (key === 'toggle') playPause();
    if (key === 'reset') {
      pause();
      preview = false;
      seek(0);
    }
    if (key === 'trace' && !trace.disabled) changeMode(!overlay);
    if (['prev', 'next'].includes(key)) {
      pause();
      preview = false;
      const d = key === 'prev' ? -1 : 1;
      seek(stepPosition(master.currentTime, d, grid));
    }
  }
  function init() {
    if (master || broken || clips.some((c) => !Number.isFinite(c.movie.duration))) return;
    master = clips.reduce((best, c) => (c.movie.duration > best.duration ? c.movie : best), clips[0].movie);
    master.addEventListener('ended', pause, opts);
    slider.max = master.duration;
    slider.disabled = false;
    describe();
    setRates();
    if (preview) seek(master.duration * (prefs.previewAt || 0.8));
    redraw(true);
  }
  for (const { movie } of clips) {
    movie.playbackRate = prefs.speed;
    movie.addEventListener('loadedmetadata', init, opts);
    for (const event of ['loadeddata', 'seeked']) movie.addEventListener(event, () => redraw(true), opts);
    movie.addEventListener(
      'error',
      () => {
        broken = true;
        pause();
        status.textContent = '有视频无法载入，请检查本地文件。';
      },
      opts,
    );
  }
  init();
  if (trace)
    Promise.all(
      clips
        .filter((c) => hasTrace(c.item))
        .map(async (c) => {
          const data = await load('/api/trace/' + c.item.name, opts);
          if (data.sha256 !== c.item.sha256 || !data.points?.length) throw new Error('source');
          c.paint = tracePainter(c.movie, c.canvas, data.points);
        }),
    )
      .then(() => {
        if (events.signal.aborted) return;
        trace.disabled = false;
        changeMode(prefs.overlay);
      })
      .catch(() => {
        if (!events.signal.aborted && !broken) {
          noTrace = true;
          describe();
        }
      });
  speed.addEventListener(
    'change',
    () => {
      const resume = playing;
      if (resume) pause();
      setRates();
      if (resume) playPause();
    },
    opts,
  );
  slider.addEventListener(
    'input',
    () => {
      const value = +slider.value;
      pause();
      preview = false;
      seek(value);
    },
    opts,
  );
  root.addEventListener('click', (e) => action(e.target.closest('[data-sync]')?.dataset.sync), opts);
  document.addEventListener(
    'keydown',
    (e) => {
      if (
        (document.querySelector('dialog[open]') && !root.closest('dialog[open]')) ||
        e.altKey ||
        e.ctrlKey ||
        e.metaKey ||
        e.target.closest('input,select,textarea')
      )
        return;
      const key = { ' ': 'toggle', ArrowLeft: 'prev', ArrowRight: 'next' }[e.key];
      if (!key || (e.key === ' ' && e.target.closest('button'))) return;
      e.preventDefault();
      action(key);
    },
    opts,
  );
  return () => {
    events.abort();
    playing = false;
    cancelAnimationFrame(tick);
    for (const { movie } of clips) {
      movie.pause();
      movie.removeAttribute('src');
      movie.load();
    }
  };
}
