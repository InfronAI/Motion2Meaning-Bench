import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { align, candidates, mcnemarP } from '../m2m/webui/compare.js';

function fixture(folder, split = 'dev') {
  const root = new URL('../', import.meta.url);
  const raw = readFileSync(new URL(`${folder}/${split}/index.jsonl`, root), 'utf-8');
  return raw
    .trim()
    .split('\n')
    .map((line) => ({ ...JSON.parse(line), suite: folder }));
}
function experiment(id, tasks, passed) {
  return {
    id,
    agent: 'trace',
    model: 'sample',
    eligible: true,
    track: 'agent',
    suite: tasks[0].suite,
    outcomes: Object.fromEntries(tasks.map((t) => [t.name, passed(t) ? 'pass' : 'miss'])),
  };
}
const standard = fixture('tasks');
const matched = fixture('tasks-controlled');
const all = [...matched, ...standard].reverse();
test('two rendering variants align by message, side and take despite unique task IDs', () => {
  const left = experiment('baseline', standard, (t) => t.side === 'A');
  const right = experiment('augmented', matched, (t) => t.dimension !== 'quantity');
  const result = align(left, right, all);
  assert.equal(result.length, 6);
  assert.equal(result.filter((x) => x.group === 'right').length, 5);
  assert.equal(result.filter((x) => x.group === 'neither').length, 1);
  for (const p of result)
    for (const side of ['A', 'B']) {
      assert.equal(p[side].task.text, p[side].peer.text);
      assert.equal(p[side].peer.side, side);
      assert.notEqual(p[side].task.name, p[side].peer.name);
    }
});
test('disagreements, unchanged winners and ties are distinct', () => {
  const l = experiment('l', standard, (t) => !['direction', 'time'].includes(t.dimension));
  const r = experiment('r', standard, (t) => !['direction', 'quantity'].includes(t.dimension));
  const result = align(l, r, all);
  assert.equal(result.filter((x) => x.changed).length, 2);
  assert.equal(result.filter((x) => x.group === 'both').length, 3);
  assert.equal(result.filter((x) => x.group === 'neither').length, 1);
  assert.equal(result.filter((x) => x.group === 'left').length, 1);
  assert.equal(result.filter((x) => x.group === 'right').length, 1);
});
test('incomplete, mismatched, human or control cohorts never silently pair', () => {
  const l = experiment('first', standard, () => true);
  const r = experiment('second', matched, () => true);
  assert.equal(align(l, l, all), null);
  assert.equal(align(l, { ...r, eligible: false }, all), null);
  assert.equal(align(l, r, all.slice(1)), null);
  assert.equal(
    align(
      l,
      r,
      all.map((t) => ({ ...t, source: 'human' })),
    ),
    null,
  );
  const changed = all.map((t, i) => (i ? t : { ...t, facts: { ...t.facts, '数量': '999' } }));
  assert.equal(align(l, r, changed), null);
  const mixed = all.map((t) => (t.suite === l.suite ? { ...t, split: 'test' } : t));
  assert.equal(align(l, r, mixed), null);
  assert.equal(align(l, { ...r, outcomes: {} }, all), null);
  const same = experiment('same', standard, () => true);
  assert.deepEqual(candidates(l, [l, r, same, { ...r, eligible: false, id: 'control' }], all), [same, r]);
});

import {
  inGroup,
  matchesOutcome,
  matchesTask,
  ordered,
  selectTrials,
  targetGroups,
  trialHash,
} from '../m2m/webui/inspect.js';

test('search includes normalized facts and selects the actual side of the pair', () => {
  const a = standard.find((t) => t.pair.toUpperCase() === 'Q01' && t.side === 'A');
  const b = standard.find((t) => t.pair.toUpperCase() === 'Q01' && t.side === 'B');
  assert.equal(matchesTask(a, '20', '数量'), false);
  assert.equal(matchesTask(b, '  20 ', '数量'), true);
  assert.equal(matchesTask(b, 'Q01-B', '数量'), true);
  assert.equal(matchesTask(b, b.name.toUpperCase(), '数量'), true);
  assert.equal(matchesTask(b, '数量', '数量'), true);
});
test('links retain trial filters, empty views never show an unrelated answer', () => {
  const rows = standard.map((item, i) => ({
    item,
    status: i % 2 ? 'miss' : 'invalid',
    trial: {
      diagnostic: {
        text_match: true,
        failure: i % 2 ? null : 'unknown_keys',
        fields: i % 2 ? { '数量': 'wrong' } : {},
      },
    },
  }));
  const scope = 'by_dimension/quantity';
  const filter = 'field/数量/wrong';
  const selected = selectTrials(rows, 'other', filter, scope);
  assert.equal(selected.items.length, 1);
  assert.equal(selected.entry.item.side, 'B');
  assert.equal(selectTrials(rows, 'other', 'field/时间/missing', scope).entry, undefined);
  assert.equal(selectTrials(rows, 'other', 'format/unknown_keys', scope).entry.item.side, 'A');
  assert.equal(selectTrials(rows, 'other', 'schema', scope).items.length, 1);
  assert.equal(selectTrials(rows, 'other', 'loss', scope).items.length, 2);
  assert.equal(matchesOutcome(rows[1], 'fact'), true);
  assert.equal(matchesOutcome({ status: 'pending' }, 'read'), false);
  const url = trialHash('#/runs/id/task', filter, scope);
  const params = new URLSearchParams(url.split('?')[1]);
  assert.equal(params.get('scope'), scope);
  assert.equal(params.get('filter'), filter);
  assert.equal(trialHash('#/runs/id', '', ''), '#/runs/id');
  assert.equal(inGroup({ mode: 'write', take: 2 }, 'by_role/write-2'), true);
  assert.equal(inGroup({ mode: 'write', take: 3 }, 'by_role/write-2'), false);
  assert.equal(inGroup({ mode: 'sign' }, 'by_mode/lip'), false);
});
test('metric sorting uses competition ranks, lower CER first, no rank for absent values', () => {
  const rows = [
    { id: 'd', pair: 0.3, cer: 0.3 },
    { id: 'b', pair: 0.5, cer: 2 },
    { id: 'a', pair: 0.5, cer: 0.5 },
    { id: 'c', pair: 0, cer: null },
  ];
  const ranks = (metric) => ordered(rows, metric, (r, k) => r[k]).map((v) => [v.run.id, v.rank]);
  assert.deepEqual(ranks('pair'), [
    ['a', 1],
    ['b', 1],
    ['d', 3],
    ['c', 4],
  ]);
  assert.deepEqual(ranks('cer'), [
    ['d', 1],
    ['a', 2],
    ['b', 3],
    ['c', null],
  ]);
  assert.equal(rows[0].id, 'd');
});

import { relatedVideos } from '../m2m/webui/compare.js';

test('synchronized media keeps sides, versions, splits and human rounds separate', () => {
  const item = standard[0];
  const versions = relatedVideos(item, all);
  assert.deepEqual(
    versions.pair.map((t) => t.side),
    ['A', 'B'],
  );
  assert.deepEqual(
    versions.versions.map((t) => t.suite),
    ['tasks', 'tasks-controlled'],
  );
  assert.ok(versions.versions.every((t) => t.text === item.text));
  assert.equal(
    relatedVideos(
      item,
      all.map((t) => (t.suite === item.suite ? t : { ...t, split: 'test' })),
    ).versions,
    undefined,
  );
  const recordings = versions.pair.flatMap((t) =>
    [1, 2].flatMap((take) =>
      ['write', 'lip', 'sign'].map((mode) => ({ ...t, take, mode, source: 'human', coverage: 'all' })),
    ),
  );
  const chosen = recordings.at(-1);
  const { pair, modes } = relatedVideos(chosen, recordings);
  assert.equal(pair.length, 2);
  assert.ok(pair.every((t) => t.mode === 'sign' && t.take === chosen.take));
  assert.deepEqual(
    modes.map((t) => t.mode),
    ['lip', 'write', 'sign'],
  );
  assert.ok(modes.every((t) => t.side === chosen.side && t.take === chosen.take));
});

test('offline drill-down handles Chinese Harbor job names and never fetches missing URLs', async () => {
  const path = '/api/runs/Example experiment-1';
  const data = {
    json: { [path]: { id: 'Example experiment-1' } },
    media: { '/media/a': 'data:video/mp4;base64,AAA' },
  };
  globalThis.document = {
    getElementById: (id) => (id === 'm2m-archive' ? { textContent: JSON.stringify(data) } : null),
  };
  try {
    const source = await import('../m2m/webui/source.js?fixture');
    assert.equal(source.offline, true);
    assert.deepEqual(await source.load(encodeURI(path) + '?refresh'), data.json[path]);
    await assert.rejects(source.load('/api/runs/other'), /Missing data/);
    assert.equal(source.media('/media/a'), data.media['/media/a']);
  } finally {
    delete globalThis.document;
  }
});

test('same-number comparisons never cross into the writing set with the same pair ID', () => {
  const digits = fixture('tasks-digits');
  const chosen = digits.find((t) => t.side === 'A' && t.mode === 'sign' && t.pair === 'n01');
  assert.ok(standard.some((t) => t.pair === chosen.pair));
  const tabs = relatedVideos(chosen, [...all, ...digits]);
  assert.deepEqual(
    tabs.pair.map((t) => t.side),
    ['A', 'B'],
  );
  assert.deepEqual(
    tabs.modes.map((t) => t.mode),
    ['lip', 'write', 'sign'],
  );
  assert.ok(tabs.modes.every((t) => t.suite === chosen.suite && t.text === chosen.text));
  assert.ok(!tabs.versions && !tabs.takes);
  const spoken = fixture('tasks-lip', 'test');
  const first = spoken[0];
  const views = relatedVideos(first, [...spoken, ...digits]);
  assert.deepEqual(
    views.takes.map((t) => t.take),
    [1, 2],
  );
  assert.ok(views.takes.every((t) => t.text === first.text && t.side === first.side && t.mode === 'lip'));
  assert.ok(views.pair.every((t) => t.take === first.take));
  assert.ok(!views.modes);
});

test('joint review shows three independently scored trials and withholds incomplete groups', async () => {
  const { triadsOf } = await import('../m2m/webui/inspect.js');
  const rows = fixture('tasks-digits', 'test').map((item) => ({
    item,
    status: item.mode === 'write' ? 'miss' : 'pass',
  }));
  const results = triadsOf(rows);
  assert.equal(results.length, 24);
  for (const r of results) {
    assert.equal(r.passed, 2);
    assert.equal(r.done, true);
    assert.deepEqual(
      r.entries.map((e) => e.item.mode),
      ['lip', 'write', 'sign'],
    );
    assert.ok(r.entries.every((e) => e.item.pair === r.item.pair && e.item.side === r.item.side));
  }
  assert.equal(triadsOf(rows.slice(1)).filter((r) => !r.done).length, 1);
  assert.equal(
    triadsOf(rows.map((r, i) => (i ? r : { ...r, status: 'error' }))).filter((r) => !r.done).length,
    1,
  );
  assert.equal(triadsOf([...rows, ...rows.map((r) => ({ ...r, item: { ...r.item, take: 2 } }))]).length, 48);
  assert.equal(triadsOf(standard.map((item) => ({ item, status: 'pass' }))).length, 0);
});

test('scene labels, credits and temporal alignment reflect the actual input', async () => {
  globalThis.document = { getElementById: () => null };
  try {
    const { canTranscribe, stimulus, modeLabel, familiesIn, creditsPanel } =
      await import('../m2m/webui/scenes.js');
    const { hasTrace } = await import('../m2m/webui/player.js');
    const { clipPosition } = await import('../m2m/webui/sync.js');
    const d = fixture('tasks-digits');
    assert.equal(stimulus(d.find((t) => t.stimulus === 'sequence')), 'Concatenated recordings');
    assert.equal(d.filter(hasTrace).length, 8);
    const sign = { ...fixture('tasks-sign')[0], title: 'Taiwan Sign Language', note: 'Term explanation' };
    assert.equal(modeLabel(sign), 'Taiwan Sign Language');
    assert.equal(modeLabel(fixture('tasks-grid')[0]), 'English lip reading');
    assert.equal(canTranscribe('gesture'), false);
    assert.equal(canTranscribe('sign'), false);
    assert.equal(canTranscribe('all'), true);
    const cards = ['tasks', 'tasks-gesture', 'tasks-sign', 'tasks-grid', 'tasks-digits', 'tasks-lip'].map(
      (family) => ({ ...fixture(family)[0], family }),
    );
    assert.deepEqual(
      familiesIn({ suites: cards }).map(([s]) => s.family),
      ['tasks-digits', 'tasks-lip', 'tasks-sign', 'tasks-gesture', 'tasks-grid', 'tasks'],
    );
    const quote = { accepted: ['鼓掌'], references: [{ title: 'Source title', link: 'https://example.org' }] };
    const ui = { text: (s) => s, icon: () => '' };
    assert.doesNotMatch(creditsPanel(sign, sign, quote, true, ui), /鼓掌|Source title|example\.org/);
    assert.match(creditsPanel(sign, sign, quote, false, ui), /Source title/);
    assert.equal(clipPosition(2, 1, 4, true), 0.5);
    assert.equal(clipPosition(2, 1, 4, false), 1);
    assert.equal(clipPosition(0.25, 1, 4, false), 0.25);
    assert.equal(clipPosition(5, 1, 4, true), 1);
  } finally {
    delete globalThis.document;
  }
});

test('hand sign comparisons preserve signer and angle within one split', async () => {
  const { inGroup, viewsOf } = await import('../m2m/webui/inspect.js');
  for (const [family, count] of [
    ['tasks-csl', 30],
    ['tasks-csl-sparse', 72],
  ]) {
    const testItems = fixture(family, 'test');
    const devItems = fixture(family, 'dev').map((t) => ({ ...t, suite: family + '-dev' }));
    const first = testItems[0],
      all = [...testItems, ...devItems];
    const options = relatedVideos(first, all);
    assert.deepEqual(
      options.takes.map((t) => t.view),
      ['front', 'left'],
    );
    assert.ok(options.takes.every((t) => t.signer === first.signer && t.text === first.text));
    assert.deepEqual(
      options.signers.map((t) => t.signer),
      ['01', '02', '03'],
    );
    assert.ok(options.signers.every((t) => t.view === first.view && t.text === first.text));
    assert.ok(options.pair.every((t) => t.view === first.view && t.signer === first.signer));
    assert.ok(!relatedVideos(devItems[0], all).signers);
    assert.equal(testItems.filter((t) => inGroup(t, 'by_view/left')).length, count);
    assert.equal(testItems.filter((t) => inGroup(t, 'by_signer/01')).length, (count * 2) / 3);
    const outcomes = testItems.map((item) => ({ item, status: item.view === 'left' ? 'pass' : 'miss' }));
    const joined = viewsOf(outcomes);
    assert.equal(joined.length, count);
    assert.ok(joined.every((g) => g.passed === 1 && g.done && g.entries[0].item.view === 'front'));
    assert.equal(viewsOf(outcomes.slice(1)).filter((g) => !g.done).length, 1);
    assert.equal(
      viewsOf(outcomes.map((r, i) => (i ? r : { ...r, status: 'error' }))).filter((r) => !r.done).length,
      1,
    );
  }
});

test('the same word links to exactly one utterance, stroke sequence and sign', async () => {
  const { triadsOf } = await import('../m2m/webui/inspect.js');
  const { modeLabel, stimulus, viewLabel, recordingLabel, hasViews } = await import('../m2m/webui/scenes.js');
  const words = fixture('tasks-words', 'test'),
    csl = fixture('tasks-csl-sparse');
  const t = words.find((x) => x.mode === 'sign');
  assert.equal(modeLabel(t), 'Chinese National Sign Language');
  assert.equal(stimulus(t), 'Sampled frames');
  assert.equal(hasViews(t), false);
  assert.equal(hasViews(csl[0]), true);
  assert.ok(recordingLabel(csl[0]).includes('Signer 04'));
  assert.equal(viewLabel('left'), 'Left');
  assert.equal(relatedVideos(t, [...words, ...csl]).modes.length, 3);
  assert.equal(triadsOf(words.map((item) => ({ item, status: 'pass' }))).length, 12);
});

test('quick practice stays within the same split, mode, take and signer and never includes private video', async () => {
  globalThis.document = { getElementById: () => null };
  try {
    const { practicePairs, drawPractice } = await import('../m2m/webui/practice.js');
    const families = ['tasks', 'tasks-words', 'tasks-csl-sparse', 'tasks-lip', 'private'];
    const suites = families.map((id) => ({ id, family: id, source: id === 'private' ? 'human' : 'public' }));
    const tasks = [
      ...families.slice(0, -1).flatMap((f) => fixture(f)),
      ...fixture('tasks-lip').map((t) => ({ ...t, suite: 'private' })),
    ];
    const pairs = practicePairs({ suites, tasks });
    assert.equal(pairs.length, (tasks.length - 16) / 2);
    assert.ok(!pairs.some((p) => p.s.family === 'private'));
    for (const {
      tasks: [a, b],
    } of pairs) {
      for (const field of ['pair', 'take', 'mode', 'suite', 'signer', 'view'])
        assert.equal(a[field], b[field]);
      assert.notEqual(a.side, b.side);
    }
    const seen = new Set();
    const n = pairs.filter((p) => p.s.family === 'tasks-csl-sparse').length;
    for (let i = 0; i < n; i++) {
      const { s, task, options } = drawPractice(pairs, 'tasks-csl-sparse', seen, () => 0.99);
      assert.equal(s.family, 'tasks-csl-sparse');
      assert.ok(options.includes(task));
      assert.equal(seen.size, i + 1);
    }
    drawPractice(pairs, 'tasks-csl-sparse', seen);
    assert.equal(seen.size, 1);
    assert.equal(drawPractice(pairs, 'private', seen), null);
  } finally {
    delete globalThis.document;
  }
});

test('scene overview ranks per family and track, preserves ties and exports only complete results', async () => {
  globalThis.document = { getElementById: () => null };
  try {
    const { performanceTable, scoreCount, csvBody } = await import('../m2m/webui/matrix.js');
    const suites = ['tasks-csl', 'tasks-syllables', 'tasks-words', 'tasks-sign'].flatMap((family) =>
      ['dev', 'test'].map((split) => ({
        ...fixture(family, split)[0],
        family,
        split,
        id: family + '/' + split,
      })),
    );
    const rank = (id, family, track, accuracy, split = 'test') => ({
      id,
      suite: family + '/' + split,
      track,
      eligible: true,
      report: {
        overall: { n: 24, valid: 23, pair: { accuracy, n: 12 }, accuracy, target_accuracy: accuracy },
      },
    });
    const runs = [
      rank('t1', 'tasks-csl', 'supervised', 0.5),
      rank('t2', 'tasks-csl', 'supervised', 0.5),
      rank('t3', 'tasks-csl', 'supervised', 0.25),
      rank('t4', 'tasks-csl', 'native', 0.25),
      rank('+not-a-formula', 'tasks-syllables', 'supervised', 0.25),
      rank('t5', 'tasks-words', 'native', 1, 'dev'),
      { ...rank('oracle', 'tasks-csl', 'control', 1), eligible: false },
      { ...rank('partial', 'tasks-csl', 'native', 1), eligible: false },
    ];
    const data = { suites, runs };
    const result = performanceTable(data, 'test', 'pair');
    assert.equal(result.count, 5);
    assert.deepEqual(
      result.groups.find((g) => g.s.family === 'tasks-csl').rows.map((r) => [r.run.id, r.rank]),
      [
        ['t4', 1],
        ['t1', 1],
        ['t2', 1],
        ['t3', 3],
      ],
    );
    assert.deepEqual(result.tracks, ['native', 'agent', 'supervised']);
    assert.equal(performanceTable(data, 'dev', 'pair').count, 1);
    const eligible = (metric) => performanceTable(data, 'test', metric).groups.map(({ s }) => s.family);
    assert.deepEqual(eligible('three_way'), ['tasks-words']);
    assert.deepEqual(eligible('two_view'), ['tasks-csl']);
    assert.deepEqual(eligible('cer'), ['tasks-words', 'tasks-syllables']);
    const out = csvBody(result.groups, 'pair');
    assert.equal(out.split('\r\n').length, 6);
    assert.doesNotMatch(out, /oracle|partial|t5/);
    assert.match(out, /"'\+not-a-formula"/);
    assert.equal(scoreCount(runs[0].report.overall, 'pair'), '6 / 12 pairs');
    assert.equal(scoreCount(runs[0].report.overall, 'accuracy'), '12 / 24 tasks');
    assert.equal(scoreCount({ three_way: { n: 8, accuracy: 0.25 } }, 'three_way'), '2 / 8 groups');
    assert.equal(scoreCount({ two_view: { n: 6, accuracy: 0 } }, 'two_view'), '0 / 6 groups');
  } finally {
    delete globalThis.document;
  }
});

test('synchronized playback uses each clip’s own fps and the most detailed time grid', async () => {
  globalThis.document = { getElementById: () => null };
  try {
    const { durationGap, stepGrid, stepPosition, clipPosition } = await import('../m2m/webui/sync.js');
    const films = [
      { frames: 96, fps: 25 },
      { frames: 192, fps: 50 },
    ];
    assert.equal(durationGap(...films), 0);
    assert.equal(durationGap({ frames: 85, fps: 25 }, { frames: 120, fps: 50 }), 1);
    assert.equal(durationGap(films[0], {}), null);
    for (const relative of [true, false]) {
      const grid = stepGrid(films, 3.84, relative);
      assert.equal(grid.steps, 192);
      assert.equal(grid.rate, 50);
      assert.equal(grid.together, false);
      const full = stepPosition(0, 1, grid);
      assert.equal(Math.floor(full * 50), 1);
      assert.equal(Math.floor(full * 25), 0);
      assert.equal(Math.floor(stepPosition(3.84, -1, grid) * 50), 190);
      assert.deepEqual(grid, stepGrid([...films].reverse(), 3.84, relative));
    }
    const triad = [
      { frames: 17, fps: 2.5 },
      { frames: 34, fps: 30 },
      { frames: 147, fps: 30 },
    ];
    const grid = stepGrid(triad, 6.8, true);
    assert.equal(grid.steps, 147);
    assert.equal(stepGrid(triad, 6.8, false).steps, 204);
    for (const video of triad) {
      let t = 0;
      const viewed = new Set();
      for (let i = 0; i < grid.steps; i++) {
        const time = clipPosition(t, video.frames / video.fps, 6.8, true);
        viewed.add(Math.floor(time * video.fps + 0.0001));
        t = stepPosition(t, 1, grid);
      }
      assert.equal(viewed.size, video.frames);
    }
    assert.equal(stepGrid([{}], 5, true), null);
    assert.equal(stepPosition(0, 1, null), 0.1);
  } finally {
    delete globalThis.document;
  }
});

test('pair filters keep the two members together, including the counterpart with a correct answer', async () => {
  const { selectTrials, trialHash } = await import('../m2m/webui/inspect.js');
  const rows = [
    ...['A', 'B'].map((side) => ({
      item: { name: 'g' + side },
      status: side === 'B' ? 'pass' : 'miss',
      trial: { contrast: { outcome: 'b_only', pattern: 'same' } },
    })),
    { item: { name: 'x' }, trial: { contrast: { outcome: 'invalid', pattern: null } } },
  ];
  assert.equal(selectTrials(rows, 'gA', 'pair/b_only').items.length, 2);
  assert.equal(selectTrials(rows, 'gB', 'pattern/same').entry.item.name, 'gB');
  assert.equal(selectTrials(rows, 'gA', 'pattern/swapped').items.length, 0);
  assert.equal(selectTrials(rows, 'gA', 'pair/invalid').items.length, 1);
  assert.match(trialHash('#/runs/example/gB', 'pattern/same', ''), /filter=pattern%2Fsame/);
});

test('reference groups expose distinct normalized mistakes without counting absent and malformed answers', () => {
  const rows = ['Library', 'Gymnasium', 'Library', null, undefined, 'Today'].map((answer, i) => ({
    item: { target: 'Meaning', facts: { 'Meaning': 'Today' }, name: String(i) },
    status: answer === undefined ? 'invalid' : i === 5 ? 'pass' : 'miss',
    trial: {
      metrics: { valid: Number(answer !== undefined), target_hit: Number(i === 5) },
      facts: answer ? { 'Meaning': answer } : {},
      diagnostic: { fields: { 'Meaning': i === 5 ? 'match' : answer ? 'wrong' : 'missing' } },
    },
  }));
  const other = {
    item: { target: 'Meaning', facts: { 'Meaning': 'Yesterday' }, name: 'other' },
    trial: { metrics: { valid: 1, target_hit: 1 }, facts: { 'Meaning': 'Yesterday' } },
  };
  const all = rows.concat(other);
  const grouped = targetGroups(all);
  assert.equal(grouped.field, 'Meaning');
  assert.equal(grouped.rows.length, 2);
  assert.deepEqual(grouped.rows[0], {
    value: 'Today',
    total: 6,
    match: 1,
    missing: 1,
    invalid: 1,
    wrong: 3,
    errors: [
      ['Library', 2],
      ['Gymnasium', 1],
    ],
  });
  assert.equal(selectTrials(all, 'other', 'field/Meaning/wrong', 'by_target/Today').items.length, 3);
  assert.equal(selectTrials(all, 'other', 'invalid', 'by_target/Today').items.length, 1);
  assert.equal(inGroup(other.item, 'by_target/Today'), false);
  assert.equal(inGroup({ target: 'Number', facts: { 'Number': '01/2' } }, 'by_target/01/2'), true);
  assert.equal(targetGroups(rows.concat({ item: { target: 'Quantity', facts: { 'Quantity': 1 } } })), null);
  assert.equal(targetGroups([{ item: other.item }]), null);
  assert.equal(targetGroups([]), null);
});

test('reported answers retain hits and misses and allow drill-down from a single reference', () => {
  const entries = ['magic', 'Li', 'will', 'magic', 'Li', 'will'].map((target, index) => ({
    item: { name: 'u' + index, target: 'Meaning', facts: { 'Meaning': target } },
    trial: {
      metrics: { valid: index !== 3, target_hit: index === 0 },
      facts: index === 4 ? {} : { 'Meaning': index === 5 ? 'a/b&c?' : 'magic' },
    },
  }));
  const { predictions } = targetGroups(entries);
  assert.deepEqual(predictions, [
    { value: 'magic', total: 3, match: 1 },
    { value: 'a/b&c?', total: 1, match: 0 },
  ]);
  assert.equal(selectTrials(entries, '', 'answer/magic').items.length, 3);
  const result = selectTrials(entries, 'u0', 'answer/magic', 'by_target/will');
  assert.deepEqual(result.items, [entries[2]]);
  assert.equal(result.entry, entries[2]);
  assert.equal(selectTrials(entries, '', 'answer/null').items.length, 0);
  const url = trialHash('#/runs/unit/u5', 'answer/a/b&c?', 'by_target/will');
  const params = new URLSearchParams(url.slice(url.indexOf('?')));
  assert.deepEqual(selectTrials(entries, '', params.get('filter'), params.get('scope')).items, [entries[5]]);
});

test('the nine new families each have one consistently defined primary field', () => {
  for (const family of [
    'gesture',
    'words',
    'digits',
    'csl',
    'csl-sparse',
    'lip',
    'syllables',
    'grid',
    'sign',
  ]) {
    for (const split of ['dev', 'test']) {
      const tasks = fixture('tasks-' + family, split);
      const groups = targetGroups(
        tasks.map((item) => ({ item, trial: { metrics: { valid: 1, target_hit: 1 }, facts: item.facts } })),
      );
      assert.ok(groups, family);
      for (const group of groups.rows)
        assert.equal(group.match, tasks.filter((t) => inGroup(t, 'by_target/' + group.value)).length);
    }
  }
});

test('observed output limit uses the recorded budget independently of format validity', () => {
  const record = { trial: { metadata: { inference: { max_tokens: 256 } }, output_tokens: 256 } };
  assert.ok(matchesOutcome(record, 'output-limit'));
  assert.ok(matchesOutcome({ ...record, status: 'pass' }, 'output-limit'));
  assert.ok(!matchesOutcome({ trial: { ...record.trial, output_tokens: 255 } }, 'output-limit'));
  assert.ok(!matchesOutcome({ trial: { output_tokens: 256 } }, 'output-limit'));
  assert.ok(
    !matchesOutcome(
      { trial: { metadata: { inference: { max_tokens: 0 } }, output_tokens: 0 } },
      'output-limit',
    ),
  );
  assert.ok(!matchesOutcome({ status: 'pending' }, 'output-limit'));
});

test('exact paired McNemar p-value and kinematic rendering ordering are consistent', () => {
  assert.equal(mcnemarP(0, 0), 1);
  assert.equal(mcnemarP(0, 6), 2 * 0.5 ** 6);
  assert.equal(mcnemarP(3, 3), 1);
  assert.equal(mcnemarP(2, 6), 0.2890625);
  assert.equal(mcnemarP(6, 2, 6), 0.289062);
  assert.equal(mcnemarP(0, 8, 6), 0.007812);
  assert.equal(mcnemarP(0, 30, 6), 0);
  assert.equal(mcnemarP(280, 280, 6), 1);
  const kinematic = standard.map((t) => ({ ...t, suite: 'tasks-kinematic', profile: 'kinematic-v1' }));
  const controlled = standard.map((t) => ({
    ...t, suite: 'kinematic-matched', profile: 'kinematic-matched-v1',
  }));
  const versions = relatedVideos(standard[0], [...controlled, ...kinematic, ...matched, ...standard]);
  assert.deepEqual(
    versions.versions.map((t) => t.suite),
    ['tasks', 'tasks-controlled', 'tasks-kinematic', 'kinematic-matched'],
  );
});

import { crossedMarkup } from '../m2m/webui/inspect.js';

test('crossed results distinguish a zero ceiling and uninformative permutations', () => {
  const run = {
    content_interval: { estimate: 0, ci_95: [0, 0], clusters: 6 },
    crossed: {
      mode_order: ['lip'],
      alignment: { lip: { expected: 0, p_two_sided: null, status: 'constant_null' } },
      by_mode: { lip: { valid: 0, n: 12, exact: 0, pairs: 6, exact_pairs: 0 } },
      three_way: { n: 12, exact: 0, valid: 0, ceiling: 0 },
      six_of_six: { n: 6, exact: 0 },
      permutations_per_mode: 2,
    },
  };
  const markup = crossedMarkup(run, { lip: 'Lip reading' }, String);
  assert.match(markup, /at most 0/);
  assert.match(markup, /Reordered results are constant/);
  assert.match(markup, /collapses to a point/);
  assert.doesNotMatch(markup, /p = null|undefined/);
  assert.equal(crossedMarkup({}, {}, String), '');
  assert.doesNotMatch(markup, /After changing participants/);
  const hits = { n: 8, first: 6, second: 6, both: 5, first_only: 1, second_only: 1, neither: 1 };
  run.crossed.content_pairs = 8;
  run.crossed.paired_takes = {
    by_mode: { lip: { messages: hits, pairs: hits } }, three_way: hits, all_cells: hits,
  };
  const repeated = crossedMarkup(run, { lip: 'Lip reading' }, String);
  assert.match(repeated, /Same number across participants/);
  assert.match(repeated, /A\/B across all three<\/th><td>6 \/ 8<\/td><td>6 \/ 8<\/td>\s*<td>5 \/ 8/);
  assert.doesNotMatch(repeated, /undefined|null/);
});

test('transfer replays every actor combination against the original class scores', async () => {
  globalThis.document = { getElementById: () => null };
  try {
    const { transferCases, transferSelection } = await import('../m2m/webui/transfer.js');
    const root = new URL('../', import.meta.url);
    const read = (path) => readFileSync(new URL(path, root), 'utf8').trim();
    const rows = (path) => read(path).split('\n').map((s) => JSON.parse(s));
    const report = JSON.parse(read('reports/replication.json'));
    const [header, ...scores] = rows('reports/replication-scores.jsonl');
    const cases = rows('data/replication/index.jsonl');
    const clips = cases.map((item, i) => {
      assert.equal(item.sha256, scores[i].sha256);
      const values = scores[i].scores.specialized;
      const vocab = header.primary.vocabulary;
      const answers = (paired) => {
        const eligible = vocab.filter((word) => !paired || cases.some(
          (c) => c.pair === item.pair && c.text === word
        ));
        const best = Math.max(...eligible.map((word) => values[vocab.indexOf(word)]));
        const winners = eligible.filter((word) => values[vocab.indexOf(word)] === best);
        return winners.length === 1 ? winners[0] : null;
      };
      return { ...item, answers: { specialized: { full: answers(false), options: answers(true) } } };
    });
    const data = { clips, groups: report };
    assert.equal(transferCases(clips, 'initial').length, 0);
    for (const group of ['balanced', 'sensitivity']) {
      assert.equal(transferCases(clips, group).length, report[group].test);
      for (const scope of ['full', 'options']) {
        const method = report[group].results[scope].specialized;
        let total = 0;
        for (const { actors, three, six } of method.combinations) {
          const params = new URLSearchParams({ group, scope, pair: 'w03', ...actors });
          const selected = transferSelection(data, params);
          assert.equal(selected.three, three);
          assert.equal(selected.six, six);
          assert.equal(selected.state.pair === 'w03', group === 'balanced');
          assert.equal(selected.items.length, 6);
          assert.deepEqual(selected.items.map((v) => v.actor), [...Array(2).fill(
            [actors.lip, actors.write, actors.sign]
          )].flat());
          total += selected.three;
        }
        assert.equal(total, method.three.exact);
      }
    }
    const params = new URLSearchParams('group=unknown&lip=Fwml&method=__proto__&scope=bad');
    const { state, items } = transferSelection(data, params);
    assert.equal(state.method, 'specialized');
    assert.equal(state.group, 'balanced');
    assert.notEqual(state.lip, 'Fwml');
    const missing = clips.filter((c) => c !== items[0]);
    assert.throws(() => transferSelection({ ...data, clips: missing }, new URLSearchParams(state)), /Incomplete group/);
    assert.throws(() => transferSelection({ ...data, clips: [...missing, items[1]] }, new URLSearchParams(state)), /Incomplete group/);
  } finally {
    delete globalThis.document;
  }
});

test('a change of view must join the same actor, word and side by media hash', async () => {
  globalThis.document = { getElementById: () => null };
  try {
    const { transferSelection } = await import('../m2m/webui/transfer.js');
    const answers = { mixed: { full: '猫' } };
    const clips = ['A', 'B'].flatMap((side) =>
      ['lip', 'write', 'sign'].flatMap((mode) => {
        const value = {
          actor: mode, side, pair: 'w01', text: side === 'A' ? '猫' : '鸟', mode, answers,
        };
        const original = side + mode;
        return [
          { ...value, split: 'replication', sha256: original },
          { ...value, split: 'conditions', sha256: 'new-' + original, original },
        ];
      })
    );
    const data = { clips: clips.reverse(), groups: { conditions: { results: { full: { mixed: {} } } } } };
    const params = new URLSearchParams('group=conditions&view=B&method=mixed');
    const selected = transferSelection(data, params);
    assert.deepEqual(selected.items.map((r) => r.sha256),
      ['Blip', 'Bwrite', 'Bsign', 'new-Blip', 'new-Bwrite', 'new-Bsign']);
    assert.equal(selected.three, 1);
    assert.equal(selected.six, 0);
    selected.items[3].original = 'Alip';
    assert.throws(() => transferSelection(data, params), /Unmatched observation/);
  } finally {
    delete globalThis.document;
  }
});

async function studyModule(name) {
  globalThis.document = { getElementById: () => null };
  try {
    return await import('../m2m/webui/' + name + '.js');
  } finally {
    delete globalThis.document;
  }
}

test('word review joins only the held-out subject, both conditions and one assignment', async () => {
  const { wordSelection, classify } = await studyModule('newwords');
  assert.equal(classify(['甲', '乙'], [null, null]), 'No match');
  assert.equal(classify(['甲', '乙'], [0, 0]), 'Tie');
  assert.equal(classify(['甲', '乙'], [null, -1]), '乙');
  const read = (path) => readFileSync(new URL('../' + path, import.meta.url), 'utf8');
  const rows = (p) => read(p).trim().split('\n').map((s) => JSON.parse(s));
  const data = {
    report: JSON.parse(read('reports/newwords.json')),
    clips: rows('data/newwords/index.jsonl').reverse(),
    folds: rows('reports/newwords-scores.jsonl').slice(1),
  };
  const params = new URLSearchParams('study=primary&mode=lip&method=balanced&fold=5&actor=Mpc&word=我');
  const a = wordSelection(data, params);
  assert.equal(a.current.held_out, 'Mpc');
  assert.equal(a.current.training_clips, 40);
  assert.equal(Object.keys(a.assignments).length, 6);
  assert.deepEqual(a.items.map((r) => [r.text, r.actor, r.altered]), [['我', 'Mpc', false], ['我', 'Mpc', true]]);
  assert.equal(a.byWord.length, 10);
  assert.ok(!a.current.changed_actors.includes('Mpc'));
  const b = wordSelection(data, new URLSearchParams('study=drop_word&actor=Fwml&word=饿&fold=-1&method=balanced'));
  assert.equal(b.state.actor, 'Fwml');
  assert.equal(b.state.fold, '0');
  assert.equal(b.byWord.length, 9);
  assert.ok(!b.byWord.some((r) => r.w === '饿'));
  assert.equal(Object.keys(b.assignments).length, 20);
  assert.throws(() => wordSelection({ ...data, clips: data.clips.filter((v) => v.sha256 !== a.items[1].sha256) }, params), /held-out/);
  a.current.trials.pop();
  assert.throws(() => wordSelection(data, params), /Incomplete condition pair/);
});

test('the new group has disjoint test actors, the full label set and the original training fit', async () => {
  const { wordSelection } = await studyModule('newwords');
  const read = (p) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
  const rows = (p) => read(p).trim().split('\n').map((s) => JSON.parse(s));
  const data = {
    report: JSON.parse(read('reports/newwords.json')),
    holdout: {
      report: JSON.parse(read('reports/holdout.json')),
      clips: rows('data/holdout/index.jsonl'),
      folds: rows('reports/holdout-scores.jsonl').slice(1),
      joint: JSON.parse(read('reports/holdout-overlap.json')),
    },
  };
  const params = new URLSearchParams('phase=holdout&mode=lip&actor=Fdx&omitted=Mpc&method=balanced&word=撸&fold=4');
  const selected = wordSelection(data, params);
  assert.equal(selected.byWord.length, 5);
  assert.equal(selected.current.held_out, 'Mpc');
  assert.equal(selected.training.length, 4);
  assert.ok(selected.training.every((p) => p !== 'Mpc' && p !== 'Fdx'));
  assert.ok(selected.items.every((c) => c.actor === 'Fdx' && c.text === '撸' && c.scores.length === 10));
  assert.equal(selected.overlap.methods['balanced-balanced'].single.n, 80);
  params.set('mode', 'sign');
  params.set('actor', '03');
  params.set('omitted', '09');
  params.set('study', 'drop_word');
  params.set('scope', 'all');
  const extra = wordSelection(data, params);
  assert.equal(extra.byWord.length, 8);
  assert.equal(extra.training.length, 5);
  assert.equal(extra.overlap, undefined);
  assert.ok(extra.items.every((c) => c.actor === '03' && c.text === '撸' && c.scores.length === 9));
  assert.equal(Object.keys(extra.assignments).length, 20);
});

test('the matched viewer keeps forced prefix probes separate from independent predictions', async () => {
  const { matchedSelection } = await studyModule('matched');
  const opts = { family: 'digits', mode: 'sign', pair: 'd03' };
  const response = (text) => ({ raw: JSON.stringify({ text }) });
  const clips = Object.fromEntries(['B', 'A'].map((side) => {
    const text = side === 'A' ? '零七' : '零三';
    return [side, { ...opts, side, text, calls: { ordered: { gemma: { free: response('零七'), probe: response(text) } } } }];
  }));
  const probes = { gemma: { ordered: [{ ...opts, result: 'right' }] } };
  const entry = { clips, probes, alphabet: { digits: ['零', '三', '七'] } };
  const data = { details: { test: entry }, report: { test: {} } };
  const params = new URLSearchParams('split=dev&model=gemma&family=digits&mode=sign&pair=invalid&input=oops');
  const item = matchedSelection(data, params);
  assert.deepEqual(item.state, { ...opts, model: 'gemma', split: 'test', input: 'ordered' });
  assert.equal(item.exact, 1);
  assert.equal(item.evidence.result, 'right');
  assert.deepEqual(item.items.map((c) => c.side), ['A', 'B']);
  probes.gemma.ordered[0].family = 'words';
  assert.throws(() => matchedSelection(data, params), /Missing paired evidence/);
  delete clips.B;
  assert.throws(() => matchedSelection(data, params), /Missing paired inputs/);
});

test('sample atlas retains repeated frames while preventing substitutions', async () => {
  const { atlasPositions } = await studyModule('matched');
  const indices = Array.from({ length: 16 }, (_, i) => Math.floor(i / 2));
  const call = (order) => ({ qwen: { free: { indices: order } } });
  const clip = { calls: { ordered: call(indices), shuffled: call(indices.toReversed()) } };
  const expected = indices.toReversed().map((n) => ({ tile: n * 2, frame: n + 1 }));
  assert.deepEqual(atlasPositions(clip, 'shuffled'), expected);
  clip.calls.shuffled.qwen.free.indices[0] = 0;
  assert.throws(() => atlasPositions(clip, 'shuffled'), /Unequal frame/);
});
