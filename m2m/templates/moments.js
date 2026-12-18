const flags = {
  low_motion:'运动幅度低', dark_or_bright:'有过暗或过亮画面', matching_preview:'本批有相同的灰度预览',
  abrupt_change:'画面突变', local_jump:'相邻画面变化明显快于附近时段', long_gap:'相邻帧间隔过长',
};
function showMoments(holder, movie, list) {
  holder.replaceChildren();
  holder.hidden = !list.length;
  movie.onloadedmetadata = null;
  if (!list.length) return;
  const pick = document.createElement('select');
  pick.setAttribute('aria-label','画面变化时间');
  for (const m of list) {
    const names = m.flags.map((f) => flags[f]).join('、');
    pick.add(new Option((m.at_us / 1e6).toFixed(3)+' 秒 · 第 '+m.frame+' 帧 · '+names));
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
  for (const [label,key] of [['前一帧','before_us'],['变化帧','after_us'],['从前 0.5 秒播放','play']]) {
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
