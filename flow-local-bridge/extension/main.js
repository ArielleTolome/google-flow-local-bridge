// Flow Local Bridge, page world: when content.js has armed a file, Flow's own file-picker call (a file input's
// click() or showPicker(), or showOpenFilePicker()) receives that file instead of opening the macOS file dialog.
// Armed with no file, the call is only reported (used by the probe). Unarmed, Flow's picker behaves as usual.
// The file comes over as base64 text + name + type and is rebuilt here: a File or an ArrayBuffer posted from the
// extension's world arrives empty. Each arm is acknowledged, so content.js clicks only once this side holds it.
(() => {
  if (window.__flowBridgePage) return;
  window.__flowBridgePage = true;
  const mark = () => document.documentElement.setAttribute('data-flow-bridge-page', '1');
  if (document.documentElement) mark();
  else document.addEventListener('DOMContentLoaded', mark, {once: true});
  let armed;  // undefined: not armed; null: swallow and report; File: hand it over
  const post = msg => window.postMessage({source: 'flow-bridge-page', ...msg}, '*');
  const report = (input, used) => post({type: 'picked', used, accept: input.accept, multiple: input.multiple});
  // The File System Access picker, if Flow uses it instead of a file input.
  if (window.showOpenFilePicker) {
    const open = window.showOpenFilePicker.bind(window);
    window.showOpenFilePicker = async (...args) => {
      if (armed === undefined) return open(...args);
      const file = armed;
      armed = undefined;
      report({accept: 'showOpenFilePicker', multiple: false}, !!file);
      if (!file) throw new DOMException('The user aborted a request.', 'AbortError');
      return [{kind: 'file', name: file.name, getFile: async () => file}];
    };
  }
  function take(input) {
    if (input.type !== 'file' || armed === undefined) return false;
    const file = armed;
    armed = undefined;
    if (file) {
      const dt = new DataTransfer();
      dt.items.add(file);
      input.files = dt.files;
      input.dispatchEvent(new Event('input', {bubbles: true}));
      input.dispatchEvent(new Event('change', {bubbles: true}));
    }
    report(input, !!file);
    return true;
  }
  const click = HTMLInputElement.prototype.click;
  HTMLInputElement.prototype.click = function () { if (!take(this)) return click.call(this); };
  const showPicker = HTMLInputElement.prototype.showPicker;
  if (showPicker) HTMLInputElement.prototype.showPicker = function () { if (!take(this)) return showPicker.call(this); };
  // Flow creates a short-lived blob for Original size. Retain it for this tab until the bridge reads it.
  let captureUntil = 0;
  const download = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    if (Date.now() < captureUntil && this.href.startsWith('blob:' + location.origin + '/') && this.hasAttribute('download')) {
      captureUntil = 0;
      fetch(this.href).then(r => r.blob()).then(blob => {
        const url = URL.createObjectURL(blob);
        post({type: 'original', url});
        setTimeout(() => URL.revokeObjectURL(url), 60000);
      }).catch(() => post({type: 'original'}));
    }
    return download.call(this);
  };
  window.addEventListener('message', e => {
    if (e.source !== window || !e.data || e.data.source !== 'flow-bridge-content') return;
    if (e.data.type === 'capture') { captureUntil = Date.now() + 30000; post({type: 'capturing'}); return; }
    if (e.data.type === 'disarm') { armed = undefined; return; }
    if (e.data.type !== 'arm') return;
    const f = e.data.file;
    armed = f && f.b64 ? new File([Uint8Array.from(atob(f.b64), c => c.charCodeAt(0))], f.name, {type: f.type}) : null;
    post({type: 'armed', size: armed ? armed.size : 0});
  });
})();
