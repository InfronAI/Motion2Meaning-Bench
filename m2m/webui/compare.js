// Match by semantic identity, never by directory order. A cross-rendering comparison
// is meaningful only for the same synthetic reference set, with identical labels.
const pairKey = (t) => JSON.stringify([t.pair, t.mode, t.take]);
const caseKey = (t) => JSON.stringify([t.pair, t.mode, t.take, t.side]);
const reference = (t) =>
  JSON.stringify([
    t.source,
    t.split,
    t.coverage,
    t.dimension,
    t.target,
    t.text,
    Object.entries(t.facts).sort(),
  ]);

// Integer binomial tails and ties to even, matching m2m.stats.mcnemar_exact.
export function mcnemarP(leftOnly, rightOnly, digits = 12) {
  const n = leftOnly + rightOnly;
  const k = Math.min(leftOnly, rightOnly);
  const ways = 1n << BigInt(n);
  let term = 1n, tail = 1n;
  for (let i = 1; i <= k; i++) {
    term = (term * BigInt(n - i + 1)) / BigInt(i);
    tail += term;
  }
  if (2n * tail >= ways) return 1;
  const scale = 10n ** BigInt(digits);
  const scaled = 2n * tail * scale;
  const whole = scaled / ways, twice = 2n * (scaled % ways);
  const up = twice > ways || (twice === ways && whole % 2n === 1n);
  return Number(up ? whole + 1n : whole) / Number(scale);
}

export function align(left, right, tasks) {
  if (!left?.eligible || !right?.eligible || left.id === right.id) return null;
  const first = tasks.filter((t) => t.suite === left.suite);
  const second = tasks.filter((t) => t.suite === right.suite);
  if (!first.length || first.length !== second.length) return null;
  if (left.suite !== right.suite && first[0].source !== 'synthetic') return null;
  const peers = new Map(second.map((t) => [caseKey(t), t]));
  const pairs = new Map();
  for (const task of first) {
    const peer = peers.get(caseKey(task));
    if (!peer || reference(peer) !== reference(task)) return null;
    const a = left.outcomes[task.name],
      b = right.outcomes[peer.name];
    if (!a || !b) return null;
    const key = pairKey(task);
    if (!pairs.has(key)) pairs.set(key, {});
    pairs.get(key)[task.side] = { task, peer, a, b };
  }
  const result = [];
  for (const { A, B } of pairs.values()) {
    if (!A || !B) return null;
    const l = A.a === 'pass' && B.a === 'pass',
      r = A.b === 'pass' && B.b === 'pass';
    result.push({
      A,
      B,
      group: l ? (r ? 'both' : 'left') : r ? 'right' : 'neither',
      changed: A.a !== A.b || B.a !== B.b,
    });
  }
  return result;
}

export function candidates(selected, runs, tasks) {
  return runs
    .filter((r) => align(selected, r, tasks))
    .sort((a, b) => {
      const priority = (r) =>
        r.suite === selected.suite
          ? r.track === selected.track
            ? 0
            : 2
          : r.agent === selected.agent && r.model === selected.model
            ? 1
            : 3;
      return priority(a) - priority(b) || a.id.localeCompare(b.id);
    });
}

// Only connect public renderings with exactly the same message and labels.
// Human videos can be compared across modes inside the very same collection.
export function relatedVideos(item, tasks) {
  const same = tasks.filter((t) => t.pair === item.pair && t.take === item.take);
  const pair = same
    .filter((t) => t.suite === item.suite && t.mode === item.mode)
    .sort((a, b) => a.side.localeCompare(b.side));
  const result = { pair };
  if (item.source === 'synthetic') {
    const rankOrder = { standard: 0, 'matched-v1': 1, 'kinematic-v1': 2, 'kinematic-matched-v1': 3 };
    const rank = (t) => rankOrder[t.profile || 'standard'] ?? 4;
    const versions = same
      .filter((t) => caseKey(t) === caseKey(item) && reference(item) === reference(t))
      .sort((a, b) => rank(a) - rank(b));
    if (versions.length > 1) result.versions = versions;
  } else {
    const order = ['lip', 'write', 'sign'];
    const modes = same
      .filter((t) => t.suite === item.suite && t.side === item.side)
      .sort((a, b) => order.indexOf(a.mode) - order.indexOf(b.mode));
    if (modes.length > 1) result.modes = modes;
    const takes = tasks
      .filter(
        (t) => t.suite === item.suite && t.mode === item.mode && t.pair === item.pair && t.side === item.side,
      )
      .sort((a, b) => a.take - b.take);
    if (takes.length > 1) result.takes = takes;
    if (item.view) {
      const signers = tasks
        .filter((t) => t.suite === item.suite && t.view === item.view && t.text === item.text)
        .sort((a, b) => a.signer.localeCompare(b.signer));
      if (signers.length > 1) result.signers = signers;
    }
  }
  return result;
}
