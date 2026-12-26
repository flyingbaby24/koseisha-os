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
  const root = '/kaph-bd9448612097415d9d5402a886061525/', local = new Set(["articles/j12f2431528aa46b8ba881637a22152ba/", "articles/j12f2431528aa46b8ba881637a22152ba/formatted/", "articles/j41ee9b7773214e57b785a1f46b4e975d/", "articles/j41ee9b7773214e57b785a1f46b4e975d/formatted/", "articles/j4a26108a1850409e906651acbfb3fc72/", "articles/j4a26108a1850409e906651acbfb3fc72/formatted/", "articles/j52eb380cecc948d884d6e3373639a21b/", "articles/j52eb380cecc948d884d6e3373639a21b/formatted/", "articles/j7d4c170da11546ec87016d9e838cb06d/", "articles/j7d4c170da11546ec87016d9e838cb06d/formatted/", "articles/j806556169106479898150084a9724444/", "articles/j806556169106479898150084a9724444/formatted/", "articles/jb206fcfd7c004a649655f5a35b900688/", "articles/jb206fcfd7c004a649655f5a35b900688/formatted/", "articles/jbdda49d8d4b2447bb4453004bebe7540/", "articles/jbdda49d8d4b2447bb4453004bebe7540/formatted/", "articles/jde8fca12b2c54994930a673518e6cfcd/", "articles/jde8fca12b2c54994930a673518e6cfcd/formatted/", "en/articles/j12f2431528aa46b8ba881637a22152ba/", "en/articles/j41ee9b7773214e57b785a1f46b4e975d/", "en/articles/j4a26108a1850409e906651acbfb3fc72/", "en/articles/j52eb380cecc948d884d6e3373639a21b/", "en/articles/j7d4c170da11546ec87016d9e838cb06d/", "en/articles/j806556169106479898150084a9724444/", "en/articles/jb206fcfd7c004a649655f5a35b900688/", "en/articles/jbdda49d8d4b2447bb4453004bebe7540/", "en/articles/jde8fca12b2c54994930a673518e6cfcd/", "en/summaries/j12f2431528aa46b8ba881637a22152ba/", "en/summaries/j41ee9b7773214e57b785a1f46b4e975d/", "en/summaries/j4a26108a1850409e906651acbfb3fc72/", "en/summaries/j52eb380cecc948d884d6e3373639a21b/", "en/summaries/j7d4c170da11546ec87016d9e838cb06d/", "en/summaries/j806556169106479898150084a9724444/", "en/summaries/jb206fcfd7c004a649655f5a35b900688/", "en/summaries/jbdda49d8d4b2447bb4453004bebe7540/", "en/summaries/jde8fca12b2c54994930a673518e6cfcd/"]);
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
