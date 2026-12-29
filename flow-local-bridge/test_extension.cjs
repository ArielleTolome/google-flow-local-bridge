// Run the actual worker with fake Chrome and queue APIs. No browser or network required.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {test} = require('node:test');

function worker(ready, accepted) {
  const calls = [];
  const chrome = {
    runtime: {onMessage: {addListener() {}}, onInstalled: {addListener(fn) { this.fire = fn; }}},
    debugger: {
      async attach() { calls.push('attach'); },
      async sendCommand(target, cmd, input) { calls.push(input.type); },
      async detach() { calls.push('detach'); },
    },
    tabs: {async sendMessage() { return ready; }},
  };
  const fetch = async () => {
    calls.push('submit');
    return {ok: accepted, headers: {get: () => 'application/json'}, json: () => ({detail: 'cancelled'})};
  };
  const context = {chrome, fetch, calls, URL, setTimeout};
  vm.runInNewContext(fs.readFileSync(__dirname + '/extension/background.js', 'utf8'), context);
  return context;
}

test('only click after the document and the queue confirm, always detach', async () => {
  const sender = {tab: {id: 9}, documentId: 'test'};
  const ready = {x: 10, y: 5};
  for (const [button, accepted, expected] of [[null, true, []], [ready, false, ['submit']],
    [ready, true, ['submit', 'mousePressed', 'mouseReleased']]]) {
    const w = worker(button, accepted);
    const action = w.generate(sender, 'id', '?tab=9');
    if (button && accepted) await action;
    else await assert.rejects(action);
    assert.deepEqual(w.calls, ['attach', ...expected, 'detach']);
  }
});

test('ignore downloads from other sites and other media types', () => {
  const {matchesDownload} = worker();
  const item = {url: 'blob:https://flow.google.com/id', filename: '/Downloads/sample.mp4'};
  assert.ok(matchesDownload(item, 'flow.google.com', 'video'));
  assert.ok(!matchesDownload(item, 'flow.google.com', 'image'));
  assert.ok(!matchesDownload({...item, url: 'https://example.org/file'}, 'flow.google.com', 'video'));
});

test('a refreshed grid opens only the original thumbnail, even when its position changes', async () => {
  const source = fs.readFileSync(__dirname + '/extension/content.js', 'utf8');
  const fn = source.slice(source.indexOf('async function openTile('), source.indexOf('async function closeTile('));
  const old = {key: 'wanted', scrollIntoView() { this.stale = true; }};
  const replacement = {key: 'wanted'};
  const clicks = [];
  const openTile = vm.runInNewContext('(' + fn + ')', {
    sleep: async () => {}, tileKey: tile => tile.key,
    thumbnail: tile => tile.stale ? null : tile,
    finishedTiles: () => [{key: 'different'}, replacement],
    click: el => clicks.push(el), waitFor: async get => get(), historyText: () => 'correct prompt'
  });
  assert.equal(await openTile(old), 'correct prompt');
  assert.deepEqual(clicks, [replacement]);
});

test('Omni waits for 360p and refuses a resolution change while quoting', async () => {
  const source = fs.readFileSync(__dirname + '/extension/content.js', 'utf8');
  const fn = source.slice(source.indexOf('async function videoSettings('), source.indexOf('async function checkQuote('));
  const spec = {resolution: '360p', seconds: 3, aspect: '9:16'};
  const model = 'Omni 1.2 Flash';
  const length = {tagName: 'INPUT', value: 0};
  const radio = {selected: true};
  const settings = vm.runInNewContext('(' + fn + ')', {
    one: role => role === 'slider' ? length : role === 'radio' ? radio : model,
    waitFor: async get => get(), text: el => el, checked: el => el.selected,
    selectRadio: async () => {}, setValue() {},
    checkQuote: async () => { radio.selected = false; return 3; },
  });
  await assert.rejects(settings(spec), /resolution was not selected/);
});

test('images use the exact model and ratio and recheck both after pricing', async () => {
  const source = fs.readFileSync(__dirname + '/extension/content.js', 'utf8');
  const fn = source.slice(source.indexOf('async function imageSettings('), source.indexOf('async function videoSettings('));
  let model, aspect, change;
  const settings = vm.runInNewContext('(' + fn + ')', {
    one(role, want) {
      if (role === 'button') return want === 'Select model family' ? model :
        typeof want === 'object' ? 'Aspect ratio: ' + aspect : 'direct';
      if (role === 'menuitem') return ['🍌 Nano Banana 2 Lite', '🍌 Nano Banana 2.1', '1:1 Profile'].find(want);
      if (role === 'radio' && want === 'x1') return 'x1';
    },
    name: el => el, text: el => el, selectRadio: async () => {},
    click(el) {
      if (el === '🍌 Nano Banana 2.1') model = el;
      if (el === '1:1 Profile') aspect = '1:1';
    },
    waitFor: async (get, ms, reason) => { if (!get()) throw Error(reason); return get(); },
    checkQuote: async () => { change(); return 0; },
  });
  model = '🍌 Nano Banana 3'; aspect = '21:1'; change = () => {};
  const spec = {model: 'Nano Banana 2.1', aspect: '1:1'};
  assert.equal(await settings(spec), 0);
  assert.equal(model, '🍌 Nano Banana 2.1');
  assert.equal(aspect, '1:1');
  await assert.rejects(settings({...spec, model: 'Nano Banana 2'}), /image model/);
  change = () => { model = '🍌 Nano Banana 3'; };
  await assert.rejects(settings(spec), /model changed/);
  change = () => { aspect = '4:5'; };
  await assert.rejects(settings(spec), /aspect ratio changed/);
  change = () => {};
  assert.equal(await settings({aspect: '4:5'}), 0);
});

test('reload once for a matching disk update, then reconnect without tab navigation', async () => {
  const w = worker();
  const {runtime} = w.chrome;
  runtime.getURL = file => 'chrome-extension://bridge/' + file;
  runtime.reload = () => w.calls.push('reload');
  w.fetch = async () => ({json: () => ({version: '2'})});
  assert.equal(await w.reloadIfInstalled('1', '1'), false);
  assert.equal(await w.reloadIfInstalled('1', '3'), false);
  await Promise.all([w.reloadIfInstalled('1', '2'), w.reloadIfInstalled('1', '2')]);
  w.chrome.tabs.query = async () => [{id: 1}];
  w.chrome.scripting = {executeScript: async s => w.calls.push(s.files[0])};
  await runtime.onInstalled.fire({reason: 'install'});
  assert.deepEqual(w.calls, ['reload']);
  await runtime.onInstalled.fire({reason: 'update'});
  assert.deepEqual(w.calls, ['reload', 'main.js', 'content.js']);
});
