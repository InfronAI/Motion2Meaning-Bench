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
export const modes = { write: 'Inkless writing', sign: 'Sign language', lip: 'Lip reading', gesture: 'Touchless gestures', all: 'Three modalities' };
export const hasViews = (s) => ['csl-v1', 'csl-sparse-v1'].includes(s.profile);
export const viewLabel = (key) => ({ front: 'Front', left: 'Left' })[key];
export const recordingLabel = (t) =>
  t.view ? viewLabel(t.view) + ' · Signer ' + t.signer : 'Take ' + t.take;
export const modeLabel = (t) =>
  t.mode === 'lip'
    ? t.profile === 'grid-v1'
      ? 'English lip reading'
      : 'Mandarin lip reading'
    : t.mode === 'sign'
      ? t.source === 'public' || t.profile === 'continuous-digits-v1'
        ? hasViews(t) || t.profile === 'words-v1'
          ? 'Chinese National Sign Language'
          : 'Taiwan Sign Language'
        : 'Chinese Sign Language'
      : modes[t.mode];
export const stimulus = (t) =>
  hasTrace(t)
    ? 'Synthetic writing'
    : t.stimulus === 'frames'
      ? 'Sampled frames'
      : t.stimulus === 'sequence'
        ? 'Concatenated recordings'
        : 'Live recording';
export const sourceLabel = (s) =>
  s.source === 'synthetic'
    ? 'Synthetic writing'
    : s.source === 'human'
      ? 'Locally collected'
      : s.coverage === 'all'
        ? 'Recorded and synthetic'
        : s.profile === 'csl-sparse-v1'
          ? 'Sampled frames'
          : 'Recorded video';
export const canTranscribe = (mode) => ['write', 'lip', 'all'].includes(mode);
export const auditInfo = (a) => ({
  'Different-length reference groups': a.pairs_with_different_lengths + ' / ' + a.pairs,
  'Decoded video frame': a.frames.toLocaleString('en-US'),
  ...(a.source_clips != null
    ? {
        'Source clip': a.source_clips + ' clips',
        ...(a.stimuli?.sequence ? { 'Shot clip stitching': a.stimuli.sequence + ' tasks' } : {}),
      }
    : { 'Contact state error': a.contact_errors + ' frames', 'Average localization deviation': a.mean_error_px + ' px' }),
});

export function scoreNote(s) {
  return (
    {
      'words-v1':
        'Shared 16 candidate words with public and fixed ordering. Scored by semantic meaning. Correct lip, pen, and sign for the same word counts as full triple match. Monosyllabic words may have similar lip shapes.',
      'digits-v1':
        'Verify digits position by position, preserving order and repeated digits. Three-way correct requires independent and accurate lip reading, writing, and sign language responses for the same number. Text metrics count only lip reading and writing..',
      'syllables-v1':
        'Select Chinese characters matching the pronunciation from a fixed 12-character lexicon. Each pair shares the same initial consonant and tone, differing only in the rhyme. Round 1 and 2 feature two speakers. During testing, a different signer is used; the lexicon remains consistent..',
      'mandarin-v1': 'Check if the main verb is correct. Transcription accuracy is separately evaluated for full sentence and character error rate. Correct verb does not imply correct full sentence reading..',
      'csl-v1':
        'Score by semantic meaning and listed synonyms. For the same person and same word, answer correctly on both left and right views to count toward double-view accuracy. Frame alignment is not required between the two camera views..',
      'csl-sparse-v1':
        'Score by semantic meaning and listed synonyms. Both views correct only when the same person and same word are accurate in both left and right views. Images play in sequence; playback speed is for viewing only.',
      'tsl-v1':
        'Official score verification: Chinese word meaning. Accepts pre-listed synonyms and partial simplified-traditional character variants. Scores not based on character-by-character transcription. Samples not segmented by signer..',
      'gesture-v1':
        'Correct only if action type and direction are both accurate. Target accuracy evaluates only direction. Ignore preparatory and follow-through actions, judged from observer’s perspective.',
      'grid-v1': 'Verify actions, colors, characters, and digits. Target accuracy considered only for digits. Full sentence transcription and character error rate separately calculated..',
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
        ? '<p>View material source and accepted answers after reference answer is shown.</p>'
        : `
      ${d.accepted?.length ? `<p>This question“${text(t.target)}”Also accepted ${d.accepted.map(text).join(', ')}.</p>` : ''}
      ${hasTrace(t) ? `<article class="citation"><a class="link" href="https://registry.npmjs.org/hanzi-writer-data/-/hanzi-writer-data-2.0.1.tgz" target="_blank" rel="noreferrer">hanzi-writer-data 2.0.1 ${icon('arrow-up-right')}</a> · Make Me a Hanzi · Arphic Public License<p>Generate pen motion from stroke order lines in Chinese characters. Reconstruct trajectory from pixel interface in playback view.</p></article>` : d.references.map(citation).join('')}
    `
    }
  </div>`;
}

const cards = {
  'syllables-v1': [3.5, 'v04', 'B', 'Distinguish monosyllabic tokens with identical initials and tones, retry with a different speaker.'],
  'mandarin-v1': [1, 'l03', 'A', 'Look at mouth movements, transcribe the full phrase, and identify the main verb.'],
  'csl-v1': [1.5, 'c03', 'A', 'Identify the same sign language word from full front and left-side actions.'],
  'csl-sparse-v1': [2.5, 'f10', 'A', 'Identify semantics from ordered images, align across different signer expressions.'],
  'tsl-v1': [2, 's02', 'A', 'Translate independent sign lexemes with hand shape, position, and motion.'],
  'gesture-v1': [3, 'h06', 'A', 'From viewer’s perspective, distinguish swipe, lift, and push-pull.'],
  'grid-v1': [4, 'g01', 'A', 'Read six-word command, verify action, color, letter, and number.'],
  standard: [5, 'q01', 'A', 'Reconstruct Chinese characters from pen motion without ink trace.'],
  'matched-v1': [6, 'd01', 'B', 'When two items are from the same group and have identical duration, verify whether the model relies on temporal cues.'],
  'kinematic-v1': [6.2, 'q01', 'A', 'Pen shaft unchanged, observe distance between pen and shadow to distinguish downstroke and upstroke.'],
  'kinematic-matched-v1': [6.4, 'd01', 'B', 'Remove pen color markers, align by group duration, verify if pen stroke can be recovered from pen shadow.'],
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
        s.source === 'human' ? 'Videos locally collected and reviewed. For authorized evaluation use only.' : summary || s.note || '';
      const results = eligible.filter((r) => list.some((part) => part.id === r.suite));
      const leaderboard = board(list);
      const title = text(fmtFamily(s.family));
      return `<article class="collection-card panel" data-mode="${s.coverage}">
      <a href="${taskLink(t)}" class="preview-link" aria-label="Browse ${title} Task">
        <div class="clip-preview" data-type="${t.mode}">
          <video muted playsinline preload="metadata" aria-hidden="true" data-preview="${t.name}" src="${media('/media/' + t.name)}"></video>
          ${hasTrace(t) ? '<canvas width="1280" height="720" aria-hidden="true"></canvas>' : ''}
          <span class="sample-type">${icon(glyph[t.mode])}${hasTrace(t) ? 'Synthetic · Pen preview' : text(modeLabel(t)) + (t.stimulus === 'frames' ? ' · Frame extraction' : ' · Recorded')}</span>
        </div>
        <div class="card-name"><h2>${title}</h2>${icon('arrow-up-right')}</div>
        <p>${text(desc)}</p>
      </a>
      <footer><span>${all(list)} tasks</span><span data-scene-count="${text(s.family)}">${results.length} results</span>
        <a class="link" href="${leaderboard}" aria-label="View ${title} Leaderboard">Leaderboard ${icon('chevron-right')}</a>
      </footer>
    </article>`;
    })
    .join('');
  const filterNames = [...new Set(book.map((g) => g[0].coverage))];
  const filters =
    filterNames.length > 1
      ? `<div class="segmented scene-filter">${['', ...filterNames]
          .map(
            (k) => `<button data-scenes-filter="${k}" aria-pressed="${!k}">${k ? modes[k] : 'All'}</button>`,
          )
          .join('')}</div>`
      : '';
  root.innerHTML = `<div class="board scenes-home">
    <div class="page-title"><div><h1>Scenes</h1><span class="tiny scene-totals">${groups.length} task families <i></i> ${data.tasks.length} Harbor tasks</span></div>
    <div class="actions scene-actions">${groups.some(([s]) => s.source !== 'human') ? `<button class="button" data-action="practice">${icon('circle-help')} Try a task</button>` : ''}
    <a class="link" href="#/data">Data and collection ${icon('arrow-up-right')}</a></div></div>
    ${featured.length ? '<section class="panel triad" aria-label="Three ways to express the same message"></section>' : ''}
    ${book.length ? `<div class="scene-heading"><h2>Task families</h2>${filters}</div><div class="scene-grid">${cardsMarkup}</div>` : ''}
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
        candidates.find((t) => t.profile === s.profile && ((t.pair === 'w01' && t.side === 'A') || t.facts[t.target] === '5')) ||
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
          ? `<div role="group" aria-label="Choose a task family" class="segmented triad-tabs">
        ${featured.map(([s]) => `<button data-triad="${s.profile}" aria-pressed="${suite.profile === s.profile}">${text(s.title)}</button>`).join('')}
        </div>`
          : `<h2>${text(suite.title)}</h2>`;
      const sample = candidates
        .filter((t) => t.profile === suite.profile)
        .map(
          (t) =>
            `<option value="${t.name}" ${t.name === first.name ? 'selected' : ''}>${words ? 'Word' : 'Number'} ${text(t.facts[t.target])} · ${t.split === 'dev' ? 'Development' : 'Test'}</option>`,
        )
        .join('');
      region.innerHTML = `<div class="triad-head">
        <div>${tabs}<span class="tag subtag">${all(current)} tasks</span>
        <p>${words ? 'Compare the same word in speech, writing and sign language.' : ref.length > 1 ? 'The speech and sign videos join individual digit clips in sequence.' : 'Compare the same digit in speech, writing and sign language.'}</p></div>
        <div class="actions"><label class="select"><select aria-label="Choose a sample">${sample}</select>${icon('chevron-down')}</label>
        <a class="button primary" href="${taskLink(first)}">Open task ${icon('chevron-right')}</a></div>
      </div>
      ${monitorMarkup(items, { caption, icon })}
      <a class="link featured-board" href="${board(current)}">${icon('trophy')} Three-way leaderboard ${icon('chevron-right')}</a>`;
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
