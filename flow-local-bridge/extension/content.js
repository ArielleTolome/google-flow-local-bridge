// Flow Local Bridge content script: in the signed-in Flow project tab, run one queued image or video job at a
// time using in-page DOM actions: checks accessible roles and names,
// and verifies model, resolution, length, credit quote and prompt before clicking Generate.
(() => {
  // An update can overlap a new document's normal content-script injection.
  if (globalThis.flowBridgeActive) return;
  globalThis.flowBridgeActive = true;
  let alive = true, busy = false;
  // Hidden page timers can run only once a minute. Let the worker time short waits.
  async function sleep(ms) {
    if (!document.hidden) return new Promise(r => setTimeout(r, ms));
    while (ms > 0 && alive) {
      const delay = Math.min(ms, 20000);
      try { await send({type: 'delay', ms: delay}); }
      catch { await new Promise(r => setTimeout(r, delay)); }
      ms -= delay;
    }
  }

  function send(msg) {
    return new Promise((resolve, reject) => {
      try {
        chrome.runtime.sendMessage(msg, r => {
          if (chrome.runtime.lastError) return reject(Error(chrome.runtime.lastError.message));
          if (r?.ok) return resolve(r.value);
          reject(Object.assign(Error(r?.error || 'no reply'), {beforeSubmit: r?.beforeSubmit, reason: r?.reason}));
        });
      } catch (e) { alive = false; reject(e); }  // the extension was reloaded: this copy stops
    });
  }
  const log = m => send({type: 'log', msg: String(m)}).catch(() => {});

  // ---- accessible roles and names (open shadow roots included) ----------------------------------------------
  const SEL = {
    button: 'button,[role=button]', radio: 'input[type=radio],[role=radio],[role=menuitemradio]',
    menuitem: '[role=menuitem],[role=menuitemradio]', option: '[role=option]', listbox: '[role=listbox]',
    textbox: 'input:not([type]),input[type=text],input[type=search],textarea,[role=textbox],[role=searchbox],[contenteditable=true],[contenteditable=""],[contenteditable=plaintext-only]',
    img: 'img,[role=img]', group: '[role=group],fieldset', slider: 'input[type=range],[role=slider]',
    region: '[role=region],section[aria-label],section[aria-labelledby]', link: 'a[href],[role=link]',
  };
  function deepAll(sel, root = document) {
    const out = [...root.querySelectorAll(sel)];
    for (const el of root.querySelectorAll('*')) if (el.shadowRoot) out.push(...deepAll(sel, el.shadowRoot));
    return out;
  }
  function name(el) {
    const label = el.getAttribute('aria-label');
    if (label) return label.trim();
    const by = el.getAttribute('aria-labelledby');
    if (by) {
      const root = el.getRootNode();
      const t = by.split(/\s+/).map(id => { const n = (root.getElementById ? root.getElementById(id) : document.getElementById(id)); return n ? text(n) : ''; }).join(' ').trim();
      if (t) return t;
    }
    if (el.tagName === 'IMG') return (el.alt || '').trim();
    if (el.labels && el.labels.length) return [...el.labels].map(text).join(' ').trim();
    return text(el) || (el.title || '').trim();
  }
  // Visible text as an accessible name: leaves out aria-hidden parts and icon-font glyph names ("videocam",
  // "crop_9_16"), which a browser's accessibility tree leaves out too.
  function isIcon(el) {
    if (el.getAttribute('aria-hidden') === 'true') return true;
    if (/(^|\s)(material-|google-symbols|mat-icon|icon)/i.test(el.className && el.className.baseVal === undefined ? el.className : '')) return true;
    return /Material|Symbols/i.test(getComputedStyle(el).fontFamily);
  }
  function text(el) {
    let out = '';
    const walk = n => {
      for (const c of n.childNodes) {
        if (c.nodeType === Node.TEXT_NODE) out += c.textContent + ' ';
        else if (c.nodeType === Node.ELEMENT_NODE && !isIcon(c)) walk(c);
      }
    };
    walk(el);
    return out.replace(/\s+/g, ' ').trim();
  }
  function visible(el) {
    if (!el.isConnected) return false;
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
  }
  const matches = (n, want) => typeof want === 'function' ? want(n) : want instanceof RegExp ? want.test(n) : n === want;
  function all(role, want, {root = document, vis = true} = {}) {
    return deepAll(SEL[role], root).filter(el => (!vis || visible(el)) && (want === undefined || matches(name(el), want)));
  }
  const one = (role, want, opts) => all(role, want, opts)[0] || null;
  const checked = el => el.getAttribute('aria-checked') === 'true' || el.checked === true;

  async function waitFor(fn, timeout, what) {
    const end = Date.now() + timeout;
    for (;;) {
      const v = await fn();
      if (v) return v;
      if (Date.now() > end) throw Error('Timed out waiting for ' + what + '.');
      await sleep(200);
    }
  }
  function click(el) {
    el.scrollIntoView({block: 'center', inline: 'center'});
    const r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
    const o = {bubbles: true, cancelable: true, composed: true, clientX: x, clientY: y, button: 0, detail: 1, pointerType: 'mouse', view: window};
    el.dispatchEvent(new PointerEvent('pointerdown', {...o, pointerId: 1, isPrimary: true}));
    el.dispatchEvent(new MouseEvent('mousedown', o));
    el.dispatchEvent(new PointerEvent('pointerup', {...o, pointerId: 1, isPrimary: true}));
    el.dispatchEvent(new MouseEvent('mouseup', o));
    el.dispatchEvent(new PointerEvent('click', {...o, pointerId: 1, isPrimary: true}));
  }
  function key(el, k) {
    const codes = {Escape: 27, Home: 36, End: 35, ArrowRight: 39, ArrowLeft: 37, Enter: 13};
    for (const type of ['keydown', 'keyup'])
      el.dispatchEvent(new KeyboardEvent(type, {key: k, code: k, keyCode: codes[k], which: codes[k],
                                                bubbles: true, cancelable: true, composed: true}));
  }
  function setValue(input, value) {
    const proto = input.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(input, String(value));
    input.dispatchEvent(new Event('input', {bubbles: true, composed: true}));
    input.dispatchEvent(new Event('change', {bubbles: true, composed: true}));
  }

  // ---- Flow page ---------------------------------------------------------------------------------------------
  const projectId = () => location.hostname === 'flow.google.com' && (/^\/project\/([\w-]+)(?:\/|$)/.exec(location.pathname) || [])[1];
  const inGrid = () => !!projectId() && location.pathname.replace(/\/$/, '') === '/project/' + projectId();
  const startButton = () => one('button', 'Start generation');
  function composer() {
    let el = startButton();
    while (el && !deepAll('[contenteditable="true"]', el).length) el = el.parentElement || el.getRootNode().host;
    return el;
  }
  const editor = () => deepAll('[contenteditable="true"]', composer() || document).find(visible);
  const mediaButton = () => one('button', /^All media$/i);
  const needsMedia = button => button?.getAttribute('aria-pressed') === 'false';

  function selectMedia(project) {
    if (busy || project !== projectId() || !inGrid() || interruption() || editor()?.innerText.trim() ||
        one('button', 'Image ingredient') || deepAll('dialog[open],[role=dialog],[aria-modal=true]').some(visible)) return;
    const button = mediaButton();
    if (needsMedia(button) && !disabled(button)) click(button);
  }

  function interruption() {
    if (location.hostname === 'accounts.google.com') return 'Google is asking for sign-in.';
    if (deepAll('iframe[title*="recaptcha challenge" i]').some(visible)) return 'Google is asking for verification.';
    const text = document.body ? document.body.innerText : '';
    if (/requesting generations too quickly|too many (?:concurrent |simultaneous )?(?:requests|generations)|concurrent generation limit|rate limit exceeded|verify (?:that )?you(?:.re| are) (?:a )?human|unusual activity/i.test(text))
      return 'Flow reported a rate limit, a verification or unusual activity.';
    return null;
  }

  async function selectRadio(want) {
    const r = await waitFor(() => one('radio', want), 7000, `the "${want}" setting`);
    if (!checked(r)) click(r);
    await waitFor(() => { const x = one('radio', want); return x && checked(x); }, 5000, `"${want}" to be selected`);
  }

  async function directMode(spec) {
    const remove = one('button', 'Remove command');
    if (remove) {
      click(remove);
      await waitFor(() => one('button', /^Agent settings/i), 5000, 'the default composer');
    }
    if (!one('button', /^Agent settings/i)) return; // Older projects have mode radios in Settings.
    const command = spec.kind === 'image' ? '/image' : spec.frame_name ? '/animate' : '/video';
    const input = editor();
    input.focus();
    document.execCommand('insertText', false, command);
    const choice = await waitFor(() => one('option', n => n.startsWith(command + ' ')),
                                 5000, command + ' in the direct generation menu');
    click(choice);
    await waitFor(() => one('button', 'Settings trigger') && one('button', 'Remove command') &&
      text(composer()).toLowerCase().includes(command.slice(1)), 5000, command + ' mode');
  }

  async function imageSettings(spec) {
    if (!one('button', 'Remove command')) await selectRadio('Image');
    await waitFor(() => one('radio', 'x1'), 5000, 'image settings');
    const model = () => one('button', 'Select model family');
    const label = s => s.replace(/^🍌\s*/u, '').trim().toLowerCase();
    const requested = s => label(s) === label(spec.model);
    const selected = () => model() && requested(text(model()));
    if (spec.model && !selected()) {
      if (!model()) throw Error('No image model selector in Flow.');
      click(model());
      const item = await waitFor(() => one('menuitem', requested), 5000, 'image model ' + spec.model);
      click(item);
      await waitFor(selected, 5000, 'image model selection');
    }
    const aspect = () => one('button', /^Aspect ratio:/i);
    const matchesAspect = () => aspect() && name(aspect()).replace(/^Aspect ratio:\s*/i, '') === spec.aspect;
    if (aspect()) {
      if (!matchesAspect()) {
        click(aspect());
        const match = n => n === spec.aspect || n.startsWith(spec.aspect + ' ');
        click(await waitFor(() => one('menuitem', match) || one('option', match) || one('radio', match),
                            5000, 'aspect ratio ' + spec.aspect));
        await waitFor(matchesAspect, 5000, 'aspect ratio selection');
      }
    } else await selectRadio(spec.aspect);
    await selectRadio('x1');
    const credits = await checkQuote(spec);
    if (spec.model && !selected()) throw Error('Image model changed while checking the quote.');
    const radio = one('radio', spec.aspect);
    if (!(aspect() ? matchesAspect() : radio && checked(radio)))
      throw Error('Image aspect ratio changed while checking the quote.');
    return credits;
  }

  async function videoSettings(spec) {
    const direct = one('button', 'Remove command');
    if (!direct) await selectRadio('Video');
    const model = await waitFor(() => one('button', 'Select model family'), 5000, 'the model menu');
    const veo = spec.model === 'veo-3.1-lite-low';
    if (spec.model && !veo && spec.model !== 'omni-1.2-flash') throw Error('Unsupported video model.');
    const family = veo ? 'Veo 3.1 - Lite [Lower Priority]' : 'Omni 1.2 Flash';
    if (text(model) !== family) {
      click(model);
      click(await waitFor(() => one('menuitem', family), 5000, family + ' in the model menu'));
    }
    if (!direct) await selectRadio(spec.frame_name ? 'Frames' : 'Ingredients');
    await selectRadio(spec.aspect);
    if (veo) {
      const duration = spec.seconds + 's';
      await selectRadio(duration);
      await selectRadio('x1');
      const credits = await checkQuote(spec);
      const selected = one('button', 'Select model family');
      if (!selected || text(selected) !== family || ![duration, spec.aspect].every(n => {
        const radio = one('radio', n);
        return radio && checked(radio);
      })) throw Error('Veo model, aspect or duration changed.');
      return credits;
    }
    const resolution = new RegExp('^' + spec.resolution + '(?: |$)');
    await selectRadio(resolution);
    await selectRadio('x1');
    // The Length slider counts steps from Flow's 3-second minimum (0 = 3 s, 12 = 15 s), as the bridge's Home+ArrowRight did.
    const step = spec.seconds - 3;
    if (step < 0 || step > 12) throw Error(`Flow makes 3-15 s videos, not ${spec.seconds} s.`);
    const length = await waitFor(() => one('slider', 'Length'), 5000, 'the Length slider');
    if (length.tagName === 'INPUT') setValue(length, step);
    else { key(length, 'Home'); for (let i = 0; i < step; i++) key(length, 'ArrowRight'); }
    await waitFor(() => { const s = one('slider', 'Length');
                          return s && String(s.value ?? s.getAttribute('aria-valuenow')) === String(step); },
                  4000, `the Length slider to reach ${spec.seconds} s`);
    const credits = await checkQuote(spec);
    const m = one('button', 'Select model family');
    const r = one('radio', resolution);
    if (!m || !text(m).includes('Omni 1.2 Flash') || !r || !checked(r))
      throw Error('Requested video model or resolution was not selected.');
    return credits;
  }

  async function checkQuote(spec) {
    const credits = await stableQuote();
    if (!one('radio', 'x1') || !checked(one('radio', 'x1'))) throw Error('Single output is not selected.');
    if (credits === null || credits > spec.max_credits) throw Error(`Flow credit quote ${credits ?? '?'} exceeds the job limit ${spec.max_credits}.`);
    return credits;
  }

  // Flow's credit quote for the current settings, once it has held the same number for a second (it lags a change).
  async function stableQuote() {
    const read = () => { const q = one('link', /^\d+ credits?$/i); return q ? Number(name(q).match(/\d+/)[0]) : null; };
    let last = read(), since = Date.now();
    const end = Date.now() + 6000;
    while (Date.now() < end) {
      await sleep(250);
      const now = read();
      if (now !== last) { last = now; since = Date.now(); }
      else if (now !== null && Date.now() - since >= 1000) return now;
    }
    return null;
  }

  const PAGE_TAG = 'flow-bridge-content';  // main.js listens for this
  const fromPage = (type, timeout) => new Promise(resolve => {
    const done = v => { window.removeEventListener('message', on); clearTimeout(t); resolve(v); };
    const on = e => { if (e.source === window && e.data && e.data.source === 'flow-bridge-page' && e.data.type === type) done(e.data); };
    const t = setTimeout(() => done(null), timeout);
    window.addEventListener('message', on);
  });

  // Hand `file` (or null: just swallow the dialog) to Flow's next file-picker call. Resolves once main.js holds it,
  // with a promise of main.js's report: the report, or null after `timeout` (then the page script is disarmed, so
  // Flow's picker works normally again).
  async function armPicker(file, timeout) {
    const ack = fromPage('armed', 3000);
    window.postMessage({source: PAGE_TAG, type: 'arm', file}, '*');
    const held = await ack;
    if (!held || (file && !held.size)) {
      window.postMessage({source: PAGE_TAG, type: 'disarm'}, '*');
      throw Error(`The page script did not take the ${file ? 'frame' : 'arm'} (${held ? 'empty file' : 'no reply'}); reload the Flow tab.`);
    }
    return {picked: fromPage('picked', timeout).then(r => {
      if (!r) window.postMessage({source: PAGE_TAG, type: 'disarm'}, '*');
      return r;
    })};
  }

  // The frame in the open picker's asset list (the sidebar lists the same file under the same name: not that one).
  const pickerEntry = spec => {
    const list = one('listbox', 'Asset list');
    return list && one('option', n => n.includes(spec.frame_name), {root: list});
  };

  async function openPicker(spec) {
    if (!one('textbox', 'Search assets')) click(await waitFor(() => one('button', 'Start'), 7000, 'the first-frame slot'));
    const search = await waitFor(() => one('textbox', 'Search assets'), 8000, 'the asset picker');
    setValue(search, spec.frame_name);
  }

  async function addFirstFrame(spec) {
    const frames = () => all('button', 'Image ingredient').length, before = frames();
    const added = () => frames() > before;  // our frame is in the prompt (counted, so a leftover frame does not pass)
    await openPicker(spec);
    if (!await waitFor(() => pickerEntry(spec), 2500, 'x').catch(() => null)) {
      const {b64} = await send({type: 'frame', id: spec.id});
      const type = spec.frame_name.endsWith('.png') ? 'image/png' : spec.frame_name.endsWith('.webp') ? 'image/webp' : 'image/jpeg';
      const file = {b64, name: spec.frame_name, type};  // rebuilt as a File in the page (main.js)
      const {picked} = await armPicker(file, 8000);
      click(await waitFor(() => one('button', 'Upload media'), 5000, 'the Upload media button'));
      const report = await picked;
      if (report && !report.used) throw Error(`Flow did not take the frame file (report ${JSON.stringify(report)}).`);
      // No report at all is common although Flow got the file: the frame showing up in the picker below decides.
      log(report ? `uploaded ${spec.frame_name.slice(0, 12)}…` : `no upload report for ${spec.frame_name.slice(0, 12)}…; looking for it in the picker`);
    }
    const entry = await waitFor(async () => {
      if (one('button', 'I agree')) throw Object.assign(
        Error('Review the upload rights notice in Flow, then resume and retry the job.'), {pause: true});
      if (!one('textbox', 'Search assets')) await openPicker(spec);
      return pickerEntry(spec);
    }, 60000, 'the uploaded frame in the picker');
    click(entry);
    // The picker preselects its first asset; "Add to prompt" adds whichever asset is selected, so wait for ours. Since
    // 15.11 a click on an asset can also add it at once and close the picker: that counts as done.
    await waitFor(() => { const e = pickerEntry(spec); return added() || (e && e.getAttribute('aria-selected') === 'true'); },
                  8000, 'the frame to be selected in the picker');
    // Right after an upload Flow ignores "Add to prompt" while it still processes the image: keep the frame
    // selected and click again every 3 s; a picker that closed without the frame is opened again.
    const deadline = Date.now() + 120000;  // 45 s ran out while the window was behind others (13.11)
    while (!added()) {
      if (Date.now() > deadline) throw Error('Timed out waiting for the frame in the prompt.');
      const add = one('button', 'Add to prompt'), entry = pickerEntry(spec);
      if (add && entry && entry.getAttribute('aria-selected') !== 'true') click(entry);
      else if (add && !add.disabled && add.getAttribute('aria-disabled') !== 'true') click(add);
      else if (!one('textbox', 'Search assets')) {
        await openPicker(spec);
        const e = await waitFor(() => pickerEntry(spec), 10000, 'x').catch(() => null);
        if (e) click(e);
      }
      await sleep(3000);
    }
    await waitFor(() => one('button', 'End'), 5000, 'the end-frame slot');
  }

  async function prepare(spec, draft) {
    if (editor()?.innerText.trim() || one('button', 'Image ingredient'))
      throw Error('Flow has an unfinished prompt or attached media. Clear it before running a job.');
    await directMode(spec);
    const root = composer();
    if (!root) throw Error('No Flow prompt box on the page.');
    click(await waitFor(() => one('button', 'Settings trigger', {root}) || one('button', 'Settings trigger'), 10000, 'the settings button'));
    let credits;
    try { credits = await (spec.kind === 'image' ? imageSettings : videoSettings)(spec); }
    finally { key(document.activeElement || document.body, 'Escape'); }
    await sleep(300);
    if (one('radio', 'x1')) click(one('button', 'Settings trigger'));
    await waitFor(() => !one('radio', 'x1'), 5000, 'the settings to close');
    if (spec.frame_name) {
      await addFirstFrame(spec);
      // Upload and first-run dialogs can leave enough time for the quote to change.
      click(one('button', 'Settings trigger'));
      try { credits = await videoSettings(spec); }
      finally { key(document.activeElement || document.body, 'Escape'); }
      await waitFor(() => !one('radio', 'x1'), 5000, 'the video settings to close');
      if (!one('button', 'Image ingredient')) throw Error('Start frame missing after checking settings.');
    }
    const input = await waitFor(editor, 5000, 'the prompt box');
    input.focus();
    if (input.innerText.trim()) throw Error('The prompt changed during preparation.');
    if (input.getRootNode().activeElement !== input) throw Error('Flow did not focus the prompt box.');
    document.execCommand('insertText', false, spec.prompt);
    draft.input = input;
    input.addEventListener('input', draft.changed, {once: true});
    await sleep(300);
    if (input.innerText.trim() !== spec.prompt) throw Error('Flow did not accept the requested prompt.');
    await waitFor(() => {
      const start = startButton();
      return start && !disabled(start);
    }, 5000, 'Generate to be enabled');
    return {credits};
  }

  // A prompt as Flow's History shows it can differ in spacing, quotes and case, and is cut short until "Expand
  // prompt" has rendered; both sides are compared normalised.
  const norm = s => s.replace(/[\s\u00a0]+/g, ' ').replace(/[“”„«»]/g, '"').replace(/[‘’]/g, "'").trim().toLowerCase();
  function historyText() {
    const h = one('region', 'History');
    if (!h) return '';
    const expand = one('button', 'Expand prompt', {root: h});
    if (expand) click(expand);
    return h.innerText;
  }
  // The wanted job whose prompt the (normalised) History text shows: the whole prompt, else its first 120 characters
  // when only one job starts that way (History still cut short); null when none or several match.
  function matchWant(h, want) {
    if (!h) return null;
    // A batch can contain both "Shot 1" and "Shot 10".
    const whole = want.filter(x => (' ' + h + ' ').includes(' ' + norm(x.prompt) + ' '));
    if (whole.length === 1) return whole[0];
    if (whole.length) return null;
    const head = want.filter(x => norm(x.prompt).length > 120 && h.includes(norm(x.prompt).slice(0, 120)));
    return head.length === 1 ? head[0] : null;
  }

  function thumbnail(g, kind) {
    // Flow gives uploads the same image label as generations. File tiles have no prompt history.
    if (/\.(?:png|jpe?g|webp)$/i.test(name(g))) return null;
    return one('img', kind === 'video' ? 'Generated video thumbnail' :
      /^(?:Generated (?:image(?: thumbnail)?|video thumbnail)|Tile displaying a user's image)$/i, {root: g});
  }
  const tileKind = g => /video/i.test(name(thumbnail(g))) ? 'video' : 'image';
  const finishedTiles = (kind = 'video') => all('group', undefined, {vis: false})
    .filter(g => thumbnail(g, kind));
  async function openTile(g) {
    const key = tileKey(g);
    g.scrollIntoView({block: 'center'});
    await sleep(400);
    // Scrolling can replace the entire grid, including this result.
    const target = await waitFor(() => {
      const tile = g.isConnected && tileKey(g) === key ? g : finishedTiles('all').find(t => tileKey(t) === key);
      return tile && thumbnail(tile);
    }, 2000, 'the same media thumbnail after scrolling');
    click(target);
    await sleep(1500);
    return (await waitFor(() => historyText(), 6000, 'the History panel')).replace(/\s+/g, ' ').trim();
  }
  async function closeTile() {
    const done = one('button', /^Done editing(?: scene)?$/);
    if (done) click(done);
    key(document.body, 'Escape');
    await sleep(800);
  }

  async function download(kind = 'video', jobId) {
    const media = one('button', 'Download media');
    if (media && media.getAttribute('aria-expanded') !== 'true') click(media);
    const option = await waitFor(() => one('menuitem', /original size|original resolution|download original/i)
                              || one('button', /^Download(?: video| image)?$/i), 7000, 'the download option');
    let original;
    if (jobId) {
      const armed = fromPage('capturing', 2000);
      window.postMessage({source: PAGE_TAG, type: 'capture'}, location.origin);
      if (await armed) original = fromPage('original', 30000);
    }
    const saved = send({type: 'download', kind, since: Date.now()});
    click(option);
    const {path, size} = await saved;
    if (original) {
      const message = await original;
      if (message?.url?.startsWith('blob:' + location.origin + '/')) {
        const blob = await (await fetch(message.url)).blob();
        // shortcut: large files use the Chrome path until messages can be streamed.
        if (blob.size === size && blob.size > 0 && blob.size <= 40 * 1024 * 1024) {
          const data = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result.split(',')[1]);
            reader.onerror = () => reject(reader.error);
            reader.readAsDataURL(blob);
          });
          return {data};
        }
      }
    }
    return {download: path};
  }

  // ---- The collector: finished tiles -> the jobs still waiting for their video -----------------------------------
  // The queue sends `want`: each submitted job no video has been saved for (id, prompt, age in s, deep). Each finished
  // tile is opened once to read its History prompt (kept per tile, its key the thumbnail's address); a tile whose prompt
  // matches a wanted job is downloaded for it and marked taken, so a re-queued prompt never gets an old video again.
  // Flow lists the newest tiles first, and a step opens at most TILES_PER_STEP tiles, so a fresh video never waits
  // behind older ones; only a `deep` job (reported late, or `collect`) makes it look past the newest SHALLOW tiles. A
  // tile with Retry is a declined generation: reported, and the queue gives it to a waiting job. All of it is kept in
  // sessionStorage, so a reload of the tab repeats nothing; the declines already in the project when collecting first
  // starts are not this batch's. Likewise the finished tiles already in the project when collecting first starts (the
  // baseline, with its time) are never opened for a job submitted after that time: its video cannot be among them, so
  // a reused project's old generations are not scanned. A job submitted before the baseline (a restart,
  // `collect`, a late report) still looks at every tile. Flow's list does not show new videos until the page is
  // reloaded, so a collector tab whose tile list has not changed for STALE_RELOAD while a clip is past
  // OVERDUE_S reloads itself (sessionStorage survives the reload, so nothing is opened twice).
  const TILES_PER_STEP = 4, SHALLOW = 30, STALE_RELOAD = 60000, OVERDUE_S = 90;
  const tries = {};
  let lastCount = -1, lastChange = Date.now();
  const storeKey = k => `flow-bridge:${projectId()}:${k}`;
  const load = (k, empty) => { try { return JSON.parse(sessionStorage.getItem(storeKey(k))) || empty; } catch (e) { return empty; } };
  const save = (k, v) => sessionStorage.setItem(storeKey(k), JSON.stringify(v));
  const tileKey = g => { const t = thumbnail(g); return (t && (t.currentSrc || t.src)) || name(g); };
  const declineKey = g => name(g) + '|' + g.innerText.replace(/\s+/g, ' ').trim().slice(0, 200);

  function ensureBaseline() {
    if (!inGrid()) return;
    if (!sessionStorage.getItem(storeKey('baseAt'))) {
      const finished = finishedTiles('all');
      save('baseTiles', finished.map(tileKey));
      sessionStorage.setItem(storeKey('baseAt'), String(Date.now()));
    }
  }
  setTimeout(ensureBaseline, 2500);

  async function collectStep(want, role) {
    if (interruption()) return;
    const prompts = load('prompts', {}), taken = new Set(load('taken', [])), declined = new Set(load('declined', []));
    const retry = all('group', undefined, {vis: false}).filter(g => one('button', 'Retry', {root: g}));
    if (!sessionStorage.getItem(storeKey('base'))) {
      retry.forEach(g => declined.add(declineKey(g)));
      sessionStorage.setItem(storeKey('base'), '1');
    }
    for (const g of retry) {
      const k = declineKey(g);
      if (declined.has(k)) continue;
      declined.add(k);
      log('a generation was declined');
      await send({type: 'declined', text: k.split('|')[1]}).catch(() => {});
    }
    save('declined', [...declined].slice(-2000));
    const count = finishedTiles('all').length + retry.length;
    if (count !== lastCount) { lastCount = count; lastChange = Date.now(); }
    ensureBaseline();
    const baseTiles = new Set(load('baseTiles', [])), baseAt = Number(sessionStorage.getItem(storeKey('baseAt')) || 0);
    const skipBase = !want.some(x => x.deep) && (baseAt === 0 || want.every(x => Date.now() - x.age * 1000 > baseAt - 15000));
    const depth = want.some(x => x.deep) ? Infinity : SHALLOW + want.length;
    let opened = 0;
    for (let i = 0; i < depth && opened < TILES_PER_STEP && want.length; i++) {
      const g = finishedTiles('all')[i];  // looked up again each time: the list re-renders after a tile is closed
      if (!g) break;
      const candidates = want.filter(j => j.kind === tileKind(g));
      if (!candidates.length) continue;
      const k = tileKey(g);
      if ((taken.has(k) && !candidates.some(j => j.deep)) || (skipBase && baseTiles.has(k)) || (k in prompts && !matchWant(prompts[k], candidates))) continue;
      opened++;
      let job = null;
      try {
        let h = norm(await openTile(g));
        if (!matchWant(h, candidates)) { await sleep(1000); h = norm(historyText()); }  // the prompt can render late
        prompts[k] = h.slice(0, 1500);
        job = matchWant(h, candidates);
        if (job) {
          const media = await download(job.kind, job.id);
          await send({type: 'result', id: job.id, result: {status: 'ok', ...media}});
          taken.add(k);
          want = want.filter(x => x !== job);
        }
      } catch (e) {
        tries[k] = (tries[k] || 0) + 1;  // tried again next step; the third failure is final
        log(`${job ? 'download' : 'collector'}: ${name(g).slice(0, 40)}: ${String(e.message || e).split('\n')[0]} (try ${tries[k]})`);
        if (tries[k] >= 3) {
          if (job) await send({type: 'result', id: job.id, result: {status: 'needs_review',
            detail: 'download: ' + String(e.message || e).split('\n')[0]}}).catch(() => {});
          taken.add(k);
        }
      } finally {
        save('prompts', prompts);
        save('taken', [...taken].slice(-2000));
        await closeTile();
      }
    }
    if (role === 'collector' && want.some(x => x.age > OVERDUE_S) && Date.now() - lastChange > STALE_RELOAD) {
      log('collector: no new tile for a while; reloading the tab to refresh the list');
      location.reload();
    }
  }

  // ---- The generator: frame, settings, prompt, Generate (never opens a clip) ------------------------------------
  // Older queues lack shared pacing. Retain their local delay until the queue is updated.
  let nextSubmitAt = 0;

  const disabled = button => button.disabled || button.getAttribute('aria-disabled') === 'true';

  function targetPoint(button) {
    const rect = button.getBoundingClientRect();
    const x = rect.x + rect.width / 2, y = rect.y + rect.height / 2;
    if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) return {error: 'offscreen'};
    // Every enclosing host must also win its hit test, including against page-level overlays.
    for (let node = button; node; node = node.getRootNode().host) {
      if (!node.contains(node.getRootNode().elementFromPoint(x, y))) return {error: 'occluded'};
    }
    return {x, y};
  }

  let pendingSubmit;
  chrome.runtime.onMessage.addListener((msg, sender, reply) => {
    if (msg.type !== 'confirm') return;
    const job = pendingSubmit, button = startButton();
    if (!job || msg.id !== job.id) return reply({error: 'job_changed'});
    if (!inGrid() || projectId() !== job.project) return reply({error: 'project_changed'});
    if (interruption()) return reply({error: 'interrupted'});
    if (editor()?.innerText.trim() !== job.prompt) return reply({error: 'prompt_changed'});
    if (!!job.frame_name !== !!one('button', 'Image ingredient')) return reply({error: 'frame_changed'});
    if (!button) return reply({error: 'button_missing'});
    if (disabled(button)) return reply({error: 'button_disabled'});
    if (button.getRootNode().activeElement !== button) return reply({error: 'focus_changed'});
    reply(targetPoint(button));
  });

  function clearDraft(job, input) {
    if (!input || !inGrid() || projectId() !== job.project || input !== editor() ||
        one('button', 'Image ingredient') || input.innerText.trim() !== job.prompt) return false;
    input.focus({preventScroll: true});
    if (input.getRootNode().activeElement !== input || input.innerText.trim() !== job.prompt) return false;
    window.getSelection().selectAllChildren(input);
    return document.execCommand('delete') && !input.innerText.trim();
  }

  async function run(job) {
    busy = true;
    const draft = {changed() { draft.input = null; }};
    let stage = 'prepare';
    try {
      log(`job ${job.id.slice(0, 8)}: start (${job.kind})`);
      if (!inGrid() || projectId() !== job.project) throw Error('Open the assigned project in All media.');
      if (!job.paced && nextSubmitAt > Date.now()) await sleep(nextSubmitAt - Date.now());
      if (projectId() !== job.project || !inGrid()) throw Error('The active project changed.');
      const {credits} = await prepare(job, draft);
      log(`job ${job.id.slice(0, 8)}: ready, quote ${credits} credits`);
      const blocked = interruption();
      if (blocked) throw Object.assign(Error(blocked), {pause: true});
      if (!inGrid() || projectId() !== job.project || editor()?.innerText.trim() !== job.prompt)
        throw Error('Project or prompt changed before generation.');
      ensureBaseline();
      startButton()?.focus({preventScroll: true});
      pendingSubmit = job;
      stage = 'confirm';
      await send({type: 'generate', id: job.id});
      stage = 'accept';
      nextSubmitAt = Date.now() + 20000 + Math.random() * 15000;
      await waitFor(() => {
        const warning = interruption();
        if (warning) throw Object.assign(Error(warning), {pause: true});
        return editor()?.innerText.trim() === '' || one('button', 'Stop');
      }, 15000, 'Flow to accept the prompt');
    } catch (e) {
      const detail = String(e.message || e).split('\n')[0];
      log(`job ${job.id.slice(0, 8)}: ${detail}`);
      const safe = stage === 'prepare' || (stage === 'confirm' && e.beforeSubmit === true);
      let cleared = false;
      if (safe && !e.pause && !interruption()) {
        try { cleared = clearDraft(job, draft.input); } catch { /* Preserve the original failure. */ }
      }
      await send({type: 'result', id: job.id, result: {status: safe ? 'failed' : 'needs_review', detail,
        stage, reason: e.reason, cleared, pause: !!e.pause || e.reason === 'interrupted'}}).catch(() => {});
    } finally {
      draft.input?.removeEventListener('input', draft.changed);
      pendingSubmit = null;
      busy = false;
    }
  }

  // ---- Flow Music (www.flowmusic.app): a song from the compose panel's Lyrics and Sound description ------------
  const SITE = /(^|\.)flowmusic\.app$/.test(location.hostname) ? 'music' : 'video';
  // One element per song in the session list; songs all share the title "Untitled", so new ones are told by element.
  const songEntries = () => all('button', /^Open details for /, {vis: false});
  // A song's own "More options" button (shown once it is rendered): inside the largest ancestor of its entry that
  // holds no other song's entry; null while the song is still rendering.
  const songMenu = entry => {
    const others = songEntries().filter(e => e !== entry);  // entries are role=button divs, not <button>s
    let row = entry;
    for (let el = entry.parentElement; el && el !== document.body; el = el.parentElement) {
      if (others.some(o => el.contains(o))) break;
      row = el;
    }
    const more = [...row.querySelectorAll('button')].filter(b => /^More options for /.test(name(b)));
    return more.length === 1 ? more[0] : null;
  };
  const musicReady = () => !!(one('textbox', 'Lyrics') || one('button', 'Open compose panel') || one('button', 'Toggle compose panel'));

  async function runMusic(job) {
    busy = true;
    let submitted = false;
    try {
      log(`music ${job.id.slice(0, 8)}: start`);
      if (!one('textbox', 'Lyrics')) click(await waitFor(() => one('button', 'Open compose panel') || one('button', 'Toggle compose panel'),
                                                         5000, 'the compose panel button'));
      const lyrics = await waitFor(() => one('textbox', 'Lyrics'), 8000, 'the Lyrics field');
      const sound = await waitFor(() => one('textbox', 'Sound description'), 5000, 'the Sound description field');
      const instrumental = one('button', 'Toggle instrumental mode');
      if (instrumental && instrumental.getAttribute('aria-pressed') === 'true') click(instrumental);
      setValue(lyrics, job.lyrics);
      setValue(sound, job.sound);
      await sleep(400);
      if (lyrics.value !== job.lyrics || sound.value !== job.sound)
        throw Error('Flow Music did not keep the lyrics or the sound description.');
      const generate = one('button', 'Generate');
      if (!generate || generate.disabled || generate.getAttribute('aria-disabled') === 'true') throw Error('Generate is not enabled.');
      const before = new Set(songEntries());
      await send({type: 'submitted', id: job.id});
      submitted = true;
      click(generate);
      log(`music ${job.id.slice(0, 8)}: generating`);
      const fresh = await waitFor(() => {
        const blocked = interruption();
        if (blocked) throw Object.assign(Error(blocked), {pause: true});
        const all_ = songEntries(), grew = all_.length - before.size;
        const now = grew > 0 ? all_.filter(e => !before.has(e)).slice(-grew) : [];  // a redrawn list: newest last
        return now.length ? now : null;
      }, 600000, 'the new songs');
      log(`music ${job.id.slice(0, 8)}: ${fresh.length} new song(s)`);
      const downloads = [];
      for (const entry of fresh) downloads.push(await downloadSong(entry));
      log(`music ${job.id.slice(0, 8)}: downloaded ${downloads.length}`);
      await send({type: 'result', id: job.id, result: {status: 'ok', downloads}});
    } catch (e) {
      const detail = String(e.message || e).split('\n')[0];
      log(`music ${job.id.slice(0, 8)}: ${detail}`);
      await send({type: 'result', id: job.id, result: {status: submitted ? 'needs_review' : 'failed', detail,
                                                       pause: !!e.pause}}).catch(() => {});
    } finally {
      busy = false;
    }
  }

  // A finished song through its menu: Download -> WAV; the file's path. `song` is its list entry or its title.
  async function downloadSong(song) {
    const more = await waitFor(() => typeof song === 'string' ? one('button', 'More options for ' + song) : songMenu(song),
                               600000, 'the song to finish');
    const pending = send({type: 'download', kind: 'music', since: Date.now(), timeout: 300000});
    click(more);
    click(await waitFor(() => one('menuitem', 'Download'), 5000, 'Download in the song menu'));
    click(await waitFor(() => one('menuitem', 'WAV'), 5000, 'WAV in the Download menu'));
    return (await pending).path;
  }

  function probe() {
    const roles = Object.keys(SEL);
    const out = [];
    for (const role of roles)
      for (const el of deepAll(SEL[role]))
        if (visible(el) && out.length < 600)
          out.push({role, tag: el.tagName.toLowerCase(), name: name(el).slice(0, 80),
                    text: text(el).slice(0, 80), checked: el.getAttribute('aria-checked') || undefined, expanded: el.getAttribute('aria-expanded') || undefined,
                    pressed: el.getAttribute('aria-pressed') || undefined, selected: el.getAttribute('aria-selected') || undefined,
                    cls: role === 'option' ? String(el.className).slice(0, 120) : undefined, placeholder: el.placeholder || undefined,
                    ...(role === 'slider' ? {type: el.type, value: el.value, min: el.min || el.getAttribute('aria-valuemin'),
                         max: el.max || el.getAttribute('aria-valuemax'), step: el.step, now: el.getAttribute('aria-valuenow'),
                         valuetext: el.getAttribute('aria-valuetext'), html: el.outerHTML.slice(0, 300),
                         parent: (el.parentElement && el.parentElement.outerHTML.slice(0, 600))} : {})});
    return {url: location.href, project: projectId() || null, start: !!startButton(), interruption: interruption(),
            page_script: document.documentElement.getAttribute('data-flow-bridge-page'), controls: out};
  }

  // The tab's state for the queue. Also sent every BEAT_MS while the loop is inside a long step (a collect step, a
  // download), so the queue does not take this tab for closed and hand its role to the other one.
  const BEAT_MS = 5000;
  function tabState() {
    const state = {url: location.href, project: projectId() || null, imageModel: true, busy,
      interruption: interruption(), hidden: document.hidden, focused: document.hasFocus(), grid: inGrid(), ready: false};
    if (busy || state.interruption) return state;
    if (SITE === 'music') state.ready = musicReady();
    else if (state.grid) {
      const button = startButton(), input = editor();
      if (input?.innerText.trim() || one('button', 'Image ingredient')) state.issue = 'draft';
      else if (needsMedia(mediaButton())) state.issue = 'all_media';
      else if (!button || !input) state.issue = 'composer_missing';
      // An empty prompt normally disables Generate. Check it again once the prompt is filled.
      else if (!disabled(button)) state.issue = targetPoint(button).error;
      state.ready = !state.issue;
    }
    return state;
  }
  setInterval(() => { if (alive && busy) send({type: 'beat', state: tabState()}).catch(() => {}); }, BEAT_MS);
  (async function loop() {
    while (alive) {
      try {
        const state = tabState();
        const r = await send({type: 'poll', state});
        if (r?.cmd === 'all-media') { selectMedia(state.project); await sleep(500); continue; }
        if (r && r.cmd === 'probe') await send({type: 'probe', dump: probe()});
        if (r && r.cmd === 'quotes' && !busy) {  // Flow's quote per length for a 9:16 360p x1 Omni Flash video; spends nothing
          busy = true;
          const quotes = {};
          try {
            if (editor()?.innerText.trim() || one('button', 'Image ingredient')) throw Error('Clear the draft first.');
            await directMode({kind: 'video'});
            click(await waitFor(() => one('button', 'Settings trigger'), 5000, 'the settings button'));
            for (const seconds of [3, 4, 5, 6, 7, 8])
              quotes[seconds] = await videoSettings({aspect: '9:16', resolution: '360p', seconds, max_credits: Infinity})
                .catch(e => String(e.message || e));
          } catch (e) { quotes.error = e.message; }
          finally { key(document.activeElement || document.body, 'Escape'); busy = false; }
          await send({type: 'probe', dump: {quotes}});
        }
        if (r && typeof r.cmd === 'string' && /^(probe-settings|click:)/.test(r.cmd) && !busy) {
          const target = r.cmd === 'probe-settings' ? 'Settings trigger' : r.cmd.slice(6);
          const button = one('option', target) || one('button', target) || one('menuitem', target);
          const {picked} = await armPicker(null, 2500);  // a file dialog the click opens is swallowed and reported
          if (button) click(button);
          const report = await picked;
          await sleep(500);
          const dump = probe();
          dump.clicked = button ? {name: target, tag: button.tagName.toLowerCase(), html: button.outerHTML.slice(0, 400)} : null;
          dump.picked = report;
          dump.dialogs = deepAll('[role=dialog],[role=menu],[role=listbox],[role=radiogroup],[role=tablist]')
            .filter(visible).map(el => ({role: el.getAttribute('role'), name: name(el).slice(0, 120)}));
          dump.tabs = deepAll('[role=tab]').filter(visible).map(el => ({name: name(el), selected: el.getAttribute('aria-selected')}));
          dump.file_inputs = deepAll('input[type=file]').map(i => ({accept: i.accept, multiple: i.multiple}));
          await send({type: 'probe', dump});
          if (!r.cmd.startsWith('click:')) key(document.activeElement || document.body, 'Escape');
        }
        if (r && typeof r.cmd === 'string' && r.cmd.startsWith('song:') && !busy) {  // download one finished song
          busy = true;
          const arg = r.cmd.slice(5), at = /^#\d+$/.test(arg) ? songEntries()[+arg.slice(1)] : arg;  // #N: Nth in the list
          const dump = !at ? {error: `no song ${arg}`}
                           : await downloadSong(at).then(path => ({path}), e => ({error: String(e.message || e)}));
          busy = false;
          await send({type: 'probe', dump});
        }
        if (r && r.cmd === 'tiles') {  // the project's result tiles: name, text, a Retry, a finished thumbnail
          await send({type: 'probe', dump: all('group', undefined, {vis: false}).map(g => ({
            name: name(g), text: g.innerText.replace(/\s+/g, ' ').trim().slice(0, 300),
            retry: !!one('button', 'Retry', {root: g}), thumb: !!thumbnail(g), kind: thumbnail(g) ? tileKind(g) : undefined}))});
        }
        // Open a finished tile: by its title (tile: shows its History prompt, grab: downloads it), or by the prompt it
        // was made with (grabp: the newest finished tile whose History prompt contains the text; titles repeat).
        if (r && typeof r.cmd === 'string' && /^(tile|grab|grabp):/.test(r.cmd) && !busy) {
          busy = true;
          const [kind, ...rest] = r.cmd.split(':'), arg = rest.join(':');
          const open = openTile, close = closeTile;
          let dump;
          try {
            if (kind === 'grabp') {  // the list re-renders after each tile is closed: looked up again every time
              dump = {error: `no finished video was made with a prompt containing "${arg.slice(0, 80)}"`};
              for (let i = 0, count = finishedTiles().length; i < count; i++) {
                const g = finishedTiles()[i];
                if (!g) break;
                const history = await open(g);
                if (norm(history).includes(norm(arg))) { dump = {title: name(g), path: (await download()).download}; break; }
                await close();
              }
            } else {
              const g = finishedTiles().find(x => name(x) === arg);
              if (!g) throw Error(`no finished tile titled "${arg}" (probe --tiles lists them)`);
              const history = await open(g);
              dump = kind === 'tile' ? {title: arg, history} : {title: arg, path: (await download()).download};
            }
          } catch (e) {
            dump = {error: String(e.message || e).split('\n')[0]};
          } finally {
            await close();
            busy = false;
          }
          await send({type: 'probe', dump});
        }
        if (r && r.cmd === 'songdom') {  // where each song's entry and menu sit, to find the row that holds both
          const path = el => { const p = []; for (; el && el !== document.body && p.length < 10; el = el.parentElement)
            p.push(`${el.tagName.toLowerCase()}[${el.childElementCount}]${el.getAttribute('role') ? '@' + el.getAttribute('role') : ''}`); return p.join(' < '); };
          await send({type: 'probe', dump: {
            entries: songEntries().map(path),
            menus: [...document.querySelectorAll('button')].filter(b => /^More options for /.test(name(b))).map(path)}});
        }
        if (r && r.job && !busy) (r.job.kind === 'music' ? runMusic : run)(r.job);
        else if (SITE === 'video' && r && r.want && r.want.length && !busy && inGrid()) {
          busy = true;
          try { await collectStep(r.want, r.role); } finally { busy = false; }
        }
      } catch (e) {
        if (!alive || /context invalidated/i.test(String(e))) { alive = false; break; }
        if (!/Failed to fetch/i.test(String(e))) log('Flow tab: ' + e.message);
      }
      await sleep(3000);
    }
  })();
})();
