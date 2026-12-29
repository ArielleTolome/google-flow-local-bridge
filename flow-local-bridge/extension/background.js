// Relay only top-level Flow tabs to the local queue.
const API = 'http://127.0.0.1:18961';

async function call(method, path, body) {
  const r = await fetch(API + path, {method, headers: {'Content-Type': 'application/json'},
                                     body: body === undefined ? undefined : JSON.stringify(body)});
  if (!r.ok) throw Error((await r.json()).detail || `${path}: HTTP ${r.status}`);
  return r.headers.get('Content-Type')?.includes('json') ? r.json() : r.arrayBuffer();
}

function toBase64(buf) {
  let s = '';
  const bytes = new Uint8Array(buf);
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(s);
}

function matchesDownload(item, host, kind) {
  const origin = 'https://' + host;
  const fromFlow = [item.referrer, item.url, item.finalUrl].some(url => {
    try { return new URL(url).origin === origin; } catch { return false; }
  });
  const ext = {video: /\.mp4$/i, music: /\.wav$/i, image: /\.(png|jpe?g|webp)$/i}[kind];
  return fromFlow && ext.test(item.filename);
}

async function nextDownload(host, {since, kind, timeout = 180000}) {
  // Search after the click as well. A small image can finish before the worker wakes.
  const end = since + timeout;
  while (Date.now() < end) {
    const items = await chrome.downloads.search({startedAfter: new Date(since - 1).toISOString()});
    const matches = items.filter(item => matchesDownload(item, host, kind));
    if (matches.length > 1) throw Error('Multiple Flow downloads detected. Check Downloads.');
    const item = matches[0];
    if (item?.state === 'complete') return {path: item.filename, size: item.fileSize};
    if (item?.state === 'interrupted') throw Error('The download was interrupted.');
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  throw Error('No matching Flow download finished. Check Chrome Downloads.');
}

// Only submit a checked job, on the exact document that prepared it. Never accept arbitrary CDP commands.
async function generate(sender, id, query) {
  const target = {tabId: sender.tab.id};
  let attached = false, beforeSubmit = true;
  try {
    await chrome.debugger.attach(target, '1.3');
    attached = true;
    // Let focus handlers (including overlays) run before hit-testing, without activating the tab.
    await chrome.debugger.sendCommand(target, 'Emulation.setFocusEmulationEnabled', {enabled: true});
    // Chrome's debugger banner can resize the viewport before the button hit test.
    await new Promise(resolve => setTimeout(resolve, 350));
    const ready = await chrome.tabs.sendMessage(target.tabId, {type: 'confirm', id}, {documentId: sender.documentId});
    if (ready?.error) throw Object.assign(Error('Generate check failed: ' + ready.error), {reason: ready.error});
    if (!Number.isFinite(ready?.x) || !Number.isFinite(ready?.y)) throw Error('No valid Generate target.');
    beforeSubmit = false;
    await call('POST', '/ext/submitted/' + id + query, {});
    const click = {x: ready.x, y: ready.y, button: 'left', clickCount: 1};
    await chrome.debugger.sendCommand(target, 'Input.dispatchMouseEvent', {...click, type: 'mousePressed', buttons: 1});
    await chrome.debugger.sendCommand(target, 'Input.dispatchMouseEvent', {...click, type: 'mouseReleased'});
  } catch (error) {
    throw Object.assign(error, {beforeSubmit, reason: error.reason || (beforeSubmit ? 'debugger' : 'submission')});
  } finally {
    if (attached) await chrome.debugger.detach(target).catch(() => {});
  }
}

// The queue grants a single wake request even when several agents start together.
async function openProject() {
  const {project} = await call('POST', '/ext/open', {});
  if (typeof project !== 'string' || !/^[\w-]{1,128}$/.test(project)) return;
  const tabs = await chrome.tabs.query({url: 'https://flow.google.com/project/*'});
  if (tabs.length) return;
  const url = 'https://flow.google.com/project/' + project;
  const window = await chrome.windows.create({url, focused: false, state: 'minimized'});
  if (window?.id != null && window.state !== 'minimized' && !window.focused)
    await chrome.windows.update(window.id, {state: 'minimized'});
  const id = window?.tabs?.[0]?.id;
  if (id != null) await chrome.tabs.update(id, {autoDiscardable: false});
}

function checkStartup() {
  openProject().catch(() => {}); // The loopback queue may be offline.
}

function scheduleStartup() {
  chrome.alarms.create('flow-startup', {periodInMinutes: 0.5});
  checkStartup();
}
chrome.runtime.onStartup.addListener(scheduleStartup);
chrome.alarms.onAlarm.addListener(alarm => {
  if (alarm.name === 'flow-startup') checkStartup();
});

// Reconnect existing documents without navigating away from unfinished drafts.
chrome.runtime.onInstalled.addListener(async ({reason}) => {
  scheduleStartup();
  if (reason !== 'update') return;
  const tabs = await chrome.tabs.query({url: ['https://flow.google.com/*', 'https://www.flowmusic.app/*']});
  await Promise.allSettled(tabs.map(async tab => {
    const target = {tabId: tab.id};
    await chrome.scripting.executeScript({target, world: 'MAIN', files: ['main.js']});
    await chrome.scripting.executeScript({target, files: ['content.js']});
  }));
});

let reloading = false;
async function reloadIfInstalled(version, next) {
  if (reloading) return true;
  if (!next || next === version) return false;
  // A different bridge folder can be using the same loopback port.
  const manifest = await fetch(chrome.runtime.getURL('manifest.json'), {cache: 'no-store'});
  if ((await manifest.json()).version !== next) return false;
  if (reloading) return true;
  reloading = true;
  chrome.runtime.reload();
  return true;
}

chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  (async () => {
    const host = new URL(sender.url).hostname;
    if (!sender.tab || sender.frameId !== 0 || !['flow.google.com', 'www.flowmusic.app'].includes(host))
      throw Error('Unexpected sender');
    const site = host === 'flow.google.com' ? 'video' : 'music';
    const query = `?site=${site}&tab=${sender.tab.id}`;
    switch (msg.type) {
      case 'delay':
        if (!Number.isFinite(msg.ms) || msg.ms < 0 || msg.ms > 20000) throw Error('Invalid delay');
        return new Promise(resolve => setTimeout(resolve, msg.ms));
      case 'poll': {
        const version = chrome.runtime.getManifest().version;
        const state = await call('POST', '/ext/state' + query, {...msg.state, version});
        if (await reloadIfInstalled(version, state.reload)) return {};
        return call('GET', '/ext/poll' + query);
      }
      case 'frame': return {b64: toBase64(await call('GET', '/ext/frame/' + msg.id))};
      case 'download': return nextDownload(host, msg);
      case 'log': return call('POST', '/ext/log', {msg: msg.msg});
      case 'probe': return call('POST', '/ext/probe', msg.dump);
      case 'generate':
        if (host !== 'flow.google.com' || !/^[a-f0-9]{32}$/.test(msg.id)) throw Error('Invalid Flow job');
        return generate(sender, msg.id, query);
      case 'submitted': return call('POST', '/ext/submitted/' + msg.id + query, {});
      case 'declined': return call('POST', '/ext/declined' + query, {text: msg.text});
      case 'beat': return call('POST', '/ext/state' + query, {...msg.state, version: chrome.runtime.getManifest().version});
      case 'result': return call('POST', '/ext/result/' + msg.id + query, msg.result);
    }
    throw Error('Unknown message ' + msg.type);
  })().then(r => reply({ok: true, value: r}), e => reply({
    ok: false, error: String(e.message || e), beforeSubmit: e.beforeSubmit, reason: e.reason
  }));
  return true;
});
