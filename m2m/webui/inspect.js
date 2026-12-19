// Keep deep links useful across page reloads and between live and offline views.
export function matchesTask(task, query, dimensionLabel) {
  const needle = query.trim().toLowerCase();
  // Short numeric queries such as "20" should match a fact, not a random video hash.
  if (needle.length >= 4 && task.name.toLowerCase().includes(needle)) return true;
  if (/[a-z-]/.test(needle) && (task.pair + '-' + task.side).toLowerCase().includes(needle)) return true;
  return [task.text, ...Object.values(task.facts), dimensionLabel].some((value) =>
    String(value).toLowerCase().includes(needle),
  );
}

export function trialHash(base, filter, scope) {
  const params = new URLSearchParams();
  if (filter) params.set('filter', filter);
  if (scope) params.set('scope', scope);
  return params.size ? base + '?' + params.toString() : base;
}

export function inGroup(item, scope) {
  if (!scope) return true;
  const [axis, value] = scope.split('/');
  if (axis === 'by_target') return scope === 'by_target/' + item.facts?.[item.target];
  if (axis === 'by_dimension') return item.dimension === value;
  if (axis === 'by_mode') return item.mode === value;
  if (axis === 'by_signer') return item.signer === value;
  if (axis === 'by_view') return item.view === value;
  if (axis === 'by_role') return item.mode + '-' + item.take === value;
  return false;
}

export function atOutputLimit(trial) {
  const cap = trial?.metadata?.inference?.max_tokens;
  return Number.isSafeInteger(cap) && cap > 0 && trial.output_tokens === cap;
}

// Trial facts have already passed through the verifier's normalization.
// Never infer a prediction from free text or a malformed submission.
function submittedTarget({ item, trial }) {
  const value = trial?.metrics?.valid ? trial.facts?.[item.target] : null;
  return value == null ? null : String(value);
}

export function matchesOutcome(row, filter) {
  if (!filter) return true;
  const { trial, status } = row;
  const diagnostic = trial?.diagnostic;
  if (filter.startsWith('answer/')) return submittedTarget(row) === filter.slice('answer/'.length);
  if (filter === 'loss') return ['invalid', 'miss', 'error', 'missing'].includes(status);
  if (filter === 'output-limit') return atOutputLimit(trial);
  if (filter === 'read') return Boolean(diagnostic?.text_match);
  if (filter === 'schema') return Boolean(diagnostic?.text_match) && status === 'invalid';
  if (filter === 'fact') return Boolean(diagnostic?.text_match) && status === 'miss';
  const [type, field, state] = filter.split('/');
  if (type === 'pair') return trial?.contrast?.outcome === field;
  if (type === 'pattern') return trial?.contrast?.pattern === field;
  if (type === 'field') return diagnostic?.fields?.[field] === state;
  if (type === 'format') return diagnostic?.failure === field;
  return status === filter;
}

export function selectTrials(rows, requested, filter = '', scope = '') {
  const items = rows.filter((r) => inGroup(r.item, scope) && matchesOutcome(r, filter));
  const entry = items.find((r) => r.item.name === requested) || items.find((r) => r.trial) || items[0];
  return { items, entry };
}

export function ordered(rows, metric, getValue) {
  const sign = metric === 'cer' ? 1 : -1;
  const sorted = [...rows].sort((left, right) => {
    const a = getValue(left, metric),
      b = getValue(right, metric);
    if (a == null || b == null) return Number(a == null) - Number(b == null);
    return sign * (a - b) || left.id.localeCompare(right.id);
  });
  let rank = 0,
    previous = null;
  return sorted.map((run, i) => {
    const value = getValue(run, metric);
    if (!i || value !== previous) rank = i + 1;
    previous = value;
    return { run, rank: value == null ? null : rank };
  });
}

// Join independent predictions by message, including the recording round.
// A missing mode in a partial Harbor job must never create a passing triad.
export function triadsOf(rows) {
  return joined(rows, ['lip', 'write', 'sign'], 'mode', (t) => (t.coverage === 'all' ? t.take : null));
}

export function viewsOf(rows) {
  return joined(rows, ['front', 'left'], 'view', (t) => (t.view ? t.signer : null));
}

function joined(rows, columns, field, group) {
  const grouped = new Map();
  for (const entry of rows) {
    const t = entry.item;
    const id = group(t);
    if (id == null) continue;
    const key = JSON.stringify([t.suite, t.pair, t.side, id]);
    if (!grouped.has(key)) grouped.set(key, { item: t, cells: new Map() });
    grouped.get(key).cells.set(t[field], entry);
  }
  return [...grouped.values()].map(({ item, cells }) => {
    const entries = columns.map((column) => cells.get(column));
    const passed = entries.filter((e) => e?.status === 'pass').length;
    const done = entries.every((e) => ['pass', 'miss', 'invalid'].includes(e?.status));
    return { item, entries, passed, done };
  });
}

// A single column has a consistent meaning only when all tasks test the same field.
// Keep missing values and format failures out of the list of predicted labels.
export function targetGroups(rows) {
  const field = rows[0]?.item.target;
  if (
    !field ||
    rows.some(({ item, trial }) => item.target !== field || item.facts?.[field] == null || !trial?.metrics)
  )
    return null;
  const groups = new Map();
  const predictions = new Map();
  for (const row of rows) {
    const { item, trial } = row;
    const answer = submittedTarget(row);
    if (answer !== null) {
      if (!predictions.has(answer)) predictions.set(answer, { value: answer, total: 0, match: 0 });
      const prediction = predictions.get(answer);
      prediction.total++;
      if (trial.metrics.target_hit) prediction.match++;
    }
    const value = String(item.facts[field]);
    if (!groups.has(value))
      groups.set(value, { value, total: 0, match: 0, missing: 0, invalid: 0, wrong: 0, errors: new Map() });
    const group = groups.get(value);
    group.total++;
    if (!trial.metrics.valid) group.invalid++;
    else if (trial.metrics.target_hit) group.match++;
    else if (answer === null) group.missing++;
    else {
      group.wrong++;
      group.errors.set(answer, (group.errors.get(answer) || 0) + 1);
    }
  }
  return {
    field,
    predictions: [...predictions.values()].sort((a, b) => b.total - a.total),
    rows: [...groups.values()].map((group) => ({
      ...group,
      errors: [...group.errors].sort((a, b) => b[1] - a[1]),
    })),
  };
}

// Counts refer to one finished run. Never mix different takes or repair invalid answers.
function pairedTakeTable(x, modes) {
  const r = x.paired_takes;
  if (!r) return '';
  const row = (label, s) => `<tr><th scope="row">${label}</th><td>${s.first} / ${s.n}</td><td>${s.second} / ${s.n}</td>
    <td>${s.both} / ${s.n}</td><td>${s.first_only}</td><td>${s.second_only}</td><td>${s.neither}</td></tr>`;
  const lines = x.mode_order.map(m => row(modes[m] + ' · Single track', r.by_mode[m].messages)
    + row(modes[m] + ' · A/B', r.by_mode[m].pairs)).join('');
  return `<h3>Same number across participants?</h3>
    <p>One lip-reading, one handwriting, and one sign language speaker per group. Intersection by same ID or same pair ID. A/B across all three correct: all 12 video segments of the same pair must be answered correctly.</p>
    <div class="table-scroll"><table><thead><tr><th>Evaluation</th><th>First group</th><th>Second group</th><th>Both groups correct</th><th>Only the first group</th><th>Only group 2</th><th>Both groups failed</th></tr></thead>
    <tbody>${lines}${row('Single track, three-way', r.three_way)}${row('A/B across all three', r.all_cells)}</tbody></table></div>`;
}

export function crossedMarkup(run, modes, pct) {
  const ci = run.content_interval;
  if (!ci) return '';
  const interval = ci.ci_95.map(pct).join(' – ');
  const note = ci.ci_95[0] === ci.ci_95[1] ? ' The bootstrap interval collapses to a point. This does not rule out uncertainty in the population.' : '';
  const links = ci.source_linkage;
  const caution = links ? `<p class="notice">${links.shared_recordings} Segment source pieces are reused with different facts. Linked by shared segments, ${links.fact_contrasts} Content composition ${links.components} A connected component. The above interval does not handle cross-pair reuse and cannot be used to assess overall accuracy..</p>` : '';
  const intro = `<p class="tiny">Pair accuracy ${pct(ci.estimate)} · by ${ci.clusters} Fact for clustering, 95% bootstrap interval ${interval}.Sample speaker, camera, and expression together from the same fact.${note}</p>` + caution;
  const x = run.crossed;
  if (!x) return intro;
  const t = x.three_way;
  const six = x.six_of_six;
  const lines = x.mode_order.map(m => {
    const a = x.alignment[m], b = x.by_mode[m];
    const test = a.status === 'informative' ? 'p = ' + a.p_two_sided
      : a.status === 'no_exchangeable_pairs' ? 'No exchangeable pairs in this stratum' : 'Reordered results are constant';
    return `<tr><th scope="row">${modes[m]}</th><td>${b.valid} / ${b.n}</td>
      <td>${b.exact} / ${b.n}</td><td>${b.exact_pairs} / ${b.pairs}</td>
      <td>${a.expected.toFixed(2)}</td><td>${test}</td></tr>`;
  }).join('');
  return intro + `<details class="target-report" open>
    <summary>Cross-modal accuracy <span>All three correct ${t.exact} / ${t.n} · All six correct ${six.exact} / ${six.n}</span></summary>
    <p>${x.paired_takes ? 'Two groups recorded the same ' + x.content_pairs + ' pairs. ' : ''}All three responses were valid for ${t.valid} of ${t.n} items. The least accurate modality limits the number of joint hits to at most ${t.ceiling}. A pair earns full credit only if all three modalities are correct for both A and B.</p>
    <div class="table-scroll"><table><thead><tr><th>Expression</th><th>Valid format</th><th>All facts correct</th><th>Both correct</th>
    <th>Expected joint hits</th><th>Two-sided test</th></tr></thead><tbody>${lines}</tbody></table></div>
    <p class="tiny">Shuffle one modality at a time within change type and digit length. Keep A and B together and in order. Each modality has ${x.permutations_per_mode} arrangements, including the original. A constant result cannot establish an alignment effect. These exploratory tests do not adjust for multiple comparisons.</p>
    ${pairedTakeTable(x, modes)}
  </details>`;
}
