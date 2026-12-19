const flags = {
  low_motion:'Low motion amplitude', dark_or_bright:'Over or underexposed frames', matching_preview:'Same grayscale preview',
  abrupt_change:'Sudden frame change', local_jump:'Adjacent frame changes are more pronounced than in nearby periods', long_gap:'Long frame interval',
};
function showMoments(holder, movie, list) {
  holder.replaceChildren();
  holder.hidden = !list.length;
  movie.onloadedmetadata = null;
  if (!list.length) return;
  const pick = document.createElement('select');
  pick.setAttribute('aria-label','Time between frames');
  for (const m of list) {
    const names = m.flags.map((f) => flags[f]).join('、');
    pick.add(new Option((m.at_us / 1e6).toFixed(3)+' Sec · item '+m.frame+' frames · '+names));
  }
  holder.append(pick);
  const row = document.createElement('div');
  row.className = 'actions compact';
  holder.append(row);
  const current = () => list[pick.selectedIndex];
  const seek = (key) => {
    movie.pause();
    movie.currentTime = current()[key] / 1e6;
  };
  pick.onchange = () => seek('after_us');
  for (const [label,key] of [['Previous frame','before_us'],['Changed frame','after_us'],['Previously 0.5s playback','play']]) {
    const b = document.createElement('button');
    b.textContent = label;
    b.onclick = () => {
      if (key === 'play') {
        movie.currentTime = Math.max(0, current().at_us / 1e6 - 0.5);
        movie.play().catch(() => movie.pause());
      } else seek(key);
    };
    row.append(b);
  }
  const enable = () => {
    for (const el of [pick, ...row.children]) el.disabled = movie.readyState < 1;
  };
  movie.onloadedmetadata = enable;
  enable();
}
