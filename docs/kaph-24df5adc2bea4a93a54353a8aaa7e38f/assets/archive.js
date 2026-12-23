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
  const root = '/kaph-24df5adc2bea4a93a54353a8aaa7e38f/', local = new Set(["articles/j8cc3081c47b5482e88c57585a5f07747/", "articles/j8cc3081c47b5482e88c57585a5f07747/formatted/", "articles/jc4d66ce69dd045489ca0fbfae6678293/", "articles/jc4d66ce69dd045489ca0fbfae6678293/formatted/", "articles/jcc9117fdd3d24e59a9e66771d6f63554/", "articles/jcc9117fdd3d24e59a9e66771d6f63554/formatted/", "en/articles/j8cc3081c47b5482e88c57585a5f07747/", "en/articles/jc4d66ce69dd045489ca0fbfae6678293/", "en/articles/jcc9117fdd3d24e59a9e66771d6f63554/", "en/summaries/j8cc3081c47b5482e88c57585a5f07747/", "en/summaries/jc4d66ce69dd045489ca0fbfae6678293/", "en/summaries/jcc9117fdd3d24e59a9e66771d6f63554/"]);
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
