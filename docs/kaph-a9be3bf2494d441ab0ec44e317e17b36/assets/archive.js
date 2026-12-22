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
  const root = '/kaph-a9be3bf2494d441ab0ec44e317e17b36/', local = new Set(["articles/j0d42c7a27a044d11977fa4f86ffdb018/", "articles/j0d42c7a27a044d11977fa4f86ffdb018/formatted/", "articles/jec61b72ba1cf46b283882c80e4517acb/", "articles/jec61b72ba1cf46b283882c80e4517acb/formatted/", "articles/jf84bf8083e9d4b0bb1d2753cbd8e14d2/", "articles/jf84bf8083e9d4b0bb1d2753cbd8e14d2/formatted/", "en/articles/j0d42c7a27a044d11977fa4f86ffdb018/", "en/articles/jec61b72ba1cf46b283882c80e4517acb/", "en/articles/jf84bf8083e9d4b0bb1d2753cbd8e14d2/", "en/summaries/j0d42c7a27a044d11977fa4f86ffdb018/", "en/summaries/jec61b72ba1cf46b283882c80e4517acb/", "en/summaries/jf84bf8083e9d4b0bb1d2753cbd8e14d2/"]);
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
