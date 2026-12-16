export function story({ $, t, icon, pad, label }, d) {
  const headings = t(
    [
      '文書を分割する',
      '断片を数値に変える',
      'ベクトル DB に保存する',
      '質問を数値に変える',
      '類似度で検索する',
      '対応する原文を取り出す',
      '原文と質問を LLM に渡す',
      '資料をもとに回答する',
    ],
    [
      'Split the document',
      'Embed the passages',
      'Store in a vector database',
      'Embed the question',
      'Search by similarity',
      'Retrieve the original passage',
      'Send the text to the LLM',
      'Generate an answer',
    ],
  )
  const texts = t(
    [
      '展示の案内を、会場・時間・料金のように意味のまとまりで区切ります。区切った断片をチャンクと呼びます。',
      '各チャンクをモデルに通し、特徴を表すベクトルを一つずつ作ります。',
      '近いベクトルを探せるデータベースに、ベクトルと原文をたどるための ID を登録します。',
      '利用者の質問も、資料と同じモデルで同じ空間のベクトルに変えます。',
      '質問と各断片の向きを比べます。今回はコサイン類似度が最も高い断片を一つ選びます。',
      '選んだ ID を手がかりに、保存しておいた文章を読み出します。ベクトルから原文を復元する工程はありません。',
      '大規模言語モデル（LLM）に、質問と参考資料の文章をまとめて渡します。',
      'モデルは与えられた原文を参考に回答を作ります。誤読することもあるので、出典を確かめましょう。',
    ],
    [
      'Split the gallery notice by topic into venue, hours and admission. Each piece is called a chunk.',
      'Pass each chunk through the embedding model to produce one vector describing its features.',
      'Save each vector with an ID pointing to its text in a database that can find nearby vectors.',
      'Use the same model to place the visitor’s question in the same vector space as the notice.',
      'Compare each passage with the question. Here we take the single highest cosine similarity.',
      'Use the matching ID to look up the saved passage. The vector alone cannot reproduce the original text.',
      'Give the question and the retrieved text to a large language model (LLM) together.',
      'The model writes a response using the supplied passage. Check the source, as the model may misread it.',
    ],
  )
  const root = $('#story')
  const about = t(
    [
      ['Embedding', 'データの特徴をベクトルで表します。'],
      ['RAG', '関連する原文を探して回答時に参照します。この処理でモデルの重みは変わりません。'],
      ['追加学習', '学習例を使って、モデルの振る舞いを決める重みなどのパラメータを更新します。'],
    ],
    [
      ['Embedding', 'Represents the features of an input as a vector.'],
      ['RAG', 'Looks up text to use at answer time. This process leaves model weights unchanged.'],
      [
        'Fine-tuning',
        'Uses training examples to update parameters such as the weights that shape the model’s behavior.',
      ],
    ],
  )
  root.innerHTML = `<div class="walk">
    <div class="steps">${headings.map((h, i) => `<button data-step="${i}"><b>${pad(i + 1)}</b><span>${h}</span></button>`).join('')}</div>
    <div class="panel player">
      <div class="bar"><strong id="stepCount"></strong><div id="stepTag"></div></div>
      <div id="scene" aria-live="polite"></div>
      <div class="play-controls"><button class="round" id="back" aria-label="${t('前の段階', 'Previous step')}">${icon('chevron-left')}</button>
        <button id="auto" class="btn primary"></button>
        <button class="round" id="next" aria-label="${t('次の段階', 'Next step')}">${icon('chevron-right')}</button>
      </div>
    </div></div>
    <div class="compare-terms">${about.map(([title, text], i) => `<div>${icon(['binary', 'search', 'sliders-horizontal'][i], 23)}<h4>${title}</h4><p>${text}</p></div>`).join('')}</div>`
  const buttons = [...root.querySelectorAll('[data-step]')]
  const question = d.rag[0],
    chunks = d.rag.slice(1)
  const rank = [0, 1, 2].sort((a, b) => d.ragScores[b] - d.ragScores[a]),
    best = rank[0]
  const card = (id, txt, primary = false) =>
    `<div class="chunk ${primary ? 'lit' : ''}"><b>${id}</b><span>${txt}</span></div>`
  const symbol = (ic, title) => `<div class="symbol">${icon(ic, 30)}${title}</div>`
  const vector = (n) =>
    `<div class="barcode">${Array.from({ length: 16 }, (_, j) => `<i style="--level:${0.2 + Math.abs(Math.cos(n + j * j * 3.3)) * 0.8}"></i>`).join('')}</div>`
  const arrow = icon('arrow-right', 19)
  const chunkId = (j) => 'ABC'[j]
  function scene(n) {
    const original = card(chunkId(best), chunks[best], true),
      ask = card('Q', question)
    const format = (id, body) => `<div class="row">${card(id, body)}${arrow}${vector(id.charCodeAt(0))}</div>`
    switch (n) {
      case 0:
        return (
          symbol('file-text', t('展示案内', 'Notice')) +
          arrow +
          '<div>' +
          chunks.map((s, j) => card(chunkId(j), s)).join('') +
          '</div>'
        )
      case 1:
        return '<div>' + chunks.map((s, j) => format(chunkId(j), s)).join('') + '</div>'
      case 2:
        return (
          '<div>' +
          chunks.map((s, j) => card(chunkId(j), vector(j + 65))).join('') +
          '</div>' +
          arrow +
          symbol('database', 'Vector DB')
        )
      case 3:
        return format('Q', question)
      case 4:
        return (
          '<div class="scores">' +
          rank
            .map((j) =>
              card(
                'Q · ' + chunkId(j),
                `<span class="track"><i style="width:${d.ragScores[j] * 100}%"></i></span><strong>${d.ragScores[j].toFixed(3)}</strong>`,
                j === best,
              ),
            )
            .join('') +
          '</div>'
        )
      case 5:
        return symbol('database', 'ID · ' + chunkId(best)) + arrow + original
      case 6:
        return '<div>' + ask + original + '</div>' + arrow + symbol('brain-circuit', 'LLM')
      case 7:
        return (
          '<div>' +
          ask +
          card('AI', t('展示は午後6時に閉まります。', 'The exhibition closes at 6 pm.'), true) +
          '<div class="small">' +
          t('出典 · 展示案内 B ／ 回答は作例です', 'Source · Notice B / Sample answer') +
          '</div></div>'
        )
    }
  }
  let step = 0,
    timer = 0,
    manual = false
  function render(k) {
    step = k
    $('#stepCount').textContent = 'STEP ' + pad(k + 1) + ' / 08'
    $('#stepTag').innerHTML = label(k === 4)
    $('#scene').innerHTML = `<h3>${headings[k]}</h3><p>${texts[k]}</p><div class="animated">${scene(k)}</div>`
    buttons.forEach((b, i) => {
      b.setAttribute('aria-pressed', k === i)
      b.classList.toggle('passed', i < k)
    })
    $('#back').disabled = k === 0
    $('#next').disabled = k === 7
  }
  function playback(on) {
    clearInterval(timer)
    timer = 0
    if (on) {
      if (step === 7) render(0)
      timer = setInterval(() => {
        render(step + 1)
        if (step === 7) playback(false)
      }, 4800)
    }
    $('#auto').innerHTML =
      icon(timer ? 'pause' : 'play', 15) + (timer ? t('一時停止', 'Pause') : t('自動再生', 'Play'))
  }
  function go(k) {
    manual = true
    playback(false)
    render(k)
  }
  buttons.forEach((b, i) => (b.onclick = () => go(i)))
  $('#back').onclick = () => go(step - 1)
  $('#next').onclick = () => go(step + 1)
  $('#auto').onclick = () => {
    manual = true
    playback(!timer)
  }
  const walk = $('.walk')
  function onScroll() {
    const box = walk.getBoundingClientRect()
    if (box.bottom < 0 || box.top > innerHeight) {
      if (timer) playback(false)
      manual = false
    } else if (!manual && innerWidth > 840 && innerHeight > 600) {
      const progress = (innerHeight * 0.41 - box.top) / (box.height * 0.82)
      const n = Math.min(7, Math.max(0, Math.floor(progress * 8)))
      if (n !== step) render(n)
    }
  }
  window.addEventListener('scroll', onScroll, { passive: true })
  render(0)
  playback(false)
  return () => {
    clearInterval(timer)
    window.removeEventListener('scroll', onScroll)
  }
}

export function uses({ $, t, icon, label }) {
  const titles = t(
    [
      '意味検索',
      'RAG',
      'レコメンド',
      'クラスタリング',
      '異常検知',
      'マルチモーダル検索',
      '機械学習の入力特徴量',
    ],
    [
      'Semantic search',
      'RAG',
      'Recommendations',
      'Clustering',
      'Anomaly detection',
      'Multimodal search',
      'Features for machine learning',
    ],
  )
  const examples = t(
    [
      [
        '言い換えられた文章を探す',
        '「穏やかな音楽」をベクトルにして、曲の紹介文と比べます。「静かなピアノ曲」のように、同じ単語を含まない候補も見つかります。',
        '検索文',
        '紹介文と比較',
        '近い曲の一覧',
      ],
      [
        '資料を根拠に答える',
        '質問に近い制作マニュアルの段落を取り出し、質問と一緒に言語モデルに渡します。検索の後に、文章を生成する工程が加わります。',
        '質問',
        '原文を取得',
        '回答を生成',
      ],
      [
        '次に聴く曲を提案する',
        '気に入った曲を起点に、似た特徴の曲を探します。複数の好みをまとめたり、すでに聴いた曲を除いたりすることもできます。',
        '好きな曲',
        '近い曲を探索',
        '未聴の候補',
      ],
      [
        '作品をグループに分ける',
        'あらかじめジャンル名を教えなくても、作品のベクトル同士の近さをもとに、似た作品をいくつかの集まりに分けられます。',
        '全作品',
        '特徴でまとめる',
        '作品の集まり',
      ],
      [
        'いつもと違う音を見つける',
        '正常な録音の分布から大きく離れた音を、確認の候補にします。珍しい表現や新しい音も含まれるため、人が聴いて判断します。',
        '録音',
        '通常の分布',
        '要確認の音',
      ],
      [
        '言葉から写真を探す',
        '「波の静かな海」という文と写真を、両方の関係を学んだモデルで共通の空間へ。説明文がない写真も検索できます。',
        'テキスト',
        '共通の空間',
        '海の写真',
      ],
      [
        '少数の見本から分類を学ぶ',
        '作品の特徴を表すベクトルに、見本のラベルを組み合わせて分類器を学習させます。新しい作品に「風景」などのタグを予測できます。',
        'ベクトル',
        '学習済み分類器',
        'タグを予測',
      ],
    ],
    [
      [
        'Find paraphrases',
        'Compare the vector for “calm music” with track descriptions. “Quiet piano piece” can turn up even without a matching word.',
        'Query',
        'Compare text',
        'Similar tracks',
      ],
      [
        'Answer from a reference',
        'Retrieve a passage from a production manual and give it to a language model along with the question. Generation follows retrieval.',
        'Question',
        'Retrieve text',
        'Draft answer',
      ],
      [
        'Suggest a next listen',
        'Start from a favorite track and look for similar features. You can combine several favorites or exclude things the listener already knows.',
        'Favorite',
        'Find similar',
        'Unheard tracks',
      ],
      [
        'Group a collection',
        'Compare works to one another and group those with similar features. You can do this without assigning genre names in advance.',
        'All works',
        'Group by traits',
        'Clusters',
      ],
      [
        'Flag unusual sounds',
        'Flag sounds far from the usual distribution of recordings. A human should listen, since an unusual sound can be a creative choice.',
        'Recording',
        'Usual range',
        'Review audio',
      ],
      [
        'Find photos with words',
        'Use a model trained to align text and images. A phrase like “a calm sea” can retrieve photographs without captions.',
        'Text',
        'Shared space',
        'Sea photos',
      ],
      [
        'Learn from labeled examples',
        'Train a classifier using vectors and example labels. It can then predict tags such as “landscape” for a new piece.',
        'Vector',
        'Classifier',
        'Predict a tag',
      ],
    ],
  )
  const glyphs = [
    ['search', 'file-text', 'list'],
    ['messages-square', 'database', 'bot'],
    ['heart', 'music', 'headphones'],
    ['gallery-horizontal-end', 'shapes', 'boxes'],
    ['audio-lines', 'scan-eye', 'triangle-alert'],
    ['type', 'network', 'image'],
    ['binary', 'sliders-horizontal', 'tags'],
  ]
  const el = $('#uses')
  el.innerHTML = `<div class="choices">${titles.map((s, i) => `<button>${icon(glyphs[i][0])}<span>${s}</span>${icon('chevron-right', 16)}</button>`).join('')}</div><div id="case" class="panel" aria-live="polite"></div>`
  const buttons = el.querySelectorAll('button')
  function render(i) {
    buttons.forEach((b, j) => b.setAttribute('aria-pressed', i === j))
    const [name, text, ...nodes] = examples[i]
    const dots = Array.from({ length: 28 }, (_, j) => {
      const x = ((j % 7) - 3) * 7,
        y = (Math.floor(j / 7) - 1.5) * 10
      const cx = i === 3 ? [-27, 23, 0][j % 3] + x * 0.72 : x * 1.2
      const cy = i === 3 ? [12, 15, -19][j % 3] + y * 0.7 : y * 1.3
      const odd = i === 4 && j === 4
      return `<circle cx="${odd ? 100 : 58 + cx + Math.cos(j) * 4}" cy="${odd ? 10 : 41 + cy + Math.sin(j * 4) * 4}" r="${odd ? 5 : 3.1}" fill="${odd ? '#f58648' : i === 3 ? ['#7f5cec', '#23afcc', '#ef8954'][j % 3] : 'currentColor'}"/>`
    }).join('')
    $('#case').innerHTML =
      `<div class="bar"><span class="eyebrow">${titles[i]}</span>${label()}</div><div class="diagram">${nodes.map((s, j) => `<div><div class="medallion">${j === 1 && (i === 3 || i === 4) ? '<svg viewBox="0 0 116 82" width="100%">' + dots + '</svg>' : icon(glyphs[i][j], 34)}</div><b>${s}</b></div>`).join('<span class="connector"></span>')}</div><h3>${name}</h3><p>${text}</p>`
  }
  buttons.forEach((b, i) => (b.onclick = () => render(i)))
  render(0)
}

export function details({ $, t, icon, pad }, title) {
  const items = t(
    [
      [
        'ベクトルと次元数',
        '特徴を表す数値の並びがベクトルで、数値の個数が次元数です。たとえば [0.2, −0.4, 0.8] は3次元。第2章では一つの言葉や文章につき384個の値を使います。各成分の意味が独立していたり、次元が多いほど精度が上がったりする保証はありません。',
      ],
      [
        'コサイン類似度の計算',
        '長さがゼロでない二つのベクトルの内積を、それぞれの長さの積で割ります。範囲は −1 から 1 で、同じ向きは 1、直角は 0、逆向きは −1 です。負の値が反対語を表すとは限りません。0.8 は「80%同じ」という確率ではありません。',
      ],
      [
        'PCA と UMAP の違い',
        'PCA（主成分分析）は、平均を引いたデータのばらつきが大きい方向から順に、新しい直交する軸を選びます。UMAP は、近くにある点同士のつながりを低次元で再現する方法です。近傍の数や乱数の設定で配置は変わり、離れた集まりの距離や面積の解釈には注意が必要です。',
      ],
      [
        '地図にすると、何が失われる？',
        '第2章の日本語例では、最初の2軸で元のデータの分散の約29%、3軸で約40%を表します。残りの方向にあった違いは見えません。これは「意味を何%保てたか」を示す値ではありません。第5章の2D表示は、公式3D座標の x と y だけを見たものです。',
      ],
      [
        'モデルが変わると、近さも変わる？',
        'どの言語や資料で、どんな課題を学習したかによって、同じ言葉でも表現が異なります。入力できる長さにも上限があります。この教材のテキストモデルは特殊記号を含め最大128トークン（モデルが扱う文字列の単位）です。',
      ],
      [
        '作品の類似性と価値の違い',
        '表現、題材、文体など、どの特徴が近さに強く働いたかは、数値だけからは断定できません。作者の平均は作品群を大まかに表したものです。収録数や版の偏りも影響し、作品の質や作者同士の相性は測れません。',
      ],
      [
        '文章・画像・音楽を比べる条件',
        '次元数が同じでも、別々に学習したベクトルの座標は普通は対応しません。画像と説明文などのペアで学習したモデルや、空間を対応付ける変換が必要です。ここで実測した入力はテキストです。画像と音楽の図は仕組みを伝えるための例です。',
      ],
      [
        'モデル・計算方法・データ出典',
        '第1〜3章のテキストは本ガイド用に作成。ThoughtMap のエンコーダーで各トークンの出力を平均し、パディングは除外しました。第2章は長さを1にそろえ、言語ごとに40件をまとめて PCA にかけています。色は教材上のテーマ分けです。第3章の類似度は実測で、図中のバーコードと生成回答は作例です。',
        '第5章は ThoughtMap の SQLite に残る書籍ベクトルを Gutenberg ID で重複排除し、書誌と公式3D座標に照合した2,999件です。同名の別版も含みます。全63,891件で作成された UMAP 座標と、元の空間で求めた8クラスタのうち抽出分に現れる6種を使っています。ジャンルは書棚分類を簡略化し、一部を編集時に付与しました。作者は選択作品と他作者の作品ベクトルの平均を比較しています。',
      ],
    ],
    [
      [
        'Vectors and dimensions',
        'A vector is a list of numbers. Its dimension is the number of entries. For instance, [0.2, −0.4, 0.8] has three dimensions. Chapter 2 uses 384 numbers per item. Individual components need not have independent meanings, and more dimensions do not guarantee better results.',
      ],
      [
        'Calculating cosine similarity',
        'For two nonzero vectors, divide their dot product by the product of their lengths. The score is 1 for identical directions, 0 at a right angle, and −1 for opposite directions. Negative values do not necessarily mean antonyms. A score of 0.8 is not an 80% probability.',
      ],
      [
        'PCA and UMAP',
        'Principal component analysis selects perpendicular axes in order of decreasing variance in centered data. UMAP aims to preserve neighborhood connections in fewer dimensions. Neighbor settings and randomness affect the layout, and distances between groups or the areas they occupy can be misleading.',
      ],
      [
        'What gets lost on the map?',
        'In the English example, the first two axes capture about 29% of the variance, and three capture about 40%. Differences along other axes disappear. These figures do not measure the percentage of meaning retained. Chapter 5’s 2D view shows only x and y from the official 3D coordinates.',
      ],
      [
        'How the model affects similarity',
        'Training data, languages and objectives shape what a model considers similar. Input length matters too. This text model accepts up to 128 tokens, units of text processed by the model, including special tokens.',
      ],
      [
        'Similarity and artistic value',
        'A score cannot tell us which features, such as style or topic, were decisive. Author averages broadly summarize a sample of works. Coverage and different editions can bias results. The scores say nothing about quality or personal compatibility.',
      ],
      [
        'Comparing text, images and music',
        'Separately trained models usually have unrelated coordinates even if their dimensions match. We need a shared model trained on paired data, such as images and captions, or an alignment between spaces. Measurements here use text. Image and music examples are illustrative.',
      ],
      [
        'Model, calculations and sources',
        'Chapters 1–3 use original example texts. ThoughtMap’s encoder averages token outputs, excluding padding. In Chapter 2, we normalize vectors to unit length and fit PCA to 40 examples per language. Colors mark editorial themes. In Chapter 3 the cosine scores are measured, while the barcodes and generated answer are illustrative.',
        'Chapter 5 uses 2,999 book vectors from ThoughtMap’s SQLite snapshot, deduplicated by Gutenberg ID and matched to catalogue and official 3D coordinates. Different editions remain. The UMAP layout covers 63,891 items. Six of the eight clusters calculated in the original space appear here. Genre tags simplify bookshelf labels, with some manual assignments. Author scores compare the selected work with the mean vector of each other author’s works.',
      ],
    ],
  )
  const model = 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
  const base =
    'https://github.com/flyingbaby24/koseisha-os/tree/3c9a73d9817758bd727fc8603403f4ca5b5d1e9f/10_ThoughtMap'
  const sources = [
    [
      'Hugging Face · ' + model,
      'https://huggingface.co/' + model + '/tree/e8f8c211226b894fcb81acc59f3b34ba3efd5f42',
    ],
    ['ThoughtMap · 3c9a73d · data / official', base + '/data/thoughtmap_db/official'],
    ['ThoughtMap · web / search_utils.py', base + '/web/search_utils.py'],
    ['Gutendex', 'https://gutendex.com/'],
    ['Project Gutenberg', 'https://www.gutenberg.org/'],
  ]
  $('#details').innerHTML =
    `<div>${title(6, t('技術的な仕組みと限界', 'How it works and where it falls short'), t('気になる項目を開いて、計算の仕組みや結果を読むときの注意点を確認できます。', 'Open a topic for the math behind the maps and guidance on reading the results.'))}</div><div class="faq">${items.map(([name, p, p2], i) => `<details><summary><b>${pad(i + 1)}</b>${name}${icon('chevron-down', 19)}</summary><div><p>${p}</p>${p2 ? '<p>' + p2 + '</p>' : ''}${i === 1 ? '<code>cos(A, B) = (A · B) / (‖A‖ × ‖B‖)</code>' : ''}${i === 7 ? sources.map(([text, url]) => `<a href="${url}" target="_blank" rel="noopener noreferrer">${text} ${icon('external-link', 13)}</a>`).join('') : ''}</div></details>`).join('')}</div>`
}
