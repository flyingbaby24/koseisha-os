import { hero } from './hero.js'
import { lab, library } from './maps.js'
import { story, uses, details } from './learn.js'

const $ = (s) => document.querySelector(s)
const icon = (name, size = 20) =>
  `<svg class="icon" width="${size}" height="${size}" aria-hidden="true"><use href="assets/icons.svg#${name}"/></svg>`
const html = (s) =>
  String(s).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;')
const lang = document.documentElement.lang
const t = (ja, en) => (lang === 'ja' ? ja : en)
const pad = (i) => String(i).padStart(2, '0')
const label = (actual = false) =>
  `<span class="tag ${actual ? 'real' : ''}">${icon(actual ? 'chart-scatter' : 'shapes', 14)}${actual ? t('実測データ', 'Measured') : t('概念図', 'Illustration')}</span>`
const group = (id, names, current = 0) =>
  `<div class="group" id="${id}">${names.map((n, i) => `<button aria-pressed="${i === current}" data-index="${i}">${n}</button>`).join('')}</div>`
function bindGroup(id, fn) {
  const wrap = $('#' + id)
  wrap.onclick = (e) => {
    const el = e.target.closest('button')
    if (el) {
      wrap.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', b === el))
      fn(+el.dataset.index)
    }
  }
}
const context = { $, t, icon, html, pad, label, group, bindGroup }
const get = async (file) => {
  const r = await fetch(file)
  if (!r.ok) throw Error(r.status)
  return r.json()
}
const exampleData = get('examples.json')
const bookData = get('works.json')
let clear = [],
  currentChapter = 0
const main = $('#guide')
const home = t('../../index-ja.html', '../../index.html')
const about = t('../thoughtmap/index-ja.html', '../thoughtmap/')
const explore = 'https://thoughtmap.jinn-project.com/?lang=' + lang
const brand = `<div class="identity"><a class="parent" href="${home}" aria-label="${t('Jinn Project ホーム', 'Jinn Project home')}"><img src="../../assets/img/jinn-mark-96.webp" width="36" height="36" alt=""><span>Jinn Project</span></a><a href="#top" class="brand">Embedding Guide</a></div>`
function title(i, name, desc = '') {
  return `<div class="title"><div class="eyebrow">CHAPTER ${pad(i)}</div><h2>${name}</h2>${desc ? '<p>' + desc + '</p>' : ''}</div>`
}
function theme() {
  const dark = document.documentElement.dataset.theme === 'dark'
  const b = $('#theme')
  b.innerHTML = icon(dark ? 'sun' : 'moon', 20)
  b.title = b.ariaLabel = dark
    ? t('ライトモードにする', 'Use light mode')
    : t('ダークモードにする', 'Use dark mode')
}
function build() {
  clear.forEach((f) => f())
  clear = []
  document.documentElement.lang = lang

  const chapters = t(
    ['基礎', '体験', 'RAG', '活用例', 'ThoughtMap', '技術解説'],
    ['Basics', 'Explore', 'RAG', 'Uses', 'ThoughtMap', 'Details'],
  )
  const links = chapters.map((n, i) => `<a href="#ch${i + 1}"><span>${pad(i + 1)}</span>${n}</a>`).join('')
  main.innerHTML = `
  <header><div class="wrap header-row">${brand}
    <nav aria-label="${t('チャプター', 'Chapters')}">${links}</nav>
    <div class="settings"><span class="languages" aria-label="${t('言語', 'Language')}">
      <a lang="en" hreflang="en" href="./" ${lang === 'en' ? 'aria-current="page"' : ''}>EN</a><span>/</span>
      <a lang="ja" hreflang="ja" href="index-ja.html" ${lang === 'ja' ? 'aria-current="page"' : ''}>日本語</a></span><span class="divider"></span>
    <button id="theme" class="round"></button>
    <button id="menu" class="round" aria-controls="contents" aria-expanded="false" aria-label="${t('目次', 'Contents')}">${icon('menu')}</button></div>
  </div><div id="contents" hidden>${links}</div><div class="progress"></div></header>
  <main id="main">
    <div class="hero" id="top">
      <div class="wrap stage">
        <div class="intro">
          <div class="eyebrow">JINN PROJECT　/　INTERACTIVE GUIDE</div>
          <h1>${t('意味を、<br><em>地図</em>にする。', 'A map of<br><em>meaning.</em>')}</h1>
          <p>${t('言葉や画像、音楽の特徴を数値に変える技術、<br class="wide"><strong>Embedding（埋め込み）</strong>。<br>意味の近さを、見て、触って、学びましょう。', 'Embedding turns the features of words, images and music into numbers. Explore what it means for two ideas to be close together.')}</p>
          <div class="actions"><a class="btn primary" href="#ch1">${t('ガイドをはじめる', 'Start the guide')}${icon('arrow-down', 19)}</a>
          <a class="btn" href="#ch2">${icon('box', 19)}${t('デモを試す', 'Try the demo')}</a></div>
        </div>
        <div class="art">
          <div id="cloud">
            <canvas aria-label="${t('意味の近い言葉が集まる概念図', 'Illustration of words grouped by meaning')}"></canvas>
            <div class="art-tools"><span>${icon('rotate-3d', 17)}${t('ドラッグで回転', 'Drag to rotate')}</span><button class="pause round"></button><button class="reset round" title="${t('向きを戻す', 'Reset view')}" aria-label="${t('向きを戻す', 'Reset view')}">${icon('rotate-ccw', 16)}</button></div>
            <span class="art-caption">${t('概念図', 'Illustration')}</span>
          </div>
        </div>
      </div>
    </div>
    <section id="ch1"><div class="wrap">
      <div class="split">
        <div>${title(1, t('Embedding とは？', 'What is embedding?'))}
          <p>${t('たとえば、猫の写真と「猫」という言葉。見た目は違っても、どちらも同じ動物を表しています。', 'Think of a photo of a cat and the word “cat”. They look different, yet they refer to the same animal.')}</p>
          <p>${t('Embedding は、こうした特徴を<strong>ベクトル</strong>という数値の並びで表します。共通の空間に変換できるモデルを使うと、写真と言葉の近さも計算できます。', 'An embedding represents features as a list of numbers called a <strong>vector</strong>. A model trained to map text and images to a shared space lets us compare the photo and the word.')}</p>
          <p class="aside">${icon('lightbulb', 19)}${t('一つひとつの数字に「耳の形」のような名前が付くとは限りません。並び全体に特徴が表れます。', 'Individual numbers rarely stand for something as clear as “ear shape”. Look at the pattern as a whole.')}</p>
        </div>
        <div id="converter" class="panel"></div>
      </div>
      <div id="retrieval"></div>
    </div></section>
    <section id="ch2"><div class="wrap">
      ${title(2, t('意味の距離を測ってみよう', 'Measure the distance between ideas'), t('地図上の点を選んでみましょう。色は話題の違いを表します。組み合わせを変えると、近さはどう変わるでしょうか。', 'Pick a point on the map. Colors show topics. Try pairs of words or sentences and watch how their similarity changes.'))}
      <div id="lab"></div>
    </div></section>
    <section id="ch3"><div class="wrap">
      ${title(3, t('AI はどう資料を参照する？', 'How does AI use a reference?'), t('展示の閉場時間を AI に質問してみます。関連する資料を探し、その原文を手がかりに回答を作る方法を RAG（検索拡張生成）と呼びます。', 'Ask AI when an exhibition closes. Retrieving relevant passages and giving them to a model to help draft a reply is called retrieval-augmented generation, or RAG.'))}
      <div id="story"></div>
    </div></section>
    <section id="ch4"><div class="wrap">
      ${title(4, t('Embedding の活用例', 'Seven ways to use embeddings'), t('同じベクトルでも、何と比べるか、どう処理するかで使い道が変わります。', 'The same vector can serve many purposes. Try changing the comparisons and the processing steps.'))}
      <div id="uses"></div>
    </div></section>
    <section id="ch5"><div class="wrap">
      ${title(5, t('ThoughtMap で作品をたどる', 'Explore works with ThoughtMap'), t('検索は、問いに近い作品を探す方法です。ここでは問いを決めずに、作品を起点にして地図の中を歩いてみましょう。点の色は、特徴が似た作品の集まり（クラスタ）を表します。', 'Search starts with a question. Here, start with a book and follow its connections to other works and writers. Colors mark clusters, groups of works with similar features.'))}
      <div id="library"></div>
      <div class="visit">
        <div><h3>${t('次は、音楽や映像から。', 'Next, start with a song or a film.')}</h3>
        <p>${t('音や色、動きから作品をたどったり、文章の地図で考え方の近さを探ったりできます。', 'Follow connections in sound, color and movement, or explore ideas on the research map.')}</p></div>
        <div class="actions"><a class="btn primary" href="${explore}" target="_blank" rel="noopener noreferrer">${t('ThoughtMap で探索', 'Explore ThoughtMap')}${icon('external-link', 16)}</a>
        <a class="btn" href="${explore}#research" target="_blank" rel="noopener noreferrer">${t('文章・思想の地図','Research map')}${icon('external-link',16)}</a>
        <a class="btn" href="${about}">${t('紹介を見る', 'About ThoughtMap')}</a></div>
      </div>
      <p class="aside">${icon('info', 18)}${t('作品の近さはモデルが捉えた特徴の近さです。人気、知名度、閲覧数は計算に使わず、作品の優劣や作者の相性を評価するものでもありません。', 'Connections reflect features picked up by the model. They exclude popularity, fame and view counts, and tell us nothing about artistic merit or personal compatibility.')}</p>
    </div></section>
    <section id="ch6"><div class="wrap" id="details"></div></section>
  </main>`
  theme()
  $('#theme').onclick = () => {
    const doc = document.documentElement
    doc.dataset.theme = doc.dataset.theme === 'dark' ? 'light' : 'dark'
    try {
      localStorage.guideTheme = doc.dataset.theme
    } catch {}
    theme()
    window.dispatchEvent(new Event('colors'))
  }
  function toggle(show) {
    $('#contents').hidden = !show
    $('#menu').setAttribute('aria-expanded', show)
    $('#menu').innerHTML = icon(show ? 'x' : 'menu')
  }
  $('#menu').onclick = () => toggle($('#contents').hidden)
  $('#contents').onclick = () => toggle(false)
  document.onkeydown = (e) => {
    if (e.key === 'Escape') toggle(false)
  }
  document.onclick = (e) => {
    if (!e.composedPath().includes($('header')) && !$('#contents').hidden) toggle(false)
  }
  // Carry the chapter across real locale URLs so each page has its own metadata and page view.
  document.querySelectorAll('.languages a').forEach((a) => {
    a.addEventListener('click', () => {
      a.hash = currentChapter ? 'ch' + currentChapter : 'top'
    })
  })
  const placeholder = t('データを読み込んでいます…', 'Loading data…')
  for (const id of ['#retrieval', '#lab', '#story', '#library']) $(id).textContent = placeholder
  clear.push(
    hero($('#cloud'), icon, t, (i) => {
      location.hash = 'ch2'
      $('#ch2').scrollIntoView()
      context.pick?.(i)
    }),
  )
  convert()
  uses(context)
  details(context, title)
  function failed(e) {
    console.error(e)
    return t(
      'データを読み込めません。ページを再読み込みしてください。',
      'Data unavailable. Please reload the page.',
    )
  }
  const examplesReady = exampleData
    .then((data) => {
      if (!target.isConnected) return
      const d = data[lang]
      search(d)
      clear.push(lab(context, d), story(context, d))
    })
    .catch((e) => {
      for (const id of ['#lab', '#story', '#retrieval']) $(id).textContent = failed(e)
    })
  const target = $('#library')
  const booksReady = bookData
    .then((data) => {
      if (target.isConnected) clear.push(library(context, data))
    })
    .catch((e) => {
      target.textContent = failed(e)
    })
  const reveal = new IntersectionObserver(
    (entries) =>
      entries.forEach((e) => {
        if (e.isIntersecting) {
          e.target.classList.add('in')
          reveal.unobserve(e.target)
        }
      }),
    { threshold: 0.04 },
  )
  document.querySelectorAll('section').forEach((el) => reveal.observe(el))
  clear.push(() => reveal.disconnect())
  update()
  return Promise.all([examplesReady, booksReady, document.fonts.ready])
}
function convert() {
  const tabs = [
    icon('type', 17) + t('テキスト', 'Text'),
    icon('image', 17) + t('画像', 'Image'),
    icon('music', 17) + t('音楽', 'Music'),
  ]
  const r = $('#converter')
  r.innerHTML = `<div class="bar">${group('modes', tabs)}${label()}</div><div class="flow"></div><p class="small"></p>`
  function draw(i) {
    const inputs = [
      ['cat', t('猫', 'Cat')],
      ['image', t('猫の写真', 'Cat photo')],
      ['audio-lines', t('ピアノ曲', 'Piano piece')],
    ]
    const colors = ['#7553f3', '#288ce6', '#f88a4b']
    const values = [
      [0.28, -0.15, 0.72, 0.41],
      [0.21, -0.22, 0.64, 0.53],
      [-0.61, 0.48, 0.02, 0.25],
    ][i]
    r.style.setProperty('--ink', colors[i])
    r.querySelector('.flow').innerHTML = `
    <div class="input-node node">${icon(inputs[i][0], 41)}<strong>${inputs[i][1]}</strong></div>
    <span class="connector"></span>
    <div class="model-node node"><div class="model-symbol">${icon('box', 38)}</div><b>Embedding</b></div>
    <span class="connector"></span>
    <div class="vector-node node">${values.map((n) => '<b>' + n.toFixed(2) + '</b>').join('')}<b>⋮</b></div>
    <span>${t('入力', 'Input')}</span><span>${t('モデル', 'Model')}</span><span>${t('ベクトル', 'Vector')}</span>`
    r.querySelector('p').textContent = t(
      '入力を切り替えてみましょう。数値は説明用の例です。',
      'Switch the input above. Values are illustrative.',
    )
  }
  bindGroup('modes', draw)
  draw(0)
}
function search(d) {
  const r = $('#retrieval')
  r.innerHTML = `<div><h3>${t('同じ言葉がなくても、見つかる？', 'Can we find it without the same words?')}</h3><p>${t('「夕焼け」で短い文章を探します。キーワード検索は文字の一致を、意味検索はベクトルの近さを手がかりにします。', 'Search three sentences for “sunset”. Keyword search looks for the letters you typed. Semantic search looks for similar vectors.')}</p>
  <p>${t('近さが計算できると、作品を比較したり、似たものを分類したり、思いがけないつながりを探したりできます。', 'Once we can measure closeness, we can compare works, group them and discover unexpected connections.')}</p></div>
  <div class="panel"><div class="bar">${group('searchmode', t(['キーワード検索', '意味検索'], ['Keyword', 'Semantic']), 1)}${label(true)}</div><div class="query">${icon('search', 18)}${d.query[0]}</div><div class="hits" aria-live="polite"></div></div>`
  function hits(mode) {
    $('.hits').innerHTML =
      d.query
        .slice(1)
        .map((q, i) => {
          const found = q.toLowerCase().includes(d.query[0])
          return `<div class="hit ${mode || found ? '' : 'muted'}"><span>${mode ? q : q.replace(d.query[0], '<mark>' + d.query[0] + '</mark>')}</span><b>${mode ? d.scores[i].toFixed(3) : found ? t('一致', 'Match') : t('不一致', 'No match')}</b></div>`
        })
        .join('') +
      '<div class="small">' +
      (mode
        ? t(
            'コサイン類似度の高い順。値が大きいほど向きが近くなります。',
            'Sorted by cosine similarity. Higher scores indicate closer directions.',
          )
        : t(
            'ここでは検索語を含む文章だけが一致します。',
            'Only a literal substring counts as a match here.',
          )) +
      '</div>'
  }
  bindGroup('searchmode', hits)
  hits(1)
}
function update() {
  let i = 0
  document.querySelectorAll('section').forEach((el, j) => {
    if (el.getBoundingClientRect().top < Math.min(innerHeight * 0.34, 260)) i = j + 1
  })
  currentChapter = i
  document
    .querySelectorAll('header a[href^="#ch"]')
    .forEach((a) =>
      a.getAttribute('href') === '#ch' + i
        ? a.setAttribute('aria-current', 'location')
        : a.removeAttribute('aria-current'),
    )
  $('.progress').style.transform =
    'scaleX(' + Math.min(1, scrollY / Math.max(1, document.documentElement.scrollHeight - innerHeight)) + ')'
}
const ready = build()
window.addEventListener('scroll', update, { passive: true })
const initial = location.hash
if (/^#ch[1-6]$/.test(initial))
  ready.then(() =>
    requestAnimationFrame(() => {
      if (location.hash === initial) $(initial)?.scrollIntoView({ behavior: 'instant' })
    }),
  )

// Only advertise offline use after this guide's worker has installed every asset.
const offline = document.createElement('p')
offline.className = 'wrap small'
document.querySelector('footer').append(offline)
const unavailable = t(
  'オフライン保存を利用できません。このブラウザでは接続したままご覧ください。',
  'Offline storage is unavailable in this browser. Stay connected to use the guide.',
)
async function prepareOffline() {
  offline.textContent = t('オフライン用に保存しています…', 'Saving for offline use…')
  try {
    const registration = await navigator.serviceWorker.register('./sw.js', { scope: './' })
    const worker = registration.installing || registration.waiting || registration.active
    const show = () => {
      if (worker.state === 'activated' || registration.active?.state === 'activated') {
        offline.textContent = t(
          'このブラウザで日英の全6章をオフラインで読めます。公式サイトや ThoughtMap を開くには接続が必要です。',
          'All six chapters are available offline in both languages in this browser. Links to Jinn Project and ThoughtMap require a connection.',
        )
      } else if (worker.state === 'redundant') offline.textContent = unavailable
    }
    worker.addEventListener('statechange', show)
    show()
  } catch {
    offline.textContent = unavailable
  }
}
if ('serviceWorker' in navigator && location.protocol !== 'file:') prepareOffline()
else offline.textContent = unavailable
