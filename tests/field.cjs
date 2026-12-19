// Browser checks run only against disposable studies. No real camera or private files.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const { join, resolve } = require('node:path');
const { pathToFileURL } = require('node:url');
const fs = require('node:fs');
const os = require('node:os');
const { execFileSync } = require('node:child_process');

const tmp = fs.mkdtempSync(join(os.tmpdir(), 'm2m-field-'));
const python = process.env.M2M_PYTHON || resolve('.venv/bin/python');
const run = (...args) => execFileSync(python, ['-m', 'm2m', ...args], {encoding:'utf8'});
const issues = [];

async function local(browser, pagePath, width=1180) {
  const page = await browser.newPage({offline:true,viewport:{width,height:860}});
  page.on('pageerror', e => issues.push(e.message));
  page.on('request', r => { if (!/^(file:|data:|blob:)/.test(r.url())) issues.push(r.url()); });
  await page.goto(pathToFileURL(pagePath).href);
  return page;
}
async function screenshot(page,name){
  if(process.env.M2M_SCREENS) await page.screenshot({path:join(process.env.M2M_SCREENS,name+'.png')});
}
async function narrow(page){
  for(const width of [768,390,320]){
    await page.setViewportSize({width,height:810});
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  }
}
async function panel(browser) {
  const study = join(tmp,'panel');
  run('blind',study,'--split','dev','--space-pairs');
  const initial = JSON.parse(run('panel',study,'--init','--desk'));
  assert.equal(initial.judgments,0);
  const page = await local(browser,join(study,'panel.html'));
  await screenshot(page,'panel');
  assert.equal(await page.locator('#packs tr').count(),18);
  assert.equal(await page.locator('#analysis').isVisible(),false);
  assert.equal(initial.order.design,'spaced-v1');
  assert(initial.order.by_role.every(r=>r.same_first===0&&(r.family==='words'||r.adjacent===0)));
  assert.match(await page.innerText('#orderSummary'),/Random spacing/);
  await page.click('#orderSummary');
  assert.equal(await page.locator('#order tbody tr').count(),6);
  await screenshot(page,'panel-order');
  await page.selectOption('#group','words');
  assert.equal(await page.locator('#packs a').count(),9);
  await page.selectOption('#status','done');
  assert.equal(await page.locator('#packs tr').count(),0);
  await page.selectOption('#status','pending');
  await narrow(page);
  await screenshot(page,'panel-mobile');
  await page.click('#toggle');
  await page.setInputFiles('#upload',join(study,'roster.csv'));
  await page.getByText('Split loaded for this study.').waitFor();
  await page.locator('#assign input[type=text]').first().fill('R01');
  await page.locator('#assign input[type=text]').nth(4).fill('r01');
  assert(await page.isDisabled('#save'));
  await narrow(page);
  await page.evaluate(()=>{
    document.querySelectorAll('#assign tr').forEach((tr,i)=>{
      tr.querySelector('input').value='Dummy'+i;
      for(const flag of tr.querySelectorAll('[type=checkbox]')) flag.click();
    });
  });
  assert.equal(await page.isDisabled('#save'),false);
  const download=page.waitForEvent('download');
  await page.click('#save');
  await (await download).saveAs(join(study,'roster.csv'));
  await page.close();
  const pending=JSON.parse(run('panel',study,'--freeze'));
  const assignment=pending.assignment.sha256;
  assert.match(assignment,/^[a-f0-9]{64}$/);
  assert.equal(pending.assigned,18);
  assert(!pending.ready);
  // In this disposable fixture slots 1+2 get A, 2+3 get B. Only slot 2 gets both.
  const inbox=join(tmp,'inbox');
  fs.mkdirSync(inbox);
  const fixtures=new Map();
  for(const family of ['words','digits']){
    const source=fs.readFileSync(resolve('tasks-'+family,'dev','index.jsonl'),'utf8');
    for(const line of source.trim().split('\n')){
      const row=JSON.parse(line);
      fixtures.set(row.name,row);
    }
  }
  for(const p of JSON.parse(fs.readFileSync(join(study,'coordinator.json'))).packets){
    const answers=Object.fromEntries(Object.entries(p.items).map(([k,name])=>{
      const row=fixtures.get(name);
      const value=p.slot===(row.side==='A'?3:1)?null:row.facts[row.target];
      return [k,{value,note:'automation-only'}];
    }));
    fs.writeFileSync(join(inbox,p.id+'.json'),JSON.stringify({packet:p.id,answers}));
  }
  const done=JSON.parse(run('panel',study,'--assignment',assignment,'--inbox',inbox,'--desk','--adjudicate'));
  assert(done.ready);
  assert(done.assignment.externally_checked);
  for(const group of Object.values(done.analysis)){
    assert(group.by_order.every(r=>r.comparable===r.clips&&r.first_correct+r.later_correct===2*r.clips));
    const votes=group.pair_support.all_modes;
    assert.equal(votes.per_side,votes.n);
    assert.equal(votes.same_readers,0);
    for(const row of Object.values(group.by_mode)){
      for(const [model,counts] of Object.entries(row.same_reader_overlap)){
        const old=row.pair_overlap[model];
        assert.equal(counts.model_only,old.both);
        assert.equal(counts.neither,old.reader_only);
        assert.equal(counts.reader_only+counts.both,0);
      }
    }
  }
  const published=fs.readFileSync(join(study,'panel.html'),'utf8');
  assert(!published.includes('Dummy1')&&!published.includes('automation-only'));
  const complete=await local(browser,join(study,'panel.html'));
  assert(await complete.locator('#toggle').isHidden());
  assert.match(await complete.locator('#commit').innerText(),/External summary matches/);
  assert(await complete.locator('#analysis').isVisible());
  assert.match(await complete.locator('#analysis').innerText(),/qwen\/video-json/);
  assert.match(await complete.locator('#analysis').innerText(),/Only one signer correct pair/);
  assert.match(await complete.locator('#analysis').innerText(),/Subtract later from earlier/);
  await complete.getByText('Recognize words: difference in hit rate between pre-list and post-list').scrollIntoViewIfNeeded();
  await screenshot(complete,'panel-order-results');
  await complete.getByText('Can the same signer read both sides correctly?').first().scrollIntoViewIfNeeded();
  await screenshot(complete,'paired-readers');
  assert.equal(await complete.getByText('Open organizer review page').getAttribute('href'),'adjudicate.html');
  await narrow(complete);
  await complete.close();
  const review=await local(browser,join(study,'adjudicate.html'));
  assert.equal(done.adjudication.issues,36);
  await review.waitForFunction(()=>document.getElementById('video').readyState>=1);
  assert(await review.isHidden('#target'));
  await review.click('#reveal');
  assert.match(await review.innerText('#summary'),/Only one signer correct on both sides/);
  assert((await review.innerText('#target')).length>0);
  await review.locator('#switch button').nth(1).click();
  assert(await review.isHidden('#target'));
  await review.locator('#switch button').first().click();
  await review.selectOption('#reason','ambiguity');
  await review.selectOption('#action','consult');
  await review.click('#record');
  assert.match(await review.innerText('#count'),/1 \/ 36/);
  await screenshot(review,'adjudication');
  await narrow(review);
  await review.click('#next');
  const file=join(tmp,'resolution.json');
  const exportReview=review.waitForEvent('download');
  await review.click('#export');
  await (await exportReview).saveAs(file);
  await review.close();
  const audit=JSON.parse(run('panel',study,'--adjudicate','--decisions',file));
  assert.equal(audit.adjudication.pending,35);
  assert.equal(audit.adjudication.actions.consult,1);
  assert.deepEqual(done.analysis,audit.analysis);
  console.log('Linked issue video, paired reference, review receipt and unchanged results OK');
  console.log('Reader panel, roster, downloads and withheld results OK');
}
// Inject a generated canvas in place of mediaDevices before loading any capture page.
async function capture(browser) {
  const study=join(tmp,'numbers'), kit=join(tmp,'kit'), files=join(tmp,'returned');
  fs.mkdirSync(files);
  run('number-plan',study);
  run('field-kit',study,kit);
  const index=await local(browser,join(kit,'index.html'));
  assert.equal(await index.locator('#roles a').count(),6);
  await screenshot(index,'field-index');
  await narrow(index);
  await index.close();
  const page=await browser.newPage({offline:true,viewport:{width:1180,height:860}});
  page.on('pageerror', e=>issues.push(e.message));
  page.on('request', r=>{ if(!/^(file:|blob:|data:)/.test(r.url())) issues.push(r.url()); });
  await page.addInitScript(()=>{
    window.fakeRequests=[];
    window.fakeTracks=[];
    Object.defineProperty(navigator,'mediaDevices',{value:{async getUserMedia(params){
      window.fakeRequests.push(params);
      const c=document.createElement('canvas');
      c.width=640;c.height=360;
      const ctx=c.getContext('2d');
      let x=0;
      const frame=()=>{ctx.fillStyle='#25554a';ctx.fillRect(0,0,640,360);ctx.fillStyle='#decd86';ctx.fillRect((x+=6)%560,80,70,145)};
      frame();const interval=setInterval(frame,window.slowDemo?115:14);
      const stream=c.captureStream(60);
      const t=stream.getVideoTracks()[0];const original=t.stop.bind(t);
      t.stop=()=>{clearInterval(interval);original()};
      window.fakeTracks.push(t);return stream;
    }}});
  });
  await page.goto(pathToFileURL(join(kit,'record','lip-dev-01.html')).href);
  assert(await page.isDisabled('#enable'));
  assert.equal(await page.evaluate(()=>window.fakeRequests.length),0);
  await narrow(page);
  await page.check('#consent');await page.click('#enable');
  await page.locator('#record').waitFor({timeout:5000});
  assert.equal(await page.evaluate(()=>window.fakeRequests[0].audio),false);
  assert.equal(await page.evaluate(()=>window.fakeTracks.length),1);
  await screenshot(page,'capture-mobile');
  await page.click('#record');
  assert(await page.isDisabled('#pick'));
  await page.click('#stop');
  await page.locator('#record').waitFor();
  await page.setViewportSize({width:1180,height:880});
  await screenshot(page,'capture');
  await page.click('#record');
  await page.waitForFunction(()=>/^● [2-9]/.test(document.querySelector('#timer').textContent));
  await page.click('#stop');
  await page.locator('#download').waitFor();
  assert.match(await page.innerText('#spec'),/Preview approx..*frames/);
  assert.deepEqual(await page.evaluate(()=>window.fakeTracks.map(t=>t.readyState)),['ended']);
  const dl=page.waitForEvent('download');await page.click('#download');
  const file=await dl;
  assert.match(file.suggestedFilename(),/^[a-f0-9]{16}\.(mp4|webm)$/);
  const movie=join(files,file.suggestedFilename());
  await file.saveAs(movie);
  const streams=JSON.parse(execFileSync('ffprobe',['-v','error','-show_streams','-of','json',movie])).streams;
  assert.deepEqual(streams.map(s=>s.codec_type),['video']);
  console.log('Mock capture',streams[0].codec_name,streams[0].avg_frame_rate,'with no audio');
  const goal=await page.locator('#digits').innerText();
  await page.click('#next');
  assert(await page.locator('#enable').isVisible());
  await page.evaluate(()=>{window.slowDemo=true});
  await page.check('#consent');await page.click('#enable');
  await page.click('#record');
  await page.waitForFunction(()=>/^● [2-9]/.test(document.querySelector('#timer').textContent));
  await page.click('#stop');
  await page.locator('#download').waitFor();
  assert.match(await page.innerText('#feedback'),/Suggest reducing device load and retake/);
  await page.close();
  const review=await local(browser,join(kit,'review.html'));
  await review.setInputFiles('#source',movie);
  assert(await review.isDisabled('#load'));
  assert.equal(await review.locator('#expected').innerText(),'');
  await review.fill('#person','DUMMY');
  await review.check('#consent');
  await review.click('#load');
  await review.waitForFunction(()=>document.querySelector('#player').readyState>=2);
  assert(await review.isDisabled('#reveal'));
  await review.locator('#player').evaluate(v=>v.play());
  await review.waitForFunction(()=>document.querySelector('#player').ended);
  await review.fill('#candidate','000000');
  await review.click('#reveal');
  await review.check('#visual');
  assert(await review.isDisabled('#meaning'));
  assert(await review.isDisabled('#pass'));
  await review.click('#reject');
  assert.match(await review.innerText('#stats'),/Retake 1/);
  await review.check('#consent');await review.click('#load');
  await review.waitForFunction(()=>document.querySelector('#player').readyState>=2);
  await review.locator('#player').evaluate(v=>v.play());
  await review.waitForFunction(()=>document.querySelector('#player').ended);
  await review.fill('#candidate',goal);await review.click('#reveal');
  assert((await review.innerText('#expected')).startsWith(goal));
  await review.check('#visual');await review.check('#meaning');
  await screenshot(review,'field-review');
  await narrow(review);
  await review.click('#pass');
  assert.match(await review.innerText('#stats'),/Pass 1/);
  const exported=review.waitForEvent('download');
  await review.click('#export');
  const decision=join(tmp,'review-dev.json');await (await exported).saveAs(decision);
  await review.setInputFiles('#prior',decision);
  await review.getByText(/History loaded/).waitFor();
  await review.close();
  const received=JSON.parse(run('intake',study,'--recordings',files,'--decisions',decision));
  assert.equal(received.checked,1);
  assert.equal(received.complete,false);
  console.log('Independent read, rejection, correction, review digest and intake OK');
}

async function messages(browser) {
  const root=join(tmp,'messages');
  fs.mkdirSync(root);
  execFileSync(python,['-c','from tests.test_message_reading import fixture; from pathlib import Path; import sys; fixture(Path(sys.argv[1]),jump=True)',root]);
  const dashboard=join(root,'screen.html');
  const audit=JSON.parse(run('verify-intake',join(root,'plan'),join(root,'built'),
    '--pairs',join(root,'pairs.jsonl'),'--screen',dashboard));
  assert.equal(audit.screen.moments,1);
  const screen=await local(browser,dashboard);
  await screen.selectOption('#filter','local_jump');
  await screen.waitForFunction(()=>document.getElementById('player').readyState>=2);
  assert.equal(await screen.locator('#list button').count(),1);
  assert.match(await screen.innerText('#moments'),/0.400 Sec · frame 11/);
  await screen.getByText('Previous frame',{exact:true}).click();
  await screen.waitForFunction(()=>Math.abs(document.getElementById('player').currentTime-.38)<.001);
  await screen.getByText('Changed frame',{exact:true}).click();
  await screen.waitForFunction(()=>Math.abs(document.getElementById('player').currentTime-.42)<.001);
  await screenshot(screen,'screen');
  await narrow(screen);
  await screen.selectOption('#filter','all');
  assert.equal(await screen.locator('#list button').count(),12);
  await screen.click('#next');
  assert(!await screen.locator('#moments').isVisible());
  await screen.close();
  console.log('Intake-only screen, timeline, per-frame jump and local playback OK');
  const options=['--message-suite',join(root,'built/suite/dev'),'--pairs',join(root,'pairs.jsonl')];
  const study=join(root,'reading');
  const info=JSON.parse(run('blind',study,'--split','dev',...options));
  assert.equal(info.packets,18);
  const view=await local(browser,join(study,'messages-sign-take1-1.html'));
  await view.waitForFunction(()=>document.getElementById('clip').readyState>=2);
  assert.match(await view.innerText('h1'),/Natural Chinese Sign Language/);
  await screenshot(view,'message-reader');
  assert(await view.isDisabled('#save'));
  await view.fill('#text','明天去公园');
  await view.fill('#action','去');
  await view.fill('[data-key=place]','公园');
  await view.selectOption('#polarity','0');
  await view.click('#unknown');
  assert(await view.isDisabled('#text'));
  await view.click('#unknown');
  assert.equal(await view.inputValue('#text'),'明天去公园');
  await view.click('#next');
  assert.equal(await view.inputValue('#action'),'');
  await view.fill('#text','不应导出的草稿');
  await view.click('#unknown');
  assert.equal(await view.isDisabled('#save'),false);
  await view.click('#prev');
  assert.equal(await view.inputValue('[data-key=place]'),'公园');
  await narrow(view);await screenshot(view,'message-reader-mobile');
  const wait=view.waitForEvent('download');
  await view.click('#save');
  const json=join(study,'responses','one.json');
  await (await wait).saveAs(json);
  const raw=fs.readFileSync(json,'utf8');
  assert(!raw.includes('不应导出'));
  const [first,second]=Object.values(JSON.parse(raw).answers);
  assert.equal(second.value,null);
  assert.deepEqual(first.value.facts,{'event':'去','place':'公园','negated':'0'});
  await view.close();
  const status=JSON.parse(run('panel',study,'--init','--desk',...options));
  assert.equal(status.received,1);
  assert(!status.ready);
  const desk=await local(browser,join(study,'panel.html'));
  assert.match(await desk.innerText('#packs'),/Natural Chinese Sign Language/);
  assert.match(await desk.innerText('#orderSummary'),/Independent shuffling/);
  assert(!/Taiwan Sign Language/.test(await desk.innerText('#packs')));
  await desk.close();
  console.log('Private message form, polarity, abstention, anonymous receipt and coordinator OK');
}

async function main(){
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--use-fake-device-for-media-stream']});
  try{
    await capture(browser);
    await panel(browser);
    await messages(browser);
    assert.deepEqual(issues,[]);
  }finally{await browser.close()}
}
main().catch(e=>{console.error(e,issues);process.exitCode=1}).finally(()=>fs.rmSync(tmp,{force:true,recursive:true}));
