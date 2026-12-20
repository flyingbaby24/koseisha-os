import path from 'node:path';

const base = 'https://www.jinn-project.com/';
const fullScreen = new Set(['jinnsp-android/index.html', 'kodomo-atlas/index.html']);
const quote = text => text.replaceAll('"', '&quot;');
const attr = (tag, key) => tag.match(new RegExp(`\\b${key}=["']([^"']*)["']`, 'i'))?.[1];

export function routes(file, html) {
  const tags = html.match(/<link\b[^>]*>/gi) || [];
  const absolute = new URL(file, base);
  const canonical = attr(tags.find(tag => attr(tag,'rel') === 'canonical') || '', 'href');
  const alternates = tags.filter(tag => attr(tag,'hreflang') && attr(tag,'rel') === 'alternate').map(tag => ({
    lang:attr(tag,'hreflang'), url:new URL(attr(tag,'href'), absolute).href
  }));
  return {url:canonical ? new URL(canonical,absolute).href : base+file.replace(/index\.html$/,''),alternates};
}

export function sitePage(file, input) {
  if (file.includes('post-template')) return input;
  let html = input.replace(/\s*<!-- company:start -->[\s\S]*?<!-- company:end -->/g, '');
  const en = /<html\b[^>]*lang="en"/i.test(html);
  const {url} = routes(file, html);
  const title = html.match(/<title>([\s\S]*?)<\/title>/i)?.[1].trim();
  if (!title) throw Error(`Missing title on ${file}`);
  const descTag = (html.match(/<meta\b[^>]*>/gi) || []).find(tag => attr(tag,'name') === 'description');
  const description = attr(descTag || '', 'content') || title;
  const prefix = '../'.repeat(file.split('/').length-1);
  const head = [
    `<meta name="jinn-path" content="/${quote(file.replace(/index\.html$/, ''))}">`,
    `<script defer src="${prefix}assets/jinn-events.js"></script>`,
  ];
  if (!/rel="canonical"/.test(html)) head.push(`<link rel="canonical" href="${url}">`);
  const social = {'og:title':title,'og:description':description,'og:type':'website','og:url':url,'og:site_name':'Jinn Project LLC','og:image':base+'assets/img/og-jinn-project.jpg'};
  for (const [key,value] of Object.entries(social)) {
    if (!html.includes(`property="${key}"`)) head.push(`<meta property="${key}" content="${quote(value)}">`);
  }
  if (!html.includes('name="twitter:card"')) head.push('<meta name="twitter:card" content="summary_large_image">');
  if (!html.includes('application/ld+json')) {
    const text = s => s.replaceAll('&amp;','&').replaceAll('&quot;','"').replaceAll('&#39;',"'");
    const data = {'@context':'https://schema.org','@type':'WebPage',url,name:text(title),description:text(description),inLanguage:en?'en':'ja',isPartOf:{'@id':base+'#website'}};
    head.push(`<script type="application/ld+json">${JSON.stringify(data).replaceAll('<','\\u003c')}</script>`);
  }
  const wrap = content => `\n<!-- company:start -->\n${content}\n<!-- company:end -->`;
  if (!fullScreen.has(file)) {
    head.push(`<link rel="stylesheet" href="${prefix}assets/company-links.css">`);
    const home = prefix+(en?'index.html':'index-ja.html');
    const labels = en ? ['Activities','Research','Company','Contact'] : ['活動一覧','研究・論文','法人概要','お問い合わせ'];
    const items = ['projects','research','about','contact'].map((hash,i)=>`<a href="${home}#${hash}">${labels[i]}</a>`);
    const tipsLink = english => `<a href="${prefix}support/${english ? '' : 'index-ja.html'}">${english ? 'Support / Tips' : '任意の支援（Tips）'}</a>`;
    // Some sections already supply a Tips link in their own footer.
    const footer = html.match(/<footer\b[^>]*>[\s\S]*?<\/footer>/i)?.[0] || '';
    const hasTips = footer.includes(`href="${prefix}support/`);
    if (!file.startsWith('support/') && !hasTips) items.push(tipsLink(en));
    let nav = `<nav class="company-links" aria-label="${en?'Jinn Project directory':'Jinn Project 活動案内'}"><a href="${home}">Jinn Project LLC</a>${items.join('')}</nav>`;
    if (file.startsWith('research/stratagems/')) {
      const enNav = `<nav class="company-links" lang="en" aria-label="Jinn Project directory"><a href="${prefix}index.html">Jinn Project LLC</a>${['Projects','Research','Company','Contact'].map((name,i)=>`<a href="${prefix}index.html#${['projects','research','about','contact'][i]}">${name}</a>`).join('')}${tipsLink(true)}</nav>`;
      nav = `<div class="atlas-company">${nav.replace('<nav ','<nav lang="ja" ')}${enNav}</div>`;
    }
    html = html.replace('</footer>', '</footer>'+wrap(nav));
  }
  return head.length ? html.replace(/\s*<\/head>/,wrap(head.join('\n'))+'\n</head>') : html;
}
