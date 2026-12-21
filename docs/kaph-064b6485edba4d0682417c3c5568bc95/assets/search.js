// Full-text search over a sharded index. Nothing is loaded until a query is made:
// docs.json (titles and dates) -> only the index shards the query needs -> the
// article pages of the results being shown, to confirm the phrase and cut a snippet.
(() => {
  const root = new URL('../', document.currentScript.src);
  const editionSelect = document.getElementById('f-edition');
  const routes = {
    original: ['', 'articles/', ''], formatted: ['', 'articles/', 'formatted/'],
    edited: ['edited-index/', 'articles/', 'edited/'], english: ['en/', 'en/articles/', ''],
    abstract: ['en/abstract-index/', 'en/summaries/', '']
  };
  const requested = new URLSearchParams(location.search).get('edition');
  const edition = Object.hasOwn(routes, requested) ? requested : (location.pathname.includes('/en/search/') ? 'english' : 'original');
  editionSelect.value = edition;
  const [index, prefix, suffix] = routes[edition];
  const base = new URL(index, root);
  const articleURL = id => new URL(prefix + id + '/' + suffix, root);
  const form = document.querySelector('.ka-search');
  const input = document.getElementById('q');
  const topicSelect = document.getElementById('f-topic');
  const yearSelect = document.getElementById('f-year');
  const status = document.getElementById('search-status');
  const list = document.getElementById('search-results');
  const more = document.getElementById('search-more');
  const PAGE = 10;
  const shardCache = new Map();
  const textCache = new Map();
  let docsPromise;
  let run = 0;

  const norm = s => s.normalize('NFKC').toLowerCase();
  const isCjk = ch => { const c = ch.codePointAt(0); return (c >= 0x3040 && c <= 0x30ff) || (c >= 0x3400 && c <= 0x9fff) || c === 0x3005 || c === 0xff70 || (c >= 0xf900 && c <= 0xfaff); };
  const isWord = ch => /[a-z0-9]/.test(ch);
  const esc = s => s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const say = (ja, en) => (window.kaLang && window.kaLang() === 'en' ? en : ja);

  // Mirrors terms_of() in archive/tools/build_site.py.
  function segments(text) {
    const out = []; let kind = null; let buf = [];
    const flush = () => { if (buf.length) out.push({ kind, text: buf.join('') }); buf = []; kind = null; };
    for (const ch of Array.from(norm(text))) {
      const k = isWord(ch) ? 'word' : isCjk(ch) ? 'cjk' : null;
      if (k !== kind) flush();
      if (k) { kind = k; buf.push(ch); }
    }
    flush();
    return out;
  }
  function shardOf(term, shards) {
    let h = 0x811c9dc5;
    for (const ch of Array.from(term).slice(0, 2)) h = Math.imul(h ^ ch.codePointAt(0), 0x01000193) >>> 0;
    return h % shards;
  }
  const docs = () => (docsPromise ||= fetch(new URL('data/search/docs.json', base)).then(r => { if (!r.ok) throw Error(r.status); return r.json(); }));
  function shard(n) {
    if (!shardCache.has(n)) shardCache.set(n, fetch(new URL(`data/search/idx/${String(n).padStart(3, '0')}.json`, base)).then(r => r.json()));
    return shardCache.get(n);
  }
  const decode = deltas => { const out = new Array(deltas.length); let v = 0; for (let i = 0; i < deltas.length; i++) { v += deltas[i]; out[i] = v; } return out; };
  const intersect = (a, b) => { const s = new Set(b); return a.filter(x => s.has(x)); };

  async function postings(segment, meta) {
    if (segment.kind === 'word') {
      if (segment.text.length < 2) return null;
      const data = await shard(shardOf(segment.text, meta.shards));
      const found = new Set();
      for (const key of Object.keys(data)) if (key.startsWith(segment.text)) decode(data[key]).forEach(n => found.add(n));
      return [...found];
    }
    const chars = Array.from(segment.text);
    if (chars.length < 2) return null; // a single kana/kanji is checked against titles and text only
    let result = null;
    for (let i = 0; i < chars.length - 1; i++) {
      const term = chars[i] + chars[i + 1];
      const data = await shard(shardOf(term, meta.shards));
      const numbers = data[term] ? decode(data[term]) : [];
      result = result ? intersect(result, numbers) : numbers;
      if (!result.length) break;
    }
    return result;
  }

  function articleText(id) {
    if (!textCache.has(id)) {
      textCache.set(id, fetch(articleURL(id)).then(r => r.text()).then(html => {
        const body = new DOMParser().parseFromString(html, 'text/html').getElementById('article-body');
        body.querySelectorAll('p,h1,h2,h3,h4,li,br,blockquote,figcaption').forEach(el => el.append('\n'));
        return body.textContent.replace(/\s*\n\s*/g, '\n').trim();
      }));
    }
    return textCache.get(id);
  }

  function snippet(text, tokens) {
    const lower = text.toLowerCase();
    let at = -1; let len = 0;
    for (const token of tokens) { const i = lower.indexOf(token); if (i >= 0 && (at < 0 || i < at)) { at = i; len = token.length; } }
    if (at < 0) return esc(text.slice(0, 110)) + '…';
    const start = Math.max(0, at - 40); const end = Math.min(text.length, at + len + 80);
    let out = esc(text.slice(start, end));
    for (const token of tokens) out = out.replace(new RegExp(token.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'), m => `<mark>${m}</mark>`);
    return (start ? '…' : '') + out + (end < text.length ? '…' : '');
  }

  async function search(append) {
    const mine = append ? run : ++run;
    const query = input.value.trim();
    const topic = topicSelect.value === '' ? null : Number(topicSelect.value);
    const year = yearSelect.value;
    if (!append) { list.innerHTML = ''; search.offset = 0; search.shown = 0; more.hidden = true; }
    if (!query && topic === null && !year) { status.textContent = ''; return; }
    status.textContent = say('検索中…', 'Searching…');
    let meta;
    try { meta = await docs(); } catch (e) { status.textContent = say('索引を読み込めませんでした。', 'The index could not be loaded.'); return; }
    if (!append) {
      const tokens = norm(query).split(/\s+/).filter(Boolean);
      let candidates = null;
      for (const token of tokens) {
        for (const segment of segments(token)) {
          const found = await postings(segment, meta);
          if (found) candidates = candidates ? intersect(candidates, found) : found;
        }
      }
      if (candidates === null) candidates = meta.docs.map((_, i) => i);
      candidates = candidates.filter(n => {
        const d = meta.docs[n];
        return (topic === null || d[3].includes(topic)) && (!year || String(d[2]).startsWith(year));
      });
      // Newest first; a title match is listed before a text-only match. No popularity signal exists.
      const inTitle = n => tokens.length && tokens.every(t => norm(meta.docs[n][1]).includes(t)) ? 0 : 1;
      candidates.sort((a, b) => inTitle(a) - inTitle(b) || meta.docs[b][2] - meta.docs[a][2]);
      search.state = { tokens, candidates };
    }
    if (mine !== run) return;
    const { tokens, candidates } = search.state;
    let added = 0;
    while (search.offset < candidates.length && added < PAGE) {
      const batch = candidates.slice(search.offset, search.offset + PAGE);
      search.offset += batch.length;
      const texts = await Promise.all(batch.map(n => (tokens.length ? articleText(meta.docs[n][0]).catch(() => '') : Promise.resolve(''))));
      if (mine !== run) return;
      batch.forEach((n, i) => {
        const [id, title, date, topicIdx, conceptIdx] = meta.docs[n];
        const labels = norm(topicIdx.map(t => meta.topics[t].slice(1).join(' ')).concat(conceptIdx.map(c => meta.concepts[c].slice(1).flat().join(' '))).join(' '));
        const body = norm(texts[i]); const head = norm(title);
        const ok = tokens.every(t => body.includes(t) || head.includes(t) || labels.includes(t) || String(date).startsWith(t));
        if (!ok) return; // bigram candidates that do not contain the exact phrase
        const byLabel = tokens.filter(t => !body.includes(t) && !head.includes(t) && labels.includes(t));
        const d = String(date); const iso = `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6)}`;
        const names = topicIdx.map(t => esc(say(meta.topics[t][1], meta.topics[t][2]))).join(' · ');
        const li = document.createElement('li');
        li.innerHTML = `<a href="${articleURL(id)}">${esc(title)}</a><span class="ka-meta"><time datetime="${iso}">${iso}</time>${names ? ' · ' + names : ''}${byLabel.length ? ' · ' + say('テーマ・概念に一致', 'matched by topic or concept') : ''}</span>${tokens.length ? `<p>${snippet(texts[i], tokens)}</p>` : ''}`;
        list.append(li); added++; search.shown++;
      });
    }
    const done = search.offset >= candidates.length;
    more.hidden = done;
    status.textContent = search.shown
      ? say(`${search.shown} 件を表示${done ? '' : '（続きがあります）'}`, `Showing ${search.shown} result${search.shown === 1 ? '' : 's'}${done ? '' : ' (more available)'}`)
      : say('一致する記事はありません。', 'No matching articles.');
  }

  form.addEventListener('submit', event => {
    event.preventDefault();
    const params = new URLSearchParams();
    params.set('edition', editionSelect.value);
    if (input.value.trim()) params.set('q', input.value.trim());
    if (topicSelect.value) params.set('topic', topicSelect.value);
    if (yearSelect.value) params.set('year', yearSelect.value);
    const lang = new URLSearchParams(location.search).get('lang');
    if (lang) params.set('lang', lang);
    if (editionSelect.value !== edition) { location.search = params.toString(); return; }
    history.replaceState(null, '', params.size ? `?${params}` : location.pathname);
    search(false);
  });
  [editionSelect, topicSelect, yearSelect].forEach(el => el.addEventListener('change', () => form.requestSubmit()));
  more.addEventListener('click', () => search(true));
  input.removeAttribute('required');
  const params = new URLSearchParams(location.search);
  input.value = params.get('q') || '';
  if (params.get('topic')) topicSelect.value = params.get('topic');
  if (params.get('year')) yearSelect.value = params.get('year');
  if (input.value || topicSelect.value || yearSelect.value) search(false);
})();
