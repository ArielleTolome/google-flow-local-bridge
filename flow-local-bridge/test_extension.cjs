// Run the actual worker with fake Chrome and queue APIs. No browser or network required.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {test} = require('node:test');

function worker(ready, accepted) {
  const calls = [];
  const chrome = {
    runtime: {onMessage: {addListener() {}}},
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
  const context = {chrome, fetch, calls, URL};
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
