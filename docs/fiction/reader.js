'use strict'
const {books:B,legacy:L,groups:G,search:ALL}=window.LIB
const byId={},$=id=>document.getElementById(id),esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const arr=Object.values(B).sort((a,b)=>b.date.localeCompare(a.date)).concat(Object.values(L).sort((a,b)=>b.date.localeCompare(a.date)))
for(const b of Object.values(B))for(const e of b.episodes)byId[e.id]=[b,e]
const own=(a,k)=>Object.hasOwn(a,k)
const txt=s=>String(s).normalize('NFKC').toLowerCase().replace(/\s+/g,'')
const oldPlain={}
for(const w of Object.values(L))oldPlain[w.id]=txt(w.pages.ja.html.replace(/<[^>]+>/g,'')+w.pages.en.html.replace(/<[^>]+>/g,''))
let lang='ja',view='shelf',id='',anchor='',page=0
const T=(a,b)=>lang==='ja'?a:b, path=(v,i='',k='',l=lang)=>'#/'+[l,v,i,k].filter(Boolean).map(encodeURIComponent).join('/')
const link=(p,t,c='')=>`<a class="${c}" href="${p}">${t}</a>`
const tag=(a,c='badge')=>`<span class="${c}">${esc(a)}</span>`
const name=w=>w.episodes?T(w.title,w.en):w[lang],series=s=>({s0780j:T('未来人シリーズ','The Man from the Future'),parenting:T('育児シリーズ','The Parenting Series'),marriage:T('婚活シリーズ','The Marriage-Seeking Series')})[s]
const count=w=>w.episodes?w.episodes.length+T('話',' episodes'):T('日英版','JA · EN')
const child=(w,n=1)=>path('read',w.episodes?w.episodes[n-1].id:w.id)
const state=w=>w.status_original?T(w.status_original,w.status_original==='連載中'?'Ongoing':'Complete'):T('既存版','Existing edition')
const wait=()=>T('日英版','JA · EN')
const info=rows=>'<dl>'+rows.filter(v=>v[1]!=null&&v[1]!=='').map(([k,v])=>`<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')+'</dl>'
const trail=xs=>`<div class="crumb">${[link(path('shelf'),T('書架','Library')),...xs].join('<span>›</span>')}</div>`
const opt=(k,v,sel)=>`<option value="${esc(k)}" ${sel===k?'selected':''}>${esc(v)}</option>`
const num=i=>String(i).padStart(2,'0')
const pref=(k,d='')=>{try{return localStorage.getItem('fa.reader.'+k)||d}catch{return d}}
function remember(k,x){try{localStorage.setItem('fa.reader.'+k,x)}catch{}}
const filters={shelf:{q:'',mode:''},find:{q:'',mode:''}}
function header(){
 document.documentElement.lang=lang
 const nav=[['shelf',T('書架','Library')],['series',T('シリーズ','Series')],['find',T('横断検索','Search')]]
 $('mast').innerHTML=`<div class="row">${link(path('shelf'),'<span class="star">✳</span>Fiction Archive','brand')}${window.ART?tag(T('1.0.0 ・内部閲覧','1.0.0 · Private')):''}</div><nav>${nav.map(([u,v])=>link(path(u),v,view===u?'here':'')).join('')}${link(path(view,id,anchor,T('en','ja')),T('English','日本語'),'language')}</nav>`
 $('foot').innerHTML=`<span>Fiction Archive　 /　${window.ART?T("内部版 ・公開反映前","Internal edition"):"Jinn Project"}</span>${link(path("compare"),"RECONQUISTA &amp; RENAISSANCE")}`
}
function seriesnav(){
 return '<div class="seriesgrid">'+['s0780j','parenting','marriage'].map(s=>link(path('series',s),`<span><strong>${series(s)}</strong><small>${G[s].length}${T('作品',' works')}${s==='s0780j'?T(' · 67話',' · 67 episodes'):T(' · 日英版',' · JA / EN')}</small></span><span>↗</span>`,'serieslink')).join('')+'</div>'
}
function card(w){
 return link(path('book',w.id),`<div class="row between top"><span>${w.episodes?esc(w.id):'note'}</span>${tag(w.series&&G[w.series]?series(w.series):state(w))}</div><h3>${esc(name(w))}</h3><div class="row between bottom"><span>${esc(w.date)}　·　${count(w)}</span><span>${T('作品を開く','View work')}　→</span></div>`,'card')
}
function controls(f){
 const a=filters[view],cat=f?[['narou',T('なろう','Narou')],['fiction',T('既存の創作','Existing fiction')],['text',T('論考等','Other writing')],['music',T('楽曲','Music')],['mv',T('映像','Film')]]:[['narou',T('なろう','Narou')],['fiction',T('既存の創作','Existing fiction')],['s0780j',series('s0780j')],['serial',T('連載中','Ongoing')]]
 return `<div class="tools"><input type="search" id="q" aria-label="${T('検索','Search')}" value="${esc(a.q)}" placeholder="${T('題名・本文・Nコード・ID','Title, text, N-code or ID')}"><select id="mode" aria-label="${T('対象','Scope')}">${[['',T('すべて','All')],...cat].map(([v,l])=>opt(v,l,a.mode)).join('')}</select><button id="clear">${T('クリア','Clear')}</button></div>`
}
function listing(f){
 const resume=pref('last')
 const lead=f?trail([T('横断検索','Search')])+`<div class="page"><h1>${T('横断検索','Search fiction')}</h1><p class="sub">${T('小説は日英の本文・書誌、論考・音楽・映像は公開中の題名とIDを検索できます。','Search fiction in full and public essays, music and films by title or ID.')}</p></div>`:
 `<section class="hero"><div><div class="kicker">JINN PROJECT　 /　 FICTION ARCHIVE</div><h1>${T('物語の書架','The reading room')}</h1><p>${T('小説家になろうの15作品と、noteで発表した40作品。日本語と英語を切り替えて、物語の続きを読めます。','Read 15 works from Narou and 40 from note. Switch between Japanese and English without losing your place in the story.')}</p><div class="stats"><span><b>55</b>${T('作品','works')}</span><span><b>146</b>${T('追加話','episodes')}</span><span><b>3</b>${T('シリーズ','series')}</span></div><div class="actions">${link(path('series','s0780j'),T('未来人シリーズを開く','Explore the Man from the Future series'),'act primary')}${own(byId,resume)||own(L,resume)?link(path('read',resume,'resume'),T('読書を再開','Resume reading'),'act'):link(path('compare'),T('二作品を比較','Compare two works'),'act')}</div></div><img src="${window.SKY}" alt=""></section>${seriesnav()}`
 $('main').innerHTML=lead+`<div class="row between titlebar"><h2 id="hits" aria-live="polite"></h2>${controls(f)}</div><div id="items"></div><div class="row between pager" id="pager"></div>`
 const a=filters[view]
 $('q').oninput=e=>{a.q=e.target.value;page=0;fill(f)}
 $('mode').onchange=e=>{a.mode=e.target.value;page=0;fill(f)}
 $('clear').onclick=()=>{a.q=a.mode='';page=0;listing(f)}
 fill(f)
}
function fill(f){
 const a=filters[view],s=txt(a.q),m=a.mode
 let items
 if(!f){
  items=arr.filter(w=>(!m||m==='serial'&&w.status_original==='連載中'||m==='narou'&&w.episodes||m==='fiction'&&!w.episodes||m==='s0780j'&&w.series===m)&&(!s||txt([w.id,w.title,w.ja,w.en,w.synopsis,w.summaryEn,w.keywords_original,w.genre,series(w.series),w.episodes?.map(o=>[o.id,o.title,...Object.values(o.en),o.body_raw,o.preface_raw,o.afterword_raw].join(' ')).join(' ')||oldPlain[w.id]].join(' ')).includes(s)))
 }else items=ALL.filter(v=>{
  const k=own(byId,v[1])?'narou':own(L,v[1])?'fiction':({'文章':'text','楽曲':'music','映像':'mv'})[v[0]]
  if(m&&!(m==='prior'?k!=='narou':k===m))return false
  if(!s)return true
  const [w,e]=byId[v[1]]||[]
  return txt(v.concat(e?[w.id,w.en,w.synopsis,w.summaryEn,...Object.values(e.en),w.keywords_original,series(w.series),e.body_raw,e.preface_raw,e.afterword_raw]:oldPlain[v[1]]||'').join(' ')).includes(s)
 })
 const size=f?30:60,last=Math.ceil(items.length/size);if(page>=last)page=0
 $('hits').textContent=(f?T('検索結果','Results'):T('作品一覧','Works'))+'  '+items.length.toLocaleString('en-US')
 $('items').className=f?'':'shelf'
 $('items').innerHTML=items.length?items.slice(page*size,page*size+size).map(f?result:card).join(''):`<p class="box">${T('該当する作品はありません。','No matches.')}</p>`
 $('pager').innerHTML=last>1?`<button data-p="-1" ${page?'':'disabled'}>← ${T('前へ','Previous')}</button><span>${page+1} / ${last}</span><button data-p="1" ${page+1<last?'':'disabled'}>${T('次へ','Next')} →</button>`:''
}
function result(v){
 const [kind,n,ja,en,ref]=v,legacy=own(L,n)
 const category=legacy?T('既存の創作','Fiction'):ref?T('なろう','Narou'):mediaName(kind)
 const body=`<span>${tag(category)}</span><span class="rt"><strong>${esc(ref?T(en,byId[n][1].en.title):(lang==='en'&&en)||ja)}</strong>${ref?'<small>'+esc(T(ja,byId[n][0].en))+'</small>':''}</span><span class="num">${esc(ref||n)}</span>`
 return link(path(ref||legacy?'read':'asset',n),body,'result')
}
function listrow(i,t,p,h){return link(p,`<span class="num">${num(i)}</span><span><strong>${esc(t)}</strong><small>${esc(h)}</small></span><span>→</span>`,'line')}
function seriesPage(){
 if(!own(G,id))return trail([T('シリーズ','Series')])+`<div class="page"><h1>${T('シリーズ','Series')}</h1>${seriesnav()}</div>`
 const g=G[id],future=id==='s0780j'
 return trail([link(path('series'),T('シリーズ','Series')),series(id)])+`<section class="page"><div class="kicker">${future?'S0780J　/　THE ARCHITECT':'NOTE　/　JA + EN'}</div><h1>${series(id)}</h1><p>${future?T('独立した11作品・67話を初回掲載日時順に表示します。番号はこの画面での表示順です。','11 independent works and 67 episodes, ordered by first publication. Numbers indicate display order.'):T('著者の案内順で読めます。','In the order listed by the author.')}</p><div class="actions">${link(child(B[g[0]]||L[g[0]]),T('最初から読む','Start reading'),'act primary')}</div></section>`+g.map((n,i)=>{const w=B[n]||L[n];return listrow(i+1,name(w),path('book',n),w.date+'　·　'+count(w)+'　·　'+w.id)}).join('')
}
function groupLinks(w){
 const g=G[w.series];if(!g)return ''
 const i=g.indexOf(w.id)
 return `<div class="row between topline">${i?link(path('book',g[i-1]),'← '+T('前の作品','Previous work'),'act'):''}${link(path('series',w.series),series(w.series)+'　'+(i+1)+' / '+g.length)}${i<g.length-1?link(path('book',g[i+1]),T('次の作品','Next work')+' →','act'):''}</div>`
}
function comparison(w){return [w.id==='N3432KL',w.id==='n0195463ee9ad'].includes(true)?link(path('compare'),T('前作と正式続編','Original and sequel'),'act'):''}
function nested(w){return own(G,w.series)?[link(path('series',w.series),series(w.series))]:[]}
function book(w){
 const b=w.episodes
 return trail([...nested(w),esc(w.id)])+`<section class="page"><span class="kicker">${b?'THE ARCHITECT　 /　 '+esc(w.id):'NOTE　/　JA + EN'}</span><h1>${esc(name(w))}</h1><div class="row">${tag(state(w))} ${tag(count(w))} ${b?tag(wait(),'tag'):''}</div><div class="actions">${link(child(w),b?T('第1話を読む','Read episode 1'):T('本文を読む','Read'),'act primary')}${comparison(w)}${related(w)}</div></section>`+
 (b?`<div class="split"><section class="box"><h2>${T('あらすじ','Synopsis')}</h2><div class="syn" lang="${lang}">${esc(T(w.synopsis,w.summaryEn))}</div></section><section class="box"><h2>${T('原掲載情報','Original publication')}</h2>${info([[T('原題','Original title'),w.title],[T('作者','By'),w.author_display_name],[T('初回','First'),w.first_published_at_original],[T('最終','Last'),w.last_published_at_original],[T('原典','Source'),w.source_url],[T('ジャンル','Genre'),w.genre],[T('キーワード','Keywords'),w.keywords_original],[T('年齢制限','Rating'),w.age_rating],[T('要素','Notes'),w.content_notes]])}<p class="sub flow">${T('各話の投稿日時とタイムゾーンは原典に記載がありません。','The export specifies neither a time zone nor individual episode timestamps.')}</p></section></div><h2>${T('掲載順','Episodes')}</h2>`+b.map((e,i)=>listrow(i+1,T(e.title,e.en.title),path('read',e.id),e.units+T(' 対訳区間',' translation units')+'　·　'+e.id)).join(''):
 `<div class="box">${info([[T('掲載日','Published'),w.date],['ID',w.id],[T('正準URL','Canonical URL'),w.canonical]])}</div>`+w.pages[lang].heads.map(([a,t],i)=>listrow(i+1,t,path('read',w.id,a),'')).join(''))+groupLinks(w)
}

function readPage(w,e){
 const es=w.episodes
 const lines=es?es.map(o=>[path('read',o.id),T(o.title,o.en.title),o.id===id]):w.pages[lang].heads.map(([a,t])=>[path('read',w.id,a),t,a===anchor])
 const toc=lines.length?`<aside class="rail"><div class="kicker">${T('目次','Contents')}</div>${lines.map(([u,t,on])=>link(u,esc(t),on?'chosen':'')).join('')}</aside><div class="mobile"><select id="jump" aria-label="${T('目次','Contents')}">${opt('',T('目次','Contents'))}${lines.map(([u,t,on])=>opt(u,t,on?u:'')).join('')}</select></div>`:'<aside class="rail">'+link(path('book',w.id),esc(name(w)))+'</aside>'
 const i=e?.number
 let pager=e?`<div class="row between pager">${i>1?link(child(w,i-1),'← '+T('前の話','Previous'),'act'):''}${link(path('book',w.id),T('全話','Episodes'))}${i<es.length?link(child(w,i+1),T('次の話','Next')+' →','act primary'):''}</div>`:''
 const content=e&&lang==='en'?e.en:e
 if(!e&&lines.length){
  const j=Math.max(0,w.pages[lang].heads.findIndex(x=>x[0]===anchor))
  pager='<div class="row between pager">'+(j?link(lines[j-1][0],T('前の節','Previous section'),'act'):'')+link(path('book',w.id),T('目次','Contents'))+(j<lines.length-1?link(lines[j+1][0],T('次の節','Next section'),'act'):'')+'</div>'
 }
 const parts=e?[[T('前書き','Preface'),content.preface_raw],[T('本文','Text'),content.body_raw],[T('後書き','Afterword'),content.afterword_raw]].map(([s,t])=>t?`<section class="part"><div class="kicker">${s}</div><div class="prose raw" lang="${lang}">${esc(t)}</div></section>`:'').join(''):`<div class="prose" id="oldtext">${article(w.pages[lang].html)}</div>`
 return trail([...nested(w),link(path('book',w.id),esc(name(w))),e?num(i):T('本文','Read')])+
 `<div class="tools readerbar"><button data-font="-1" aria-label="${T('文字を小さく','Smaller text')}">A−</button><button data-font="1" aria-label="${T('文字を大きく','Larger text')}">A＋</button><button id="spacing">${T('行間','Spacing')}</button><button id="night">${T('明暗切替','Light / dark')}</button><button id="bookmark">${T('しおりを保存','Bookmark')}</button></div><div class="reading">${toc}<article class="reader"><div class="kicker">${e?'THE ARCHITECT　 /　 '+w.id+'　 /　 '+i+' OF '+es.length:'NOTE　 /　 '+w.date}</div><h1>${esc(e?content.title:name(w))}</h1>${e&&lang==='en'?'<div class="callout">AI translation · Independently checked against the Japanese by AI. No full human proofread.</div>':''}
 <details><summary>${T('原典と書誌','Source and details')}</summary>${info([['ID',id],[T('原典','Source'),e?w.source_url:w.canonical],[T('翻訳区間','Source units'),e?.units]])}</details>${parts}${pager}${comparison(w)}${related(w)}${groupLinks(w)}</article></div>`
}
function compare(){
 const old=L.n0195463ee9ad,w=B.N3432KL
 return trail([T('作品の関係','Connections')])+`<div class="page"><div class="kicker">READING NOTES　 /　 01</div><h1>RECONQUISTA<br>&amp; RENAISSANCE</h1><p class="callout">${T('『RENAISSANCE』は『RECONQUISTA』の正式な続編です。『RECONQUISTA』から順にお読みください。','RENAISSANCE is the official sequel to RECONQUISTA. Read RECONQUISTA first.')}</p></div>
 <div class="split"><section class="box"><div class="kicker">01　 /　 NOTE</div><h2>RECONQUISTA</h2><p>${T('AIの返答に違和感を覚えた青年が、奪われた「問い」を取り戻そうとする。最終章で語り手たちは構造を設計し直す側に立ち、RE.COGの “Hello New World.” で閉じる。','A young man questions an AI response. In Episode XII, the narrators become designers who reconnect a world in which questions had been suppressed. RE.COG closes with “Hello New World.”')}</p><div class="actions">${link(path('read',old.id,old.pages[lang].heads.at(-1)?.[0]),T('最終章を読む','Read Episode XII'),'act')}</div></section>
 <section class="box"><div class="kicker">02　 /　 N3432KL</div><h2>RENAISSANCE</h2><p lang="ja">「──これが、RECONQUISTAの果てだった。」</p><p>${T('第1話は先行する物語を名指しし、崩壊後に残された問いから始まる。第6話では問いが行動へ移り、第8話では制度を超えた再接続を描く。あらすじにも前作名がある。','Episode I explicitly names RECONQUISTA, as does the synopsis. Questions survive collapse, become actions in Episode VI and reconnect people beyond institutions in Episode VIII.')}</p><div class="actions">${[1,6,8].map(i=>link(child(w,i),T('第'+i+'話','Episode '+i),'act')).join('')}</div></section></div>
 <div class="box"><h2>${T('同一作としない理由','Why keep two records?')}</h2><p>${T('前者はプロローグと12章、後者は8話。両作には RESET という章題があるが、問いを取り戻す過程と、その後の社会が異なる。正規化した連続5文字集合の共通部分は252個、類似度は2.306%。物語上の順序は掲載日からの推定ではない。','The first has a prologue and twelve episodes. The second has eight. Both use RESET, but only 2.306% of the combined normalized five-character sequences are shared. Reading order follows the narrative evidence.')}</p><p class="sub">${T('なろう初回掲載 2025-05-07　／　RECONQUISTA のnote版 2025-05-16。掲載媒体が異なります。','Narou entry dated 2025-05-07. RECONQUISTA on note dated 2025-05-16. These are different platforms.')}</p></div>`
}
function article(s){return !window.ART?s:s.replace(/src="\/archive\/media\/([^/"]+)"/g,(_,n)=>'src="'+window.ART[n]+'"')}
function originalPage(w){
 if(w.episodes)return ''
 const dest=w.canonical.replace('/archive/articles/',lang==='en'?'/archive/en/articles/':'/archive/articles/')
 return link(window.ART?dest:new URL(dest).pathname,T('旧記事で読む','Open archive article'),'act original')
}

const disc=window.LIB.discovery,lookup=new Map(ALL.map(v=>[v[1],v]))
function related(w){
 const s=w.id==='N3432KL'?link(path('book','n0195463ee9ad'),T('前作へ','Read the original'),'act'):w.id==='n0195463ee9ad'?link(path('book','N3432KL'),T('続編へ','Read the sequel'),'act'):''
 return originalPage(w)+s+link(path('map',w.id),T('関連作品をたどる','Explore connections'),'act')
}
const mediaName=k=>T(k,({'文章':'Writing','楽曲':'Music','映像':'Film','なろう':'Narou'})[k])
function reco([n,r,proof,ja,en]){
 const [kind,,a,b]=lookup.get(n)
 const reason=({lex:T('共通語','Shared terms'),title:T('映像と同じ題名','Same title as film'),theme:T('テーマ案','Reading suggestion'),meaning:T('意味の近さ','Meaning'),film_movement:T('動きの近さ','Movement'),db_acoustic_audio:T('音響の近さ','Acoustics')})[r]||r
 const basis=r==='theme'?T(ja,en)+(proof?' · '+proof:''):proof
 const to=own(L,n)?path('book',n):path('asset',n)
 return link(to,'<span>'+tag(mediaName(kind))+'</span><span class="rt"><strong>'+esc(T(a,b||a))+'</strong><small>'+esc(reason)+'　·　'+esc(basis)+'</small></span><span>→</span>','result')
}
function connections(w){
 return trail([link(path('book',w.id),esc(name(w))),'ThoughtMap'])+'<section class="page"><div class="kicker">THOUGHTMAP　/　'+w.id+'</div><h1>'+esc(name(w))+'</h1><p>'+T('論考、音楽、映像へ。共通語・同名・テーマの表示は読書案内です。地図に記録された関係には分析の種類を表示します。','Follow paths into essays, music and film. Shared terms, matching titles and themes are suggestions. Recorded connections show the analysis used.')+'</p></section>'+disc.picks[w.id].map(reco).join('')+'<div class="actions">'+link(child(w),T('本文に戻る','Read work'),'act')+link(path('find'),T('横断検索','Search all collections'),'act')+'</div>'
}
function asset(){
 const [k,n,a,b]=lookup.get(id),pid=disc.publicIds[n]
 const links=(disc.graph[n]||[]).map(([target,relation])=>[target,relation,'ThoughtMap'])
 const incoming=arr.filter(w=>disc.picks[w.id].some(item=>item[0]===n))
 return trail([link(path('find'),T('横断検索','Search')),mediaName(k)])+'<section class="page"><div class="kicker">THOUGHTMAP　/　'+mediaName(k)+'</div><h1>'+esc(T(a,b||a))+'</h1>'+'<div class="actions">'+(pid?link('https://thoughtmap.jinn-project.com/?work='+pid+'&amp;lang='+lang,T('ThoughtMapを開く','Open ThoughtMap'),'act primary'):'')+(k==='文章'?link('https://www.jinn-project.com/archive/'+(lang==='en'?'en/':'')+'articles/'+n+'/',T('記事を開く','Read article'),'act'):'')+'</div>'+'</section>'+(links.length?'<h2>'+T('記録されたつながり','Recorded connections')+'</h2>'+links.map(reco).join(''):'')+(incoming.length?'<h2>'+T('この資料に関連する物語','Related fiction')+'</h2><div class="shelf">'+incoming.map(card).join('')+'</div>':'')
}
function setPrefs(){
 const style=document.documentElement.style
 style.setProperty('--type',Math.max(16,Math.min(28,+pref('type','19')))+'px')
 style.setProperty('--space',pref('space','2')==='2'?'2':'1.65')
 document.documentElement.classList.toggle('dark',pref('night')==='1')
}
function render(route){
 const parts=(typeof route==='string'?route:location.hash||'#/'+document.body.dataset.route).slice(2).split('/').map(v=>{try{return decodeURIComponent(v)}catch{return ''}})
 lang=parts[0]==='en'?'en':'ja';view=parts[1]||'shelf';id=parts[2]||'';anchor=parts[3]||''
 if(!['shelf','series','compare','read','book','find','map','asset'].includes(view))view='shelf'
 if(view==='asset'&&(!lookup.has(id)||own(byId,id))||['map','book'].includes(view)&&!(own(B,id)||own(L,id))||view==='read'&&!(own(byId,id)||own(L,id)))view='shelf'
 header();setPrefs();page=0
 const el=$('main')
 if(view==='shelf'||view==='find')listing(view==='find')

 if(view==='map')el.innerHTML=connections(B[id]||L[id])
 if(view==='asset')el.innerHTML=asset()
 if(view==='series')el.innerHTML=seriesPage()

 if(view==='compare')el.innerHTML=compare()
 if(view==='book')el.innerHTML=book(B[id]||L[id])
 if(view==='read'){
  const [w,e]=byId[id]||[L[id],null]
  el.innerHTML=readPage(w,e)
  if($('jump'))$('jump').onchange=ev=>{if(ev.target.value)location.hash=ev.target.value}
  const chosen=el.querySelector('.chosen');if(chosen)chosen.parentElement.scrollTop=chosen.offsetTop-80
 }
 document.title=(el.querySelector('h1')?.textContent||'Fiction Archive')+' · Fiction Archive'
 scrollTo(0,0)
 if(anchor==='resume'&&id===pref('last')&&view==='read')requestAnimationFrame(()=>scrollTo(0,Number(pref('offset','0'))*Math.max(0,document.documentElement.scrollHeight-innerHeight)))
 if(anchor&&view==='read'&&own(L,id)&&L[id].pages[lang].heads.some(v=>v[0]===anchor))$(anchor)?.scrollIntoView()
}
document.addEventListener('click',event=>{
 const b=event.target.closest('button');if(!b)return
 if(b.dataset.p){page+=+b.dataset.p;fill(view==='find');$('q').scrollIntoView()}
 if(b.dataset.font){remember('type',Math.max(16,Math.min(28,+pref('type','19')+(+b.dataset.font))));setPrefs()}
 if(b.id==='night'){remember('night',pref('night')==='1'?'0':'1');setPrefs()}
 if(b.id==='spacing'){remember('space',pref('space','2')==='2'?'1.65':'2');setPrefs()}
 if(b.id==='bookmark'){remember('offset',String(scrollY/Math.max(1,document.documentElement.scrollHeight-innerHeight)));remember('last',id);b.textContent=pref('last')===id?T('保存しました','Saved'):T('保存不可','Storage unavailable')}
})
window.addEventListener('hashchange',render);render()

