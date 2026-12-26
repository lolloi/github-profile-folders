/* GitHub Profile Folders: shows a profile's folders above the list on its Repositories tab.
   It reads profile-folders/folders.json from the profile repository, written by the action.
   Everything in that file is someone else's text: it only ever becomes text, never HTML. */
(function () {
  'use strict';

  const PANEL = 'profile-folders-panel';
  const LIST = 'user-repositories-list';
  const COLORS = {
    blue: '#2f81f7', orange: '#f0883e', purple: '#a371f7', green: '#3fb950',
    red: '#f85149', pink: '#db61a2', yellow: '#c99a16', gray: '#768390',
  };
  const LIMITS = { depth: 4, folders: 200, repos: 3000, bytes: 2000000 };
  const RETRY_AFTER = 60000;   // after a failed request, wait a minute before asking again

  /* The user whose Repositories tab this address is, or null. */
  function profileUser(loc) {
    const match = /^\/([A-Za-z0-9][A-Za-z0-9-]{0,38})\/?$/.exec(loc.pathname);
    if (!match) return null;
    return new URLSearchParams(loc.search).get('tab') === 'repositories' ? match[1] : null;
  }

  function sourceUrl(user) {
    return `https://raw.githubusercontent.com/${user}/${user}/HEAD/profile-folders/folders.json`;
  }

  function clean(value, max) {
    return typeof value === 'string' ? value.replace(/\s+/g, ' ').trim().slice(0, max) : '';
  }

  /* The folders in the file, checked and cut to size; null when there is nothing usable. */
  function parseFolders(text) {
    if (typeof text !== 'string' || text.length > LIMITS.bytes) return null;
    let data;
    try {
      data = JSON.parse(text);
    } catch (error) {
      return null;
    }
    if (!data || data.version !== 1 || !Array.isArray(data.folders)) return null;
    const tree = readFolders(data.folders, 1, { folders: LIMITS.folders, repos: LIMITS.repos });
    return tree.length ? tree : null;
  }

  function readFolders(list, depth, left) {
    const out = [];
    for (const item of list) {
      if (left.folders <= 0) break;
      const name = item && typeof item === 'object' ? clean(item.name, 80) : '';
      if (!name) continue;
      left.folders -= 1;
      const repos = [];
      for (const repo of Array.isArray(item.repos) ? item.repos : []) {
        if (left.repos <= 0) break;
        const ok = repo && typeof repo.name === 'string'
          && /^[A-Za-z0-9._-]{1,100}$/.test(repo.name) && !/^\.+$/.test(repo.name);
        if (!ok) continue;
        left.repos -= 1;
        repos.push({
          name: repo.name,
          description: clean(repo.description, 300),
          language: clean(repo.language, 40),
          stars: Number.isFinite(repo.stars) && repo.stars > 0 ? Math.floor(repo.stars) : 0,
        });
      }
      const folders = depth < LIMITS.depth && Array.isArray(item.folders)
        ? readFolders(item.folders, depth + 1, left) : [];
      const count = repos.length + folders.reduce((sum, folder) => sum + folder.count, 0);
      if (!count) continue;
      const color = Object.prototype.hasOwnProperty.call(COLORS, item.color) ? item.color : 'gray';
      out.push({ name, color, repos, folders, count });
    }
    return out;
  }

  function stars(n) {
    if (n >= 999950) return (n / 1000000).toFixed(1).replace(/\.0$/, '') + 'M';
    return n < 1000 ? String(n) : (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k';
  }

  function make(doc, tag, className, text) {
    const node = doc.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function folderIcon(doc) {
    const ns = 'http://www.w3.org/2000/svg';
    const svg = doc.createElementNS(ns, 'svg');
    svg.setAttribute('class', 'pf-icon');
    svg.setAttribute('viewBox', '0 0 16 16');
    svg.setAttribute('width', '16');
    svg.setAttribute('height', '16');
    svg.setAttribute('aria-hidden', 'true');
    const path = doc.createElementNS(ns, 'path');
    path.setAttribute('d', 'M1.75 1A1.75 1.75 0 0 0 0 2.75v10.5C0 14.216.784 15 1.75 15h12.5A1.75 1.75 0 0 0 16 '
      + '13.25v-8.5A1.75 1.75 0 0 0 14.25 3H7.5a.25.25 0 0 1-.2-.1l-.9-1.2C6.07 1.26 5.55 1 5 1H1.75Z');
    svg.append(path);
    return svg;
  }

  function repoNode(doc, repo, user) {
    const item = make(doc, 'li', 'pf-repo');
    const main = make(doc, 'div', 'pf-main');
    const link = make(doc, 'a', 'pf-link', repo.name);
    link.href = `https://github.com/${user}/${encodeURIComponent(repo.name)}`;
    main.append(link);
    if (repo.description) main.append(make(doc, 'span', 'pf-about', repo.description));
    item.append(main);
    const facts = [repo.language, repo.stars ? '★ ' + stars(repo.stars) : ''].filter(Boolean);
    if (facts.length) item.append(make(doc, 'span', 'pf-facts', facts.join(' · ')));
    return item;
  }

  function folderNode(doc, folder, user, path, open) {
    const key = path.join('\n');
    const node = make(doc, 'details', 'pf-folder');
    node.style.setProperty('--pf-color', COLORS[folder.color]);
    node.open = open.has(key);
    node.addEventListener('toggle', () => {
      if (node.open) open.add(key); else open.delete(key);
    });
    const summary = make(doc, 'summary', 'pf-summary');
    summary.setAttribute('aria-label',
      `${folder.name}, ${folder.count === 1 ? '1 repository' : folder.count + ' repositories'}`);
    summary.append(folderIcon(doc), make(doc, 'span', 'pf-name', folder.name),
      make(doc, 'span', 'pf-count', String(folder.count)));
    const body = make(doc, 'div', 'pf-body');
    for (const inside of folder.folders) body.append(folderNode(doc, inside, user, [...path, inside.name], open));
    if (folder.repos.length) {
      const list = make(doc, 'ul', 'pf-repos');
      for (const repo of folder.repos) list.append(repoNode(doc, repo, user));
      body.append(list);
    }
    node.append(summary, body);
    return node;
  }

  /* `open` remembers which folders are open, so they stay open when GitHub redraws the list. */
  function render(doc, tree, user, open) {
    const panel = make(doc, 'section', 'pf-panel');
    panel.id = PANEL;
    panel.dataset.user = user.toLowerCase();
    panel.setAttribute('aria-label', 'Folders');
    panel.append(make(doc, 'h2', 'pf-title', 'Folders'));
    for (const folder of tree) panel.append(folderNode(doc, folder, user, [folder.name], open));
    return panel;
  }

  /* The text of an answer, or null as soon as it is bigger than the limit: the rest is not downloaded. */
  async function readCapped(answer) {
    if (!answer.body || !answer.body.getReader) return answer.text();
    const reader = answer.body.getReader();
    const decoder = new TextDecoder();
    let text = '';
    let size = 0;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) return text + decoder.decode();
      size += value.byteLength;
      if (size > LIMITS.bytes) {
        Promise.resolve(reader.cancel()).catch(() => {});
        return null;
      }
      text += decoder.decode(value, { stream: true });
    }
  }

  /* One request per profile and page load. After a failure it waits before asking again,
     because the page calls this many times a second while it changes. */
  function makeLoader(fetcher, now = Date.now) {
    const cache = new Map();
    return function load(user) {
      const key = user.toLowerCase();
      const held = cache.get(key);
      if (held && !(held.retryAt && now() >= held.retryAt)) return held.answer;
      const entry = { retryAt: 0 };
      entry.answer = Promise.resolve()
        .then(() => fetcher(sourceUrl(user), { credentials: 'omit' }))
        .then((answer) => (answer.ok ? readCapped(answer) : answer.status === 404 ? '' : Promise.reject(answer.status)))
        .then(parseFolders)
        .catch(() => {
          entry.retryAt = now() + RETRY_AFTER;
          return null;
        });
      cache.set(key, entry);
      return entry.answer;
    };
  }

  function start(win) {
    const doc = win.document;
    const load = makeLoader((url, options) => win.fetch(url, options));
    const opened = new Map();
    const drawn = new WeakSet();   // GitHub can bring back an old copy of the panel, without its listeners
    let waiting = false;

    async function update() {
      const user = profileUser(win.location);
      const list = doc.getElementById(LIST);
      const panel = doc.getElementById(PANEL);
      const key = user && user.toLowerCase();
      if (!user || !list) {
        if (panel) panel.remove();
        return;
      }
      if (panel && drawn.has(panel) && panel.dataset.user === key && panel.nextElementSibling === list) return;
      if (panel) panel.remove();
      const tree = await load(user);
      // The page may have moved on, or another update may have finished, while this one waited.
      const listNow = doc.getElementById(LIST);
      if (!tree || !listNow || profileUser(win.location) !== user || doc.getElementById(PANEL)) return;
      if (!opened.has(key)) opened.set(key, new Set());
      const fresh = render(doc, tree, user, opened.get(key));
      drawn.add(fresh);
      listNow.parentNode.insertBefore(fresh, listNow);
    }

    function soon() {
      if (waiting) return;
      waiting = true;
      win.setTimeout(() => {
        waiting = false;
        update();
      }, 150);
    }

    // GitHub changes pages without reloading them, so watch the page instead of the address.
    new win.MutationObserver(soon).observe(doc.documentElement, { childList: true, subtree: true });
    update();
  }

  const api = { profileUser, sourceUrl, parseFolders, render, makeLoader, stars, start, PANEL, LIST, RETRY_AFTER };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else start(window);
})();
