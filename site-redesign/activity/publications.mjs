const base = 'https://www.jinn-project.com/';
const directory = base + 'research/publications/';
const orcid = 'https://orcid.org/0009-0008-6292-2429';
const authorId = base + '#hitoshi-akimoto';
const escape = value => value.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');

const kinds = {
  article: ['ScholarlyArticle', 'Article', '論文'],
  preprint: ['ScholarlyArticle', 'Preprint', 'プレプリント'],
  dataset: ['Dataset', 'Dataset', 'データセット'],
  physicalobject: ['CreativeWork', 'Physical object', '物理的資料'],
  report: ['Report', 'Report', '報告書'],
  technicalnote: ['TechArticle', 'Technical note', '技術ノート'],
  other: ['CreativeWork', 'Other publication', 'その他の出版物'],
};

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
    const [type, enKind, jaKind] = kinds[record.kind];
    const doiUrl = 'https://doi.org/' + record.doi;
    const author = {'@type':'Person', name:record.author};
    if (record.orcid) author.sameAs = 'https://orcid.org/' + record.orcid;
    const source = escape(record.repository);
    entries.push(`<li><p class="record-meta"><time datetime="${record.date}">${record.date}</time> · ${source} · ${t(enKind,jaKind)}</p>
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
