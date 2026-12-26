// Run with: node --test
const test = require('node:test');
const assert = require('node:assert/strict');
const ext = require('../extension/content.js');

// A document just big enough for render(): it records what was built and never parses HTML.
function fakeDocument() {
  const node = (tag) => ({
    tag, children: [], attributes: {}, dataset: {}, listeners: {}, className: '', textContent: '',
    style: { values: {}, setProperty(name, value) { this.values[name] = value; } },
    append(...kids) { this.children.push(...kids); },
    setAttribute(name, value) { this.attributes[name] = value; },
    addEventListener(name, fn) { this.listeners[name] = fn; },
    set innerHTML(_) { throw new Error('innerHTML must never be used'); },
  });
  return { createElement: node, createElementNS: (_, tag) => node(tag) };
}
const all = (node, found = []) => { found.push(node); node.children.forEach((kid) => all(kid, found)); return found; };
const byClass = (node, name) => all(node).filter((n) => n.className === name);
const file = (folders, extra = {}) => JSON.stringify({ version: 1, user: 'me', folders, ...extra });
const repo = (name, more = {}) => ({ name, description: '', language: '', stars: 0, ...more });

test('only a Repositories tab of a user is a profile', () => {
  const at = (url) => ext.profileUser(new URL(url));
  assert.equal(at('https://github.com/Some-User?tab=repositories'), 'Some-User');
  assert.equal(at('https://github.com/me/?page=2&tab=repositories&q=x'), 'me');
  for (const url of ['https://github.com/me', 'https://github.com/me?tab=stars', 'https://github.com/',
    'https://github.com/me/repo?tab=repositories', 'https://github.com/orgs/x/repositories',
    'https://github.com/-me?tab=repositories', 'https://github.com/a_b?tab=repositories',
    'https://github.com/' + 'a'.repeat(40) + '?tab=repositories']) {
    assert.equal(at(url), null, url);
  }
  assert.equal(ext.sourceUrl('me'), 'https://raw.githubusercontent.com/me/me/HEAD/profile-folders/folders.json');
});

test('a good file is read as it is', () => {
  const tree = ext.parseFolders(file([{ name: 'School', color: 'green', repos: [repo('a', { stars: 1234.9 })],
    folders: [{ name: 'Physics', color: 'red', repos: [repo('b'), repo('c')], folders: [] }] }]));
  assert.deepEqual(tree, [{ name: 'School', color: 'green', count: 3,
    repos: [{ name: 'a', description: '', language: '', stars: 1234 }],
    folders: [{ name: 'Physics', color: 'red', count: 2, folders: [],
      repos: [{ name: 'b', description: '', language: '', stars: 0 }, { name: 'c', description: '', language: '', stars: 0 }] }] }]);
});

test('a bad file shows nothing instead of breaking the page', () => {
  for (const text of ['', 'not json', 'null', '[]', '{}', file([], { version: 2 }), file('x'), file([]),
    file([null, 1, 'x', {}, { name: 5 }, { name: '  ' }]), file([{ name: 'Empty', repos: [], folders: [] }]),
    file([{ name: 'A', repos: 'x', folders: 'y' }]), 5, undefined,
    file([{ name: 'A', repos: [repo('a')] }]) + ' '.repeat(2000000)]) {
    assert.equal(ext.parseFolders(text), null, String(text).slice(0, 40));
  }
});

test('odd values are cleaned, not trusted', () => {
  const [folder] = ext.parseFolders(file([{ name: ' A\n\tB ' + 'x'.repeat(200), color: '__proto__',
    repos: [repo('ok', { description: 5, language: ['x'], stars: -3 }), repo('../../evil'), repo('a/b'), repo('..'),
      repo('.'), repo('<img>'), repo(''), repo('x'.repeat(101)), { name: 7 }, null, repo('fine', { stars: '9' }),
      repo('.github', { stars: Infinity })],
    folders: [{ name: 'gone', repos: [] }] }]));
  assert.equal(folder.name.length, 80);
  assert.ok(folder.name.startsWith('A B'));
  assert.equal(folder.color, 'gray');
  assert.deepEqual(folder.repos.map((r) => r.name), ['ok', 'fine', '.github']);
  assert.deepEqual(folder.repos[0], { name: 'ok', description: '', language: '', stars: 0 });
  assert.deepEqual(folder.repos.map((r) => r.stars), [0, 0, 0]);
  assert.deepEqual(folder.folders, []);
});

test('there are limits on depth and size', () => {
  let deep = { name: 'L6', repos: [repo('bottom')] };
  for (const name of ['L5', 'L4', 'L3', 'L2', 'L1']) deep = { name, repos: [repo('r' + name)], folders: [deep] };
  const [top] = ext.parseFolders(file([deep]));
  assert.equal(top.count, 4);
  assert.deepEqual(top.folders[0].folders[0].folders[0].folders, []);
  const many = ext.parseFolders(file(Array.from({ length: 300 }, (_, i) => ({ name: 'f' + i, repos: [repo('r')] }))));
  assert.equal(many.length, 200);
  const big = ext.parseFolders(file([{ name: 'big', repos: Array.from({ length: 4000 }, (_, i) => repo('r' + i)) },
    { name: 'late', repos: [repo('x')] }]));
  assert.deepEqual(big.map((f) => f.count), [3000]);
});

test('the panel is built from text only, with links made here', () => {
  const tree = ext.parseFolders(file([{ name: '<b>School</b>', color: 'green',
    repos: [repo('a.b', { description: '<script>alert(1)</script>', language: 'Go', stars: 1500 }), repo('plain')],
    folders: [{ name: 'Physics', color: 'red', repos: [repo('c')] }] }]));
  const open = new Set(['<b>School</b>\nPhysics']);
  const panel = ext.render(fakeDocument(), tree, 'Me', open);
  assert.equal(panel.id, ext.PANEL);
  assert.equal(panel.dataset.user, 'me');
  const [school, physics] = byClass(panel, 'pf-folder');
  assert.equal(byClass(school, 'pf-name')[0].textContent, '<b>School</b>');
  assert.equal(school.style.values['--pf-color'], '#3fb950');
  assert.equal(byClass(school, 'pf-count')[0].textContent, '3');
  assert.equal(byClass(school, 'pf-summary')[0].attributes['aria-label'], '<b>School</b>, 3 repositories');
  assert.equal(byClass(physics, 'pf-summary')[0].attributes['aria-label'], 'Physics, 1 repository');
  assert.deepEqual([school.open, physics.open], [false, true]);
  const links = byClass(panel, 'pf-link');
  assert.deepEqual(links.map((a) => a.href), ['https://github.com/Me/c', 'https://github.com/Me/a.b', 'https://github.com/Me/plain']);
  assert.equal(byClass(panel, 'pf-about')[0].textContent, '<script>alert(1)</script>');
  assert.deepEqual(byClass(panel, 'pf-facts').map((n) => n.textContent), ['Go · ★ 1.5k']);
  // Opening and closing is remembered.
  school.open = true; school.listeners.toggle();
  physics.open = false; physics.listeners.toggle();
  assert.deepEqual([...open], ['<b>School</b>']);
});

test('star counts are short', () => {
  assert.deepEqual([7, 999, 1000, 12345, 999949, 999950, 2340000].map(ext.stars),
    ['7', '999', '1k', '12.3k', '999.9k', '1M', '2.3M']);
});

test('one request per profile; after a failure it waits a minute, then asks again', async () => {
  const calls = [];
  let clock = 1000;
  const answers = [Promise.reject(new Error('offline')), { ok: false, status: 500 },
    { ok: true, status: 200, text: async () => file([{ name: 'A', repos: [repo('a')] }]) }];
  const load = ext.makeLoader((url, options) => { calls.push([url, options]); return answers.shift(); }, () => clock);
  for (let i = 0; i < 50; i += 1) assert.equal(await load('Me'), null);   // a busy page asks again and again
  assert.equal(calls.length, 1);
  clock += ext.RETRY_AFTER;
  for (let i = 0; i < 50; i += 1) assert.equal(await load('me'), null);
  assert.equal(calls.length, 2);
  clock += ext.RETRY_AFTER;
  const [first, second] = await Promise.all([load('ME'), load('me')]);
  assert.equal(first[0].name, 'A');
  assert.equal(first, second);
  clock += 10 * ext.RETRY_AFTER;
  await load('me');
  assert.equal(calls.length, 3);
  const broken = ext.makeLoader(() => { throw new Error('no fetch'); }, () => clock);
  assert.equal(await broken('x'), null);
  assert.deepEqual(calls[0], ['https://raw.githubusercontent.com/Me/Me/HEAD/profile-folders/folders.json', { credentials: 'omit' }]);
  // A profile without folders is asked once.
  let asked = 0;
  const none = ext.makeLoader(async () => { asked += 1; return { ok: false, status: 404 }; });
  assert.equal(await none('x'), null);
  assert.equal(await none('x'), null);
  assert.equal(asked, 1);
});

// A page that changes without reloading, like GitHub's.
function fakePage(url, files) {
  const doc = fakeDocument();
  const nodes = {};
  const parent = { insertBefore(panel, before) { win.inserts += 1; nodes[panel.id] = panel; panel.nextElementSibling = before; panel.remove = () => { delete nodes[panel.id]; }; } };
  const win = {
    document: Object.assign(doc, { documentElement: {}, getElementById: (id) => nodes[id] || null }),
    location: new URL(url), fetches: [], inserts: 0, gate: null,
    fetch: async (address) => { win.fetches.push(address); await win.gate; const text = files[address]; return { ok: text != null, status: text != null ? 200 : 404, text: async () => text }; },
    setTimeout: (fn) => { win.timer = fn; },
    MutationObserver: class { constructor(fn) { win.changed = fn; } observe() {} },
    go(address, withList = true) { win.location = new URL(address); if (withList) win.putList(); else delete nodes[ext.LIST]; },
    putList() { nodes[ext.LIST] = { parentNode: parent }; if (nodes[ext.PANEL]) nodes[ext.PANEL].nextElementSibling = null; },
    async settle() { for (let i = 0; i < 5; i += 1) { win.changed(); if (win.timer) { const fn = win.timer; win.timer = null; fn(); } await new Promise((r) => setImmediate(r)); } },
    panel: () => nodes[ext.PANEL] || null,
    replacePanel(copy) { copy.remove = () => { delete nodes[copy.id]; }; nodes[copy.id] = copy; },
  };
  return win;
}

test('the panel follows the page as GitHub changes it', async () => {
  const source = ext.sourceUrl('me');
  const win = fakePage('https://github.com/me?tab=repositories', { [source]: file([{ name: 'A', repos: [repo('a')] }]) });
  win.putList();
  ext.start(win);
  await win.settle();
  assert.equal(win.panel().dataset.user, 'me');
  const first = win.panel();
  await win.settle();
  assert.equal(win.panel(), first, 'left alone while nothing changes');
  win.putList();   // GitHub redraws the list (next page, a filter): the panel is put back above it
  await win.settle();
  assert.notEqual(win.panel(), first);
  assert.equal(win.panel().nextElementSibling.parentNode !== undefined, true);
  win.go('https://github.com/me?tab=stars', false);
  await win.settle();
  assert.equal(win.panel(), null);
  win.go('https://github.com/other?tab=repositories');   // a profile without folders
  await win.settle();
  assert.equal(win.panel(), null);
  win.go('https://github.com/ME?tab=repositories');
  await win.settle();
  assert.equal(win.panel().dataset.user, 'me');
  assert.deepEqual(win.fetches, [source, ext.sourceUrl('other')]);
});

test('a slow answer is drawn once, and never on another page', async () => {
  const files = { [ext.sourceUrl('me')]: file([{ name: 'A', repos: [repo('a')] }]) };
  let release;
  const win = fakePage('https://github.com/me?tab=repositories', files);
  win.gate = new Promise((resolve) => { release = resolve; });
  win.putList();
  ext.start(win);
  await win.settle();   // several updates are now waiting for the same answer
  assert.equal(win.panel(), null);
  release();
  await win.settle();
  assert.equal(win.inserts, 1);

  const other = fakePage('https://github.com/me?tab=repositories', files);
  other.gate = new Promise((resolve) => { release = resolve; });
  other.putList();
  ext.start(other);
  await other.settle();
  other.go('https://github.com/someone-else?tab=repositories');   // the visitor moves on before the answer comes
  release();
  await other.settle();
  assert.equal(other.panel(), null);
});

test('a file that is too big stops being downloaded', async () => {
  const chunk = new TextEncoder().encode(' '.repeat(600000));
  let reads = 0;
  let cancelled = false;
  const body = { getReader: () => ({
    read: async () => { reads += 1; return reads > 100 ? { done: true } : { done: false, value: chunk }; },
    cancel: async () => { cancelled = true; } }) };
  const load = ext.makeLoader(async () => ({ ok: true, status: 200, body }));
  assert.equal(await load('me'), null);
  assert.deepEqual([reads, cancelled], [4, true]);
  // A normal file arrives in pieces, even with a letter cut in half between two of them.
  const bytes = new TextEncoder().encode(file([{ name: 'Però', repos: [repo('a')] }]));
  const cut = bytes.indexOf(0xc3) + 1;
  const parts = [bytes.slice(0, cut), bytes.slice(cut)];
  const small = ext.makeLoader(async () => ({ ok: true, status: 200,
    body: { getReader: () => ({ read: async () => (parts.length ? { done: false, value: parts.shift() } : { done: true }) }) } }));
  assert.equal((await small('me'))[0].name, 'Però');
});

test('an old copy of the panel that GitHub brings back is drawn again', async () => {
  const win = fakePage('https://github.com/me?tab=repositories', { [ext.sourceUrl('me')]: file([{ name: 'A', repos: [repo('a')] }]) });
  win.putList();
  ext.start(win);
  await win.settle();
  const real = win.panel();
  const copy = { ...real, listeners: {} };   // same place, same user, but not the one this script made
  win.replacePanel(copy);
  await win.settle();
  assert.notEqual(win.panel(), copy);
  assert.equal(win.inserts, 2);
});
