// Knowledge Archive: interface language and copy-to-clipboard. No tracking, no storage beyond the language choice.
(() => {
  const root = document.documentElement;
  const current = () => (root.dataset.ui === 'en' ? 'en' : 'ja');
  const apply = lang => {
    if (lang === 'en') root.dataset.ui = 'en'; else delete root.dataset.ui;
    document.querySelectorAll('[data-ui-lang]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.uiLang === lang)));
    document.querySelectorAll('option[data-ja]').forEach(o => { o.textContent = o.dataset[lang]; });
    document.querySelectorAll('a[data-home-en]').forEach(a => { a.href = lang === 'en' ? a.dataset.homeEn : a.dataset.homeJa; });
    document.dispatchEvent(new CustomEvent('ka:lang', { detail: lang }));
  };
  document.querySelectorAll('[data-ui-lang]').forEach(button => button.addEventListener('click', () => {
    try { localStorage.setItem('ka-ui', button.dataset.uiLang); } catch (e) { /* private mode */ }
    apply(button.dataset.uiLang);
  }));
  apply(current());
  window.kaLang = current;

  document.querySelectorAll('[data-copy]').forEach(button => button.addEventListener('click', async () => {
    const text = document.querySelector(button.dataset.copy).textContent;
    try {
      await navigator.clipboard.writeText(text);
    } catch (e) {
      const range = document.createRange();
      range.selectNodeContents(document.querySelector(button.dataset.copy));
      getSelection().removeAllRanges(); getSelection().addRange(range);
      document.execCommand('copy');
    }
    const label = button.innerHTML;
    button.textContent = current() === 'en' ? button.dataset.doneEn : button.dataset.doneJa;
    setTimeout(() => { button.innerHTML = label; }, 1800);
  }));
})();

;(() => {
  const root = '/kaph-cb0dac7b8a1546d1b93cb5f45afa17a2/', local = new Set(["articles/j3244ead5411e4cb39bd7c50aa8283909/", "articles/j3244ead5411e4cb39bd7c50aa8283909/formatted/", "articles/j3db8759689de43419f68e1d89254699d/", "articles/j3db8759689de43419f68e1d89254699d/formatted/", "articles/j8bbdd2562add45bba21796bf99cf0a9c/", "articles/j8bbdd2562add45bba21796bf99cf0a9c/formatted/", "articles/ja592f677d01e4325b7b516ea8e8da34d/", "articles/ja592f677d01e4325b7b516ea8e8da34d/formatted/", "articles/jc851dc2a57704fc59a9051b0ce200190/", "articles/jc851dc2a57704fc59a9051b0ce200190/formatted/", "articles/jea246a3c2846496c86983adbe2f865f6/", "articles/jea246a3c2846496c86983adbe2f865f6/formatted/", "en/articles/j3244ead5411e4cb39bd7c50aa8283909/", "en/articles/j3db8759689de43419f68e1d89254699d/", "en/articles/j8bbdd2562add45bba21796bf99cf0a9c/", "en/articles/ja592f677d01e4325b7b516ea8e8da34d/", "en/articles/jc851dc2a57704fc59a9051b0ce200190/", "en/articles/jea246a3c2846496c86983adbe2f865f6/", "en/summaries/j3244ead5411e4cb39bd7c50aa8283909/", "en/summaries/j3db8759689de43419f68e1d89254699d/", "en/summaries/j8bbdd2562add45bba21796bf99cf0a9c/", "en/summaries/ja592f677d01e4325b7b516ea8e8da34d/", "en/summaries/jc851dc2a57704fc59a9051b0ce200190/", "en/summaries/jea246a3c2846496c86983adbe2f865f6/"]);
  if (!location.pathname.startsWith(root)) return;
  for (const el of document.querySelectorAll('a[href],link[rel="alternate"][href]')) {
    const link = new URL(el.href, document.baseURI);
    if (link.origin !== location.origin || !link.pathname.startsWith(root)) continue;
    const path = link.pathname.slice(root.length);
    if (local.has(path) || path.startsWith('media/') || path.startsWith('assets/')) continue;
    link.pathname = '/archive/' + path;
    el.href = link.href;
  }
})();
