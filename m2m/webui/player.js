import { load, media } from './source.js';
// Offline video player. The extra ink layer follows the decoded MP4, never the reference.
const icon = (id) => `<svg class="icon" aria-hidden="true"><use href="/icons.svg#${id}"/></svg>`;
const seconds = (n, duration) =>
  duration < 10
    ? n.toFixed(2) + ' s'
    : `${Math.floor(n / 60)}:${String(Math.floor(n % 60)).padStart(2, '0')}`;
const button = (name, glyph, label) =>
  `<button type="button" class="icon-button" data-player="${name}" aria-label="${label}" title="${label}">${icon(glyph)}</button>`;

export const hasTrace = (task) => task.source === 'synthetic' || task.stimulus === 'synthetic';

export function playerMarkup(task) {
  const synthetic = hasTrace(task);
  return `<section class="panel player" aria-label="视频查看器" id="player">
    <div class="player-top">
      ${
        synthetic
          ? `<div class="segmented medium" aria-label="显示模式">
        <button data-player="raw">${icon('video')}原始视频</button>
        <button data-player="trace" title="从视频像素还原接触点，仅用于复盘">${icon('pen-line')}轨迹叠加</button>
      </div>`
          : `<h2>${icon('video')}原始视频</h2>`
      }
      <span id="media-meta" class="tiny mono"></span>
    </div>
    <div class="screen">
      <video playsinline muted preload="auto" aria-label="本题无声视频" src="${media('/media/' + task.name)}"></video>
      <canvas width="1280" height="720" aria-hidden="true"></canvas>
      <button class="video-hit" data-player="toggle" aria-label="播放或暂停视频"></button>
      <div class="screen-note" role="status">正在载入视频…</div>
    </div>
    <div class="transport">
      <div class="timeline"><canvas id="segments" height="10" aria-hidden="true"></canvas>
        <input type="range" id="position" min="0" max="1" step="any" value="0" aria-label="播放位置">
      </div>
      <div class="controls">
        ${button('toggle', 'play', '播放 (空格)')}${button('reset', 'rotate-ccw', '回到开头')}
        <output class="mono" id="clock">0:00 / 0:00</output>
        <span class="spacer"></span>
        ${button('prev', 'step-back', '上一帧 (←)')}<span id="frame" class="mono"></span>${button('next', 'step-forward', '下一帧 (→)')}
        <label class="speed" title="播放速度"><select aria-label="播放速度">
          ${[0.25, 0.5, 1, 1.5, 2, 4].map((n) => `<option value="${n}" ${n === 1 ? 'selected' : ''}>${n}×</option>`).join('')}
        </select>${icon('chevron-down')}</label>${button('full', 'maximize', '全屏播放')}
      </div>
    </div>
    <div class="player-foot" id="visual-note"></div>
  </section>`;
}

export function tracePainter(movie, screen, points) {
  const ctx = screen.getContext('2d');
  const focus = calculateView();
  let lastFrame = -1;
  function calculateView() {
    const on = points.filter(Boolean);
    if (!on.length) return { x: 0, y: 0, w: 640, h: 360 };
    const x = on.map((p) => p[0] / 10),
      y = on.map((p) => p[1] / 10);
    const [l, r, t, b] = [Math.min(...x), Math.max(...x), Math.min(...y), Math.max(...y)];
    const w = Math.min(640, Math.max(360, r - l + 142, ((b - t + 135) * 16) / 9));
    const h = (w * 9) / 16;
    return {
      x: Math.min(640 - w, Math.max(0, (l + r - w) / 2 + 20)),
      y: Math.min(360 - h, Math.max(0, (t + b - h) / 2 - 12)),
      w,
      h,
    };
  }

  function paint(frame, force = false) {
    if (movie.readyState < 2 || movie.seeking || (!force && frame === lastFrame)) return;
    lastFrame = frame;
    const { x, y, w, h } = focus;
    ctx.setTransform(1280 / w, 0, 0, 720 / h, (-x * 1280) / w, (-y * 720) / h);
    ctx.drawImage(movie, 0, 0, 640, 360);
    ctx.lineWidth = 2.65;
    ctx.strokeStyle = '#194c43';
    ctx.lineJoin = ctx.lineCap = 'round';
    ctx.beginPath();
    let prev;
    for (let i = 0; i <= frame; i++) {
      const p = points[i];
      if (p) {
        const a = p[0] / 10,
          b = p[1] / 10;
        if (!prev || Math.hypot(prev[0] - p[0], prev[1] - p[1]) > 240) ctx.moveTo(a, b);
        ctx.lineTo(a, b);
      }
      prev = p;
    }
    ctx.stroke();
    const p = points[frame];
    if (p) {
      ctx.beginPath();
      ctx.arc(p[0] / 10, p[1] / 10, 4, 0, Math.PI * 2);
      ctx.fillStyle = '#f6a33b';
      ctx.fill();
    }
  }

  return paint;
}

export function attachPlayer(task, preferences) {
  const root = document.querySelector('#player');
  const $ = (s) => root.querySelector(s);
  const movie = $('video');
  const screen = $('.screen canvas');
  const slider = $('#position');
  const message = $('.screen-note');
  const synthetic = hasTrace(task);
  const controller = new AbortController();
  const opts = { signal: controller.signal };
  let show = synthetic && preferences.overlay;
  let points = null,
    loading = synthetic,
    paint = null,
    tick = 0,
    initial = false,
    dead = false;
  let frames = task.frames || 0,
    fps = task.fps || (synthetic ? 30 : 0),
    preview = show || (!synthetic && task.source === 'public' && preferences.preview !== false),
    nextPosition;
  const overlay = () => show && points !== null;
  const index = () => Math.max(0, Math.min(frames - 1, Math.floor((movie.currentTime || 0) * fps + 0.0001)));

  function drawSegments() {
    const rail = $('#segments');
    if (!points || !show) {
      rail.hidden = true;
      return;
    }
    rail.hidden = false;
    rail.width = points.length * 2;
    const bars = rail.getContext('2d');
    bars.fillStyle = '#7fa99c';
    points.forEach((p, i) => {
      if (p) bars.fillRect(i * 2, 0, 2, 10);
    });
  }

  function update(force = false) {
    if (dead || !Number.isFinite(movie.duration)) return;
    const n = index();
    slider.value = movie.currentTime;
    slider.style.setProperty('--progress', `${(100 * movie.currentTime) / movie.duration}%`);
    slider.setAttribute('aria-valuetext', `${movie.currentTime.toFixed(2)} 秒`);
    $('#clock').textContent =
      `${seconds(movie.currentTime, movie.duration)} / ${seconds(movie.duration, movie.duration)}`;
    $('#frame').textContent = frames
      ? `${fps && (synthetic || task.fps) ? '' : '≈ '}${n + 1} / ${frames} 帧`
      : '';
    if (overlay() && paint) paint(n, force);
  }

  function loop() {
    update();
    if (!movie.paused && !dead) tick = requestAnimationFrame(loop);
  }
  function state() {
    const play = $('.controls [data-player="toggle"]');
    play.innerHTML = icon(movie.paused ? 'play' : 'pause');
    play.title = movie.paused ? '播放 (空格)' : '暂停 (空格)';
    play.setAttribute('aria-label', play.title);
    cancelAnimationFrame(tick);
    loop();
  }
  function changeMode() {
    if (synthetic) {
      $('[data-player="trace"]').setAttribute('aria-pressed', String(show));
      $('[data-player="raw"]').setAttribute('aria-pressed', String(!show));
      $('[data-player="trace"]').disabled = !loading && !points;
    }
    screen.hidden = !overlay();
    $('#visual-note').innerHTML = synthetic
      ? `<span class="contact"><i></i>落笔</span><span class="contact lift"><i></i>抬笔</span>
        <span class="visual-hint">${show ? (loading ? '正在提取接触点…' : '像素还原 · 仅复盘显示') : !points && !loading ? '轨迹不可用，请检查 FFmpeg' : '无声原片 · Native 输入'}</span>`
      : `${icon('volume-x')}无声视频 · 按原始帧复盘`;
    drawSegments();
    update(true);
  }
  function seek(time) {
    if (!Number.isFinite(movie.duration)) return;
    preview = false;
    nextPosition = Math.max(0, Math.min(movie.duration, time));
    movie.currentTime = nextPosition;
    update();
  }
  function step(dir) {
    if (!fps || !frames) return;
    movie.pause();
    const n = nextPosition != null ? Math.floor(nextPosition * fps) : index();
    seek((Math.max(0, Math.min(frames - 1, n + dir)) + 0.25) / fps);
  }
  function toggle() {
    if (!movie.paused) {
      movie.pause();
      return;
    }
    if (preview || movie.ended || movie.currentTime >= movie.duration - 0.02) seek(0);
    preview = false;
    movie.play().catch((e) => {
      if (!dead && e.name !== 'AbortError') {
        message.textContent = '浏览器无法播放此视频';
        message.hidden = false;
      }
    });
  }
  function init() {
    if (!Number.isFinite(movie.duration) || initial) return;
    initial = true;
    fps = synthetic ? 30 : fps;
    frames = frames || points?.length || Math.round(movie.duration * fps);
    slider.max = movie.duration;
    movie.playbackRate = preferences.speed;
    $('#media-meta').textContent =
      `${movie.videoWidth} × ${movie.videoHeight}${fps ? ' · ' + Number(fps.toFixed(2)) + ' FPS' : ''}`;
    // Start on a representative frame for review. Play always starts at 0 from this preview.
    if (preview) movie.currentTime = Math.max(0, movie.duration * (synthetic ? 0.8 : 0.52));
    update();
  }
  movie.addEventListener('loadedmetadata', init, opts);
  movie.addEventListener(
    'loadeddata',
    () => {
      message.hidden = true;
      update(true);
    },
    opts,
  );
  movie.addEventListener(
    'error',
    () => {
      message.hidden = false;
      message.textContent = '视频加载失败，请检查本地 MP4。';
    },
    opts,
  );
  movie.addEventListener(
    'seeked',
    () => {
      nextPosition = undefined;
      update(true);
    },
    opts,
  );
  movie.addEventListener('play', state, opts);
  movie.addEventListener('pause', state, opts);
  movie.addEventListener('ended', () => update(true), opts);
  slider.addEventListener('input', () => seek(+slider.value), opts);
  $('.speed select').value = String(preferences.speed);
  $('.speed select').onchange = (e) => {
    movie.playbackRate = preferences.speed = +e.target.value;
  };
  root.addEventListener(
    'click',
    async (event) => {
      const action = event.target.closest('[data-player]')?.dataset.player;
      switch (action) {
        case 'toggle':
          toggle();
          break;
        case 'prev':
          step(-1);
          break;
        case 'next':
          step(1);
          break;
        case 'reset':
          movie.pause();
          seek(0);
          break;
        case 'trace':
        case 'raw':
          show = preferences.overlay = action === 'trace';
          changeMode();

          break;
        case 'full':
          if (document.fullscreenElement) await document.exitFullscreen();
          else if (root.requestFullscreen) await root.requestFullscreen();
          else movie.webkitEnterFullscreen?.();
          break;
      }
    },
    opts,
  );
  document.addEventListener(
    'fullscreenchange',
    () => {
      const full = $('[data-player="full"]');
      full.innerHTML = icon(document.fullscreenElement ? 'minimize' : 'maximize');
      full.setAttribute('aria-label', document.fullscreenElement ? '退出全屏' : '全屏播放');
    },
    opts,
  );
  document.addEventListener(
    'keydown',
    (e) => {
      if (
        e.altKey ||
        e.metaKey ||
        e.ctrlKey ||
        document.querySelector('dialog[open]') ||
        e.target.closest('select,input,textarea,a,summary') ||
        (e.target.closest('button') && (!root.contains(e.target) || e.key === ' '))
      )
        return;
      if (['ArrowLeft', 'ArrowRight', ' '].includes(e.key)) {
        e.preventDefault();
        if (e.key === ' ') toggle();
        else step(e.key === 'ArrowLeft' ? -1 : 1);
      }
    },
    opts,
  );
  if (movie.readyState >= 1) init();
  if (movie.readyState >= 2) message.hidden = true;
  changeMode();
  if (synthetic)
    load('/api/trace/' + task.name, opts)
      .then((data) => {
        if (data.sha256 !== task.sha256 || !data.points?.length) throw new Error('source');
        points = data.points;
        frames = points.length;
        paint = tracePainter(movie, screen, points);
      })
      .catch(() => {
        show = false;
        if (!dead && preview) seek(0);
      })
      .finally(() => {
        loading = false;
        if (!dead) changeMode();
      });
  if (!synthetic && (!fps || !frames)) {
    const controls = ['prev', 'next'].map((k) => $('[data-player="' + k + '"]'));
    controls.forEach((b) => (b.disabled = true));
    load('/api/tasks/' + task.name, opts)
      .then((d) => {
        if (!d.media || dead) return;
        fps = d.media.fps;
        frames = d.media.frames;
        $('#media-meta').textContent = `${d.media.width} × ${d.media.height} · ${Number(fps.toFixed(2))} FPS`;
        controls.forEach((b) => (b.disabled = false));
        update();
      })
      .catch(() => {});
  }
  return () => {
    dead = true;
    controller.abort();
    cancelAnimationFrame(tick);
    movie.pause();
    movie.removeAttribute('src');
    movie.load();
  };
}
