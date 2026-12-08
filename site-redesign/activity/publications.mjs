const base = 'https://www.jinn-project.com/';
const directory = base + 'research/publications/';
const orcid = 'https://orcid.org/0009-0008-6292-2429';
const authorId = base + '#hitoshi-akimoto';
const escape = value => value.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');

const kinds = {
  whitepaper: ['TechArticle', 'Technical White Paper', '技術白書'],
  article: ['ScholarlyArticle', 'Article', '論文'],
  preprint: ['ScholarlyArticle', 'Preprint', 'プレプリント'],
  dataset: ['Dataset', 'Dataset', 'データセット'],
  physicalobject: ['CreativeWork', 'Physical object', '物理的資料'],
  report: ['Report', 'Report', '報告書'],
  technicalnote: ['TechArticle', 'Technical note', '技術ノート'],
  other: ['CreativeWork', 'Other publication', 'その他の出版物'],
};

const titleOf = (r, lang) => lang === 'ja' ? r.titleJa : r.title;
const kindOf = (r, lang) => kinds[r.kind][lang === 'ja' ? 2 : 1];
const doiLink = r => 'https://doi.org/' + r.doi;
const recordLink = (r, lang) => 'research/publications/' + (lang === 'ja' ? 'index-ja.html' : '') + '#' + r.id;
const citation = (r, lang) => `${r.author} (${r.date.slice(0,4)}). ${titleOf(r,lang)} (v${r.version}). ${r.repository}. ${doiLink(r)}`;

export function paperSchema(r, lang) {
  return {
    '@type': kinds[r.kind][0], '@id': doiLink(r), url: doiLink(r), sameAs: r.url,
    name: r.title, alternateName: r.titleJa, headline: titleOf(r,lang),
    identifier: r.doi, datePublished: r.date, version: r.version, genre: kinds[r.kind][1],
    author: {'@type':'Person','@id':authorId,name:r.author,sameAs:'https://orcid.org/'+r.orcid,
      affiliation:{'@type':'Organization','@id':base+'#organization',name:r.affiliation}},
    inLanguage: r.languages, license: r.license, keywords: r.keywords,
    description: [...r.summary[lang],r.scope[lang]].join(' '),
    creditText: citation(r,lang)
  };
}

export function paperLink(r, lang) {
  const label = lang === 'ja' ? '技術白書・検証補足資料' : 'White paper & verification materials';
  return `<a class="text-link" href="${escape(recordLink(r,lang))}">${escape(label)} · v${escape(r.version)}</a>`;
}

export function paperCard(r, lang) {
  return `<aside class="paper-card">
<p class="record-meta">${kindOf(r,lang)} · v${escape(r.version)} · ${escape(r.date)}</p>
<h4>${escape(titleOf(r,lang))}</h4>
<p>${escape(r.summary[lang][0])}</p>
<div class="resource-links">${paperLink(r,lang)}<a class="text-link" href="${escape(doiLink(r))}">DOI ${escape(r.doi)}</a></div>
</aside>`;
}

function paperEntry(r, lang) {
  const ja = lang === 'ja';
  const stats = ja
    ? `設計思想${r.commitments}項目 · 設計原則${r.principles}項目 · ADR ${r.adrs}件 · 各版 図${r.figures}点・表${r.tables}点`
    : `${r.commitments} commitments · ${r.principles} principles · ${r.adrs} ADRs · ${r.figures} figures and ${r.tables} tables per edition`;
  return `<li data-jinn-view="research" data-jinn-content="doi-${escape(r.doi)}" class="paper-entry" id="${escape(r.id)}">
<p class="record-meta"><time datetime="${r.date}">${r.date}</time> · ${escape(r.repository)} · <strong>${kindOf(r,lang)}</strong> · v${escape(r.version)}</p>
<h2><a href="${escape(doiLink(r))}">${escape(titleOf(r,lang))}</a></h2>
<p lang="${ja?'en':'ja'}">${escape(ja?r.title:r.titleJa)}</p>
<p>${escape(r.author)} · ${escape(r.affiliation)} <span class="record-doi">DOI ${escape(r.doi)}</span></p>
<div class="paper-body">${r.summary[lang].map(s=>`<p>${escape(s)}</p>`).join('\n')}
<p>${escape(stats)}</p><p>${escape(r.scope[lang])}</p></div>
<div class="resource-links"><a class="text-link" href="${escape(r.url)}">${ja?'Zenodoで日英PDF・検証補足資料を読む':'Read both editions and the supplement on Zenodo'}</a>
<a class="text-link" href="${escape(r.license)}">CC BY 4.0</a></div>
<details class="paper-body"><summary>${ja?'推奨引用形式とキーワード':'Suggested citation and keywords'}</summary>
<p>${escape(citation(r,lang))}</p><p lang="en">${escape(r.keywords.join(' · '))}</p></details></li>`;
}

export function renderPublications(records, lang) {
  const ja = lang === 'ja';
  const t = (en, jp) => ja ? jp : en;
  const home = '../../' + t('','index-ja.html');
  const file = t('','index-ja.html');
  const url = directory + file;
  const name = t('Research records','研究資料一覧');
  const description = t('Browse Jinn Project research papers, datasets and material studies by publication date. Each entry links to the deposited version and its author credit.',
    '合同会社Jinn Projectの論文、データセット、素材の研究記録を公開日順に掲載しています。原題と登録著者名から、各資料の公開版をDOIで確認できます。');
  const entries = [];
  const works = records.map(record => {
    if (record.kind === 'whitepaper') {
      entries.push(paperEntry(record,lang));
      return paperSchema(record,lang);
    }
    const [type, enKind, jaKind] = kinds[record.kind];
    const doiUrl = 'https://doi.org/' + record.doi;
    const author = {'@type':'Person', name:record.author};
    if (record.orcid) author.sameAs = 'https://orcid.org/' + record.orcid;
    const source = escape(record.repository);
    entries.push(`<li data-jinn-view="research" data-jinn-content="doi-${escape(record.doi)}"><p class="record-meta"><time datetime="${record.date}">${record.date}</time> · ${source} · ${t(enKind,jaKind)}</p>
<h2><a href="${escape(doiUrl)}" lang="en">${escape(record.title)}</a></h2>
<p>${escape(record.author)} <span class="record-doi">DOI ${escape(record.doi)}</span></p></li>`);
    return {'@type':type,'@id':doiUrl,url:doiUrl,name:record.title,datePublished:record.date,identifier:record.doi,author};
  });
  const graph = {'@context':'https://schema.org','@graph':[
    {'@type':'Person','@id':authorId,name:'Hitoshi Akimoto',alternateName:'秋元仁',sameAs:[orcid],worksFor:{'@id':base+'#organization'}},
    {'@type':'Organization','@id':base+'#organization',name:'Jinn Project LLC',alternateName:'合同会社Jinn Project',url:base},
    {'@type':'CollectionPage','@id':url,url,name,description,inLanguage:lang,about:{'@id':authorId},isPartOf:{'@id':base+'#website'},mainEntity:{'@type':'ItemList',numberOfItems:works.length,itemListElement:works.map((work,i)=>({'@type':'ListItem',position:i+1,item:work}))}}
  ]};
  return `<!doctype html>
<html lang="${lang}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${name} · Jinn Project</title><meta name="description" content="${escape(description)}">
<link rel="canonical" href="${url}"><link rel="alternate" hreflang="en" href="${directory}"><link rel="alternate" hreflang="ja" href="${directory}index-ja.html"><link rel="alternate" hreflang="x-default" href="${directory}">
<link rel="icon" href="../../favicon.ico"><link rel="stylesheet" href="../../assets/site.css">
<script type="application/ld+json">${JSON.stringify(graph).replaceAll('<','\\u003c')}</script>
</head><body class="corporate"><a class="skip-link" href="#main">${t('Skip to content','本文へ移動')}</a>
<header class="site-header"><div class="header-inner"><a class="brand" href="${home}">Jinn Project</a>
<nav class="lang-switch" aria-label="${t('Language','言語')}"><a href="./" lang="en" hreflang="en"${ja?'':' aria-current="page"'}>EN</a><span>/</span><a href="index-ja.html" lang="ja" hreflang="ja"${ja?' aria-current="page"':''}>日本語</a></nav></div></header>
<main id="main" class="wrap record-index"><h1>${name}</h1>
<p>${description}</p><p>${t('Researcher','研究者')} · <a class="text-link" href="${orcid}">${t('Hitoshi Akimoto','秋元仁')} (ORCID)</a> · ${t('Jinn Project LLC','合同会社Jinn Project')}</p>
<nav class="resource-links" aria-label="${t('Explore other activities','関連する活動へ')}"><a class="text-link" href="${home}#node-publications">${t('Project connections','プロジェクト相関図')}</a><a class="text-link" href="${home}#culture">${t('Music and moving image','音楽・映像')}</a><a class="text-link" href="${home}#projects">${t('All activities','活動一覧')}</a></nav>
<ol class="record-list">${entries.join('\n')}</ol></main><footer></footer></body></html>\n`;
}
