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

;(()=>{
 const m=/^\/archive\/(en\/)?articles\/(n[0-9a-f]{12})\/?(?:\/index\.html)?$/.exec(location.pathname)
 if(!m||!["n0195463ee9ad","n042aa4b68a99","n0ce6d4e4453c","n1623578a5eb3","n27126e728288","n2d5ec3c7c20e","n306756bd5c40","n345d653415ba","n3563e15f371f","n3a729a75ecb4","n4497980ebe4c","n44a6dff0104f","n4cb50d3c7e3b","n4ffdfa0dbd01","n63331c1f07df","n641329ae9f9c","n6af577354bf7","n7cd4258430e5","n9e13b9506ee9","na63dbc782dff","nb3fd43ae54bb","nb3fffb8aecfb","nbbbf66074e41","nc10e120e7c1e","nc41ac3c605f9","nc5456b724bde","nc734353a4820","nd405bd1f9c83","nd6ff1d62082b","nd80e78bee4bb","ndd3209678474","ne25feb7183b2","ne5703fbb1780","ne9f9ac4580c1","nead160c3f94b","neeaa7bae8722","nf135ee8eac92","nf371e897b29d","nf7d086b3cf62","nfe51001f67fa"].includes(m[2])||document.getElementById('fiction-return'))return
 const h=document.querySelector('h1');if(!h)return
 const a=document.createElement('a');a.id='fiction-return'
 a.href='/fiction/works/'+m[2]+(m[1]?'/':'/index-ja.html')
 a.textContent=m[1]?'Read in Fiction Archive →':'Fiction Archive で読む →'
 h.insertAdjacentElement('afterend',a)
})()

;(() => {
  const root = '/kaph-36c9194cb1f9444e9496928928ff6f00/', local = new Set(["articles/j4d36456177be458f96d39a659759dd93/", "articles/j4d36456177be458f96d39a659759dd93/formatted/", "articles/j58be968f6e9b43f6bc0c00bd44846de3/", "articles/j58be968f6e9b43f6bc0c00bd44846de3/formatted/", "articles/j67e333099e0444bf973ca4f0e59216e3/", "articles/j67e333099e0444bf973ca4f0e59216e3/formatted/", "articles/j73c4ba5a7f4649859ddeee8fb64a63b9/", "articles/j73c4ba5a7f4649859ddeee8fb64a63b9/formatted/", "articles/jd9288b1559a345aa9db624a40a241838/", "articles/jd9288b1559a345aa9db624a40a241838/formatted/", "articles/jdb58accb05b94baa8b907be17560159e/", "articles/jdb58accb05b94baa8b907be17560159e/formatted/", "en/articles/j4d36456177be458f96d39a659759dd93/", "en/articles/j58be968f6e9b43f6bc0c00bd44846de3/", "en/articles/j67e333099e0444bf973ca4f0e59216e3/", "en/articles/j73c4ba5a7f4649859ddeee8fb64a63b9/", "en/articles/jd9288b1559a345aa9db624a40a241838/", "en/articles/jdb58accb05b94baa8b907be17560159e/", "en/summaries/j4d36456177be458f96d39a659759dd93/", "en/summaries/j58be968f6e9b43f6bc0c00bd44846de3/", "en/summaries/j67e333099e0444bf973ca4f0e59216e3/", "en/summaries/j73c4ba5a7f4649859ddeee8fb64a63b9/", "en/summaries/jd9288b1559a345aa9db624a40a241838/", "en/summaries/jdb58accb05b94baa8b907be17560159e/"]);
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
