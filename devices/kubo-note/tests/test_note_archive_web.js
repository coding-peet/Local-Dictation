const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const page = fs.readFileSync(path.join(__dirname, '../mac-bridge/note_archive.html'), 'utf8');
const script = page.split('<script>')[1].split('</script>')[0];

function archive(transport, {target = 'note-A', language = 'en', access = null, useHistory = false} = {}) {
  const elements = new Map(), requests = [], writes = [];
  const session = new Map([['note.archive.target', 'note-A'], ['note.archive.transport', transport]]);
  const response = {ok: true, transport, targetKey: target, device: {language}, csrf: 'archive-nonce', capabilities: {archive: true}};
  if (access) Object.assign(response, {ok: false, access, errorCode: 'ErrPasswordRequired'});
  function element(id) {
    if (!elements.has(id)) elements.set(id, {
      hidden: true, childElementCount: 0, replaceChildren() {}, setAttribute() {}, removeAttribute() {}, addEventListener() {}
    });
    return elements.get(id);
  }
  const context = vm.createContext({
    AbortController, navigator: {language}, localStorage: {getItem: () => language},
    sessionStorage: {getItem: key => session.get(key)}, location: {hash: ''},
    history: {state: useHistory ? {archiveTarget: 'note-B', archiveTransport: 'BLE'} : null,
      replaceState: state => writes.push(state)},
    window: {addEventListener() {}}, document: {documentElement: {}, addEventListener() {}, getElementById: element},
    fetch: async (url, options) => {
      requests.push({url, headers: {...options.headers}, data: options.body ? JSON.parse(options.body) : null});
      const result = !options.body ? response : {ok: true, items: [], next: null};
      return {ok: true, json: async () => result};
    },
  });
  vm.runInContext(script, context);
  return {element, requests, writes, response, open: () => vm.runInContext('openArchive()', context)};
}

test('Bluetooth archive refresh uses its target-bound HTTP cookie scope and keeps credentials out of tab history', async () => {
  const fixture = archive('BLE', {language: 'sk'});
  await fixture.open();
  assert.deepEqual(fixture.requests, [
    {url: '/api/note-settings', headers: {Accept: 'application/json', 'X-Pala-Settings': '1',
      'X-Pala-Archive-Target': 'note-A', 'X-Pala-Archive-Transport': 'BLE'}, data: null},
    {url: '/api/note-settings', headers: {Accept: 'application/json', 'X-Pala-Settings': '1', 'X-Pala-CSRF': 'archive-nonce',
      'Content-Type': 'application/json'}, data: {op: 'archive.list', legacy: false, month: '', cursor: 0}}
  ]);
  assert.deepEqual({...fixture.writes[0]}, {archiveTarget: 'note-A', archiveTransport: 'BLE'});
  assert.equal(fixture.element('wireless').hidden, false);
  assert.match(fixture.element('wireless').textContent, /Bluetooth môže byť pomalý/);
  assert.equal(fixture.element('empty').hidden, false);
});

test('USB uses the ordinary Settings read and hides the Bluetooth transfer warning', async () => {
  const fixture = archive('USB');
  await fixture.open();
  assert.deepEqual(fixture.requests[0].headers, {Accept: 'application/json', 'X-Pala-Settings': '1'});
  assert.equal(fixture.element('wireless').hidden, true);
  assert.equal(fixture.element('empty').hidden, false);
});

test('a locked handoff directs the user back to Settings without reading an archive', async () => {
  const fixture = archive('BLE', {access: 'locked'});
  await fixture.open();
  assert.equal(fixture.requests.length, 1);
  assert.equal(fixture.element('archive').hidden, true);
  assert.equal(fixture.element('retry').hidden, true);
  assert.match(fixture.element('status').textContent, /Open the archive again from Note settings/);
});

test('refresh stays bound to the history entry and rejects a different Note or connection', async () => {
  const previous = archive('BLE', {useHistory: true});
  await previous.open();
  assert.equal(previous.requests[0].headers['X-Pala-Archive-Target'], 'note-B');
  assert.equal(previous.requests.length, 1);
  assert.match(previous.element('status').textContent, /changed/);

  const changed = archive('BLE');
  changed.response.transport = 'USB';
  await changed.open();
  assert.equal(changed.requests.length, 1);
  assert.equal(changed.element('archive').hidden, true);
  assert.match(changed.element('status').textContent, /changed/);
});
