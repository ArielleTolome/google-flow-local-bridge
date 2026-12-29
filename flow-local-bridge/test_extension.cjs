// Run the actual worker with fake Chrome and queue APIs. No browser or network required.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {test} = require('node:test');

function worker(ready, accepted) {
  const calls = [];
  const chrome = {
    runtime: {onStartup: {addListener() {}}, onMessage: {addListener() {}}, onInstalled: {addListener(fn) { this.fire = fn; }}},
    alarms: {create() {}, onAlarm: {addListener() {}}},
    debugger: {
      async attach() { calls.push('attach'); },
      async sendCommand(target, cmd, input) {
        assert.equal(target.tabId, 9);
        if (cmd === 'Emulation.setFocusEmulationEnabled') {
          assert.equal(input.enabled, true);
          calls.push('focus');
        } else {
          assert.equal(cmd, 'Input.dispatchMouseEvent');
          calls.push(input.type);
        }
      },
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

test('project wake creates only a new minimized window and never navigates existing projects', async () => {
  const w = worker();
  let project = 'abc-123', tabs = [];
  w.call = async () => ({project});
  w.chrome.tabs.query = async () => tabs;
  w.chrome.windows = {
    create: async opts => { w.calls.push({...opts}); return {id: 9, state: 'normal', focused: false, tabs: [{id: 21}]}; },
    update: async (id, opts) => w.calls.push([id, {...opts}])
  };
  w.chrome.tabs.update = async (id, opts) => w.calls.push([id, {...opts}]);
  await w.openProject();
  assert.deepEqual(w.calls, [{url: 'https://flow.google.com/project/abc-123', focused: false, state: 'minimized'},
                             [9, {state: 'minimized'}], [21, {autoDiscardable: false}]]);
  tabs = [{id: 20}];
  await w.openProject();
  tabs = [];
  project = '../other';
  await w.openProject();
  assert.equal(w.calls.length, 3);
});

test('All media only clicks the matching inactive control with a clear composer', () => {
  const source = fs.readFileSync(__dirname + '/extension/content.js', 'utf8');
  let clicks = 0, pressed = 'false', draft = '', dialog = false;
  const button = {getAttribute: () => pressed};
  const context = {busy: false, projectId: () => 'demo', inGrid: () => true, interruption: () => null,
    deepAll: () => dialog ? [{}] : [], visible: () => true, editor: () => ({innerText: draft}),
    one: (_, name) => name.test?.('All media') ? button : null, disabled: () => false, click: () => clicks++};
  vm.runInNewContext(source.slice(source.indexOf('const mediaButton ='), source.indexOf('function interruption()')), context);
  context.selectMedia('other');
  draft = 'unfinished';
  context.selectMedia('demo');
  draft = '';
  dialog = true;
  context.selectMedia('demo');
  dialog = false;
  pressed = 'true';
  context.selectMedia('demo');
  assert.equal(clicks, 0);
  pressed = 'false';
  context.selectMedia('demo');
  assert.equal(clicks, 1);
});

test('only click after the document and the queue confirm, always detach', async () => {
  const sender = {tab: {id: 9}, documentId: 'test'};
  const ready = {x: 10, y: 5};
  for (const [button, accepted, expected] of [[null, true, []], [ready, false, ['submit']],
    [ready, true, ['submit', 'mousePressed', 'mouseReleased']]]) {
    const w = worker(button, accepted);
    const action = w.generate(sender, 'id', '?tab=9');
    if (button && accepted) await action;
    else await assert.rejects(action);
    assert.deepEqual(w.calls, ['attach', 'focus', ...expected, 'detach']);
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

test('shadow buttons in a background tab still require focus and a clear hit through every host', () => {
  const source = fs.readFileSync(__dirname + '/extension/content.js', 'utf8');
  const page = {elementFromPoint: () => host};
  const host = {contains: hit => hit === host, getRootNode: () => page};
  const root = {host, elementFromPoint: () => button};
  const button = root.activeElement = {
    getRootNode: () => root, getAttribute: () => null, contains: hit => hit === button,
    getBoundingClientRect: () => ({x: 10, y: 40, width: 30, height: 20}),
  };
  const input = {innerText: 'demo'};
  let listener;
  const context = {
    chrome: {runtime: {onMessage: {addListener(fn) { listener = fn; }}}},
    document: {hidden: true, hasFocus: () => false}, innerWidth: 100, innerHeight: 100,
    startButton: () => button, inGrid: () => true, projectId: () => 'a', interruption: () => null,
    one: () => null, editor: () => input,
  };
  vm.runInNewContext(source.slice(source.indexOf('const disabled ='), source.indexOf('function clearDraft(')) +
    'pendingSubmit = {id: "1", project: "a", prompt: "demo"};', context);
  const confirm = () => {
    let result;
    listener({type: 'confirm', id: '1'}, {}, r => { result = r; });
    return result;
  };
  assert.deepEqual({...confirm()}, {x: 25, y: 50});
  page.elementFromPoint = () => ({});
  assert.equal(confirm().error, 'occluded');
  page.elementFromPoint = () => host;
  root.activeElement = input;
  assert.equal(confirm().error, 'focus_changed');
  root.activeElement = button;
  button.disabled = true;
  assert.equal(confirm().error, 'button_disabled');
  input.innerText = 'someone edited this';
  assert.equal(confirm().error, 'prompt_changed');
  context.interruption = () => 'verification';
  assert.equal(confirm().error, 'interrupted');
  context.projectId = () => 'another';
  assert.equal(confirm().error, 'project_changed');
});

test('refused and uncertain clicks are distinct and never repeated', async () => {
  const sender = {tab: {id: 9}, documentId: 'test'};
  const blocked = worker({error: 'occluded'}, true);
  await assert.rejects(blocked.generate(sender, 'id', ''), {reason: 'occluded', beforeSubmit: true});
  assert.deepEqual(blocked.calls, ['attach', 'focus', 'detach']);
  const uncertain = worker({x: 1, y: 2}, true);
  uncertain.chrome.debugger.sendCommand = async (target, cmd) => {
    if (cmd === 'Input.dispatchMouseEvent') throw Error('lost connection');
  };
  await assert.rejects(uncertain.generate(sender, 'id', ''), {beforeSubmit: false});
  assert.deepEqual(uncertain.calls, ['attach', 'submit', 'detach']);
});

test('only the same unedited bridge draft is cleared after an explicit pre-click failure', async () => {
  const source = fs.readFileSync(__dirname + '/extension/content.js', 'utf8');
  const job = {id: 'test', project: 'a', prompt: 'demo'};
  for (const mode of ['blocked', 'edited', 'replaced', 'uncertain', 'attached']) {
    const input = {innerText: 'demo', focus() {}, getRootNode: () => ({activeElement: input}), removeEventListener() {}};
    let result;
    const context = {
      log() {}, inGrid: () => true, projectId: () => 'a', interruption: () => null, ensureBaseline() {},
      startButton: () => ({focus() {}}), one: () => mode === 'attached', editor: () => input,
      prepare: async (job, draft) => {
        draft.input = mode === 'replaced' ? {...input} : input;
        if (mode === 'edited') draft.changed();
        return {credits: 0};
      },
      send: async msg => {
        if (msg.type === 'generate') throw Object.assign(Error(mode), {beforeSubmit: mode !== 'uncertain'});
        result = msg.result;
      },
      document: {execCommand(cmd) { assert.equal(cmd, 'delete'); input.innerText = ''; return true; }},
      window: {getSelection: () => ({selectAllChildren(el) { assert.equal(el, input); }})},
    };
    vm.runInNewContext(source.slice(source.indexOf('function clearDraft('), source.indexOf('// ---- Flow Music')) +
      'let nextSubmitAt = 0;', context);
    await context.run(job);
    assert.equal(result.cleared, mode === 'blocked');
    assert.equal(input.innerText, mode === 'blocked' ? '' : 'demo');
    assert.equal(result.status, mode === 'uncertain' ? 'needs_review' : 'failed');
  }
});

test('overlapping renders match distinct History prompts even when results arrive out of order', () => {
  const source = fs.readFileSync(__dirname + '/extension/content.js', 'utf8');
  const match = vm.runInNewContext(source.slice(source.indexOf('const norm ='), source.indexOf('function thumbnail(')) +
    '(h, jobs) => matchWant(norm(h), jobs)');
  const one = {prompt: 'Shot 1'}, ten = {prompt: 'Shot 10'};
  assert.equal(match('History\nShot 10\nModel', [one, ten]), ten);
  assert.equal(match('History\nShot 10\nModel', [one]), null);
  assert.equal(match('History\nShot 1\nModel', [one]), one);
  const common = 'a'.repeat(120);
  const similar = [{prompt: common + ' red'}, {prompt: common + ' blue'}];
  assert.equal(match(common + '…', similar), null);
  assert.equal(match(common + ' blue', similar), similar[1]);
});

test('shared pacing skips the old tab delay and a limit after the click pauses without retry', async () => {
  const source = fs.readFileSync(__dirname + '/extension/content.js', 'utf8');
  const input = {innerText: 'demo'};
  const calls = [];
  const context = {
    location: {hostname: 'flow.google.com'}, document: {body: {innerText: ''}}, deepAll: () => [], visible: () => true,
    log() {}, inGrid: () => true, projectId: () => 'a', ensureBaseline() {}, startButton: () => ({focus() {}}),
    editor: () => input, prepare: async () => ({credits: 0}), waitFor: async get => get(),
    sleep: async () => calls.push('wait'),
    send: async msg => {
      calls.push(msg.type);
      if (msg.type === 'generate') context.document.body.innerText = 'Too many concurrent generations';
      else { assert.equal(msg.result.status, 'needs_review'); assert.ok(msg.result.pause); }
    },
  };
  vm.runInNewContext(source.slice(source.indexOf('function interruption('), source.indexOf('async function selectRadio(')) +
    source.slice(source.indexOf('async function run(job)'), source.indexOf('// ---- Flow Music')) +
    'let nextSubmitAt = Date.now() + 30000;', context);
  await context.run({id: 'test', prompt: 'demo', project: 'a', paced: true});
  assert.deepEqual(calls, ['generate', 'result']);
});
