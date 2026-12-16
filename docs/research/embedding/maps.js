const palette = ['#957cea', '#7554f5', '#158eeb', '#26afab', '#ef8954', '#dc5ab5', '#16b6aa', '#e4526b']
const cosine = (a, b) => {
  let dot = 0,
    aa = 0,
    bb = 0
  a.forEach((v, i) => {
    dot += v * b[i]
    aa += v * v
    bb += b[i] * b[i]
  })
  return Math.min(1, Math.max(-1, dot / Math.sqrt(aa * bb)))
}
function mapMarkup({ icon, group, t, label }, id, books) {
  const button = (name, action, text) =>
    `<button class="round" data-map="${action}" title="${text}" aria-label="${text}">${icon(name, 17)}</button>`
  return `<div class="plot" id="${id}">
    <div class="bar">${label(true)}<b>${books ? 'UMAP · 2,999' : 'PCA · 40'}</b>${group(id + 'dim', ['2D', '3D'], books ? 1 : 0)}</div>
    <div class="map-area">
      <canvas tabindex="0" aria-label="${t('意味空間。矢印キーで移動または回転。下のリストでも選択できます。', 'Semantic space. Use arrow keys to move or rotate, or choose from the list.')}"></canvas>
      <div class="tip" hidden></div>
      <div class="zoom">${button('plus', 'in', t('拡大', 'Zoom in'))}${button('minus', 'out', t('縮小', 'Zoom out'))}${button('rotate-ccw', 'reset', t('表示を戻す', 'Reset view'))}</div>
    </div>
    <div class="plot-bottom"></div>
  </div>`
}
// Orthographic camera. A shared centre and one scale preserve distances on all axes.
function plot({ $, icon, t, bindGroup }, id, data, books, onPick) {
  const wrap = $('#' + id),
    canvas = wrap.querySelector('canvas'),
    ctx = canvas.getContext('2d'),
    tip = wrap.querySelector('.tip')
  let w = 1,
    h = 1,
    projected = [],
    chosen = 0,
    others = [],
    cluster = -1,
    compareId = -1
  let three = books,
    drag = null,
    yaw = 0,
    tilt = 0,
    zoom = 1,
    pan = [0, 0],
    origin
  const bounds = [0, 1, 2].map((k) => {
    const list = data.map((r) => r.p[k])
    return [Math.min(...list), Math.max(...list)]
  })
  const center = bounds.map(([lo, hi]) => (lo + hi) / 2)
  const color = (i) =>
    books
      ? palette[data[i].c]
      : ['#8253e8', '#158dec', '#f58b44', '#12ab9b'][i < 24 ? Math.floor(i / 6) : Math.floor((i - 24) / 4)]
  function reset() {
    yaw = three ? -0.36 : 0
    tilt = three ? 0.25 : 0
    zoom = 1
    pan = [0, 0]
    origin = books ? [4.2, 5.4, 4.3] : center
    wrap.querySelector('.plot-bottom').innerHTML =
      icon(three ? 'rotate-3d' : 'hand', 16) +
      (three ? t('ドラッグで回転', 'Drag to rotate') : t('ドラッグで移動', 'Drag to pan')) +
      ' · ' +
      t('点を選んで探索', 'Select a point to explore')
    draw()
  }
  function draw() {
    tip.hidden = true
    if (!w || !h) return
    const cs = getComputedStyle(document.documentElement)
    const paper = cs.getPropertyValue('--card'),
      ink = cs.getPropertyValue('--text'),
      line = cs.getPropertyValue('--border')
    ctx.clearRect(0, 0, w, h)
    const sy = Math.sin(yaw),
      cy = Math.cos(yaw),
      sx = Math.sin(tilt),
      cx = Math.cos(tilt)
    const scale = zoom * (books ? Math.min(w / 11.6, h / 9.7) : Math.min((w - 54) / 1.23, (h - 62) / 1.08))
    projected = data.map(({ p }, i) => {
      const x = p[0] - origin[0],
        y = p[1] - origin[1],
        z = p[2] - origin[2],
        r = z * cy - x * sy
      return {
        i,
        x: w / 2 + pan[0] + (x * cy + z * sy) * scale,
        y: h / 2 + pan[1] - (y * cx - r * sx) * scale,
        z: three ? r * cx + y * sx : 0,
      }
    })
    const visible = (p) => p.x >= 0 && p.x <= w && p.y >= 0 && p.y <= h
    const circle = (p, r, c, a = 1) => {
      ctx.globalAlpha = a
      ctx.beginPath()
      ctx.arc(p.x, p.y, r, 0, Math.PI * 2)
      ctx.fillStyle = c
      ctx.fill()
    }
    const segment = (a, b, clr, alpha, width) => {
      ctx.beginPath()
      ctx.moveTo(a.x, a.y)
      ctx.lineTo(b.x, b.y)
      ctx.globalAlpha = alpha
      ctx.lineWidth = width
      ctx.strokeStyle = clr
      ctx.stroke()
    }
    if (!books) {
      const o = { x: w / 2 + pan[0], y: h / 2 + pan[1] }
      if (three) {
        for (let i = -6; i <= 6; i++) {
          function grid(x, z) {
            return {
              x: o.x + (x * cy + z * sy) * scale,
              y: o.y + (0.44 * cx + (z * cy - x * sy) * sx) * scale,
            }
          }
          segment(grid(-0.6, i * 0.1), grid(0.6, i * 0.1), ink, 0.105, 1)
          segment(grid(i * 0.1, -0.6), grid(i * 0.1, 0.6), ink, 0.105, 1)
        }
      } else {
        const x = o.x - origin[0] * scale,
          y = o.y + origin[1] * scale
        segment({ x: 0, y }, { x: w, y }, ink, 0.115, 1)
        segment({ x, y: 0 }, { x, y: h }, ink, 0.115, 1)
        ctx.globalAlpha = 0.55
        ctx.fillStyle = ink
        ctx.font = '11px Inter'
        ctx.fillText('PC1', w - 35, y - 8)
        ctx.fillText('PC2', x + 9, 16)
      }
    }
    const a = projected[chosen]
    ctx.setLineDash([4, 4])
    others.forEach((i, j) => segment(a, projected[i], color(chosen), j ? 0.54 : 0.95, j ? 1.2 : 1.8))
    ctx.setLineDash([])
    for (const p of projected.filter(visible).sort((a, b) => a.z - b.z)) {
      const factor = Math.max(0.55, Math.min(1.35, 1 + p.z * (books ? 0.08 : 0.45)))
      const c = color(p.i)
      const dim = cluster !== -1 && data[p.i].c !== cluster
      if (!books) circle(p, 11 * factor, c, 0.12)
      circle(p, (books ? 2.5 : 5) * factor, c, dim ? 0.07 : Math.min(1, (books ? 0.68 : 0.87) * factor))
    }
    const active = [chosen, ...others],
      rects = []
    for (const i of active.slice().reverse()) {
      const p = projected[i],
        r = i === chosen ? 9 : 6
      circle(p, r + 9, color(i), 0.18)
      circle(p, r + 3, paper)
      circle(p, r, color(i))
    }
    const labels = books
      ? [chosen]
      : [...new Set([...active, 0, 2, 6, 12, 18, 21, 14, 4, 9, 16, 19, 23, 7, 13, 20, 5])]
    ctx.font = '600 12px Inter,JP,sans-serif'
    ctx.textBaseline = 'middle'
    for (const i of labels) {
      const p = projected[i]
      if (!visible(p)) continue
      const prefix = books ? '' : i === chosen ? 'A · ' : i === compareId ? 'B · ' : ''
      const strong = active.includes(i),
        text = prefix + data[i].t
      let str = text,
        limit = Math.min(w * 0.42, books ? 195 : 150)
      if (ctx.measureText(str).width > limit) {
        while (str.length > 1 && ctx.measureText(str + '…').width > limit) str = str.slice(0, -1)
        str += '…'
      }
      const width = ctx.measureText(str).width + (strong ? 18 : 4),
        height = strong ? 26 : 18
      const offsets = [-1, 1, -1.9, 1.9]
      for (const off of offsets) {
        const x = Math.max(3, Math.min(w - width - 3, p.x - width / 2)),
          y = p.y + off * (strong ? 30 : 21) - height / 2
        if (
          y < 2 ||
          y + height > h - 2 ||
          rects.some(
            (r) => x < r.x + r.w + 4 && x + width + 4 > r.x && y < r.y + r.h + 3 && y + height + 3 > r.y,
          )
        )
          continue
        if (
          !strong &&
          projected.some((q) => q.x > x - 4 && q.x < x + width + 4 && q.y > y - 3 && q.y < y + height + 3)
        )
          continue
        rects.push({ x, y, w: width, h: height })
        ctx.globalAlpha = 1
        if (strong) {
          ctx.fillStyle = paper
          ctx.strokeStyle = i === chosen ? color(i) : line
          ctx.lineWidth = 1.1
          ctx.beginPath()
          ctx.roundRect(x, y, width, height, 7)
          ctx.fill()
          ctx.stroke()
        }
        ctx.fillStyle = ink
        ctx.fillText(str, x + (strong ? 9 : 2), y + height / 2 + 0.5)
        break
      }
    }
    ctx.textBaseline = 'alphabetic'
    ctx.globalAlpha = 1
  }
  function focus() {
    if (w <= 1) return
    if (
      zoom > 1 ||
      !projected[chosen] ||
      projected[chosen].x < 33 ||
      projected[chosen].y < 38 ||
      projected[chosen].x > w - 33 ||
      projected[chosen].y > h - 38
    ) {
      origin = data[chosen].p
      pan = [0, 0]
    }
  }
  function magnify(d) {
    zoom = Math.max(books ? 0.31 : 0.55, Math.min(6, zoom * d))
    if (zoom > 1) {
      origin = data[chosen].p
      pan = [0, 0]
    } else {
      origin = books ? [4.2, 5.4, 4.3] : center
      pan = [0, 0]
    }
    draw()
  }
  function move(x, y) {
    if (three) {
      yaw += x * 0.012
      tilt += y * 0.012
    } else {
      pan[0] += x
      pan[1] += y
    }
    draw()
  }
  function nearest(e) {
    const rect = canvas.getBoundingClientRect(),
      x = e.clientX - rect.x,
      y = e.clientY - rect.y
    let found,
      dist = books ? 13 : 19
    for (const p of projected) {
      if (cluster !== -1 && data[p.i].c !== cluster) continue
      const d = Math.hypot(p.x - x, p.y - y)
      if (d < dist) {
        found = p
        dist = d
      }
    }
    return found
  }
  canvas.onpointerdown = (e) => {
    drag = { x: e.clientX, y: e.clientY, moved: false }
    canvas.setPointerCapture(e.pointerId)
  }
  canvas.onpointermove = (e) => {
    if (drag) {
      const x = e.clientX - drag.x,
        y = e.clientY - drag.y
      if (drag.moved || Math.hypot(x, y) > 4) {
        drag = { x: e.clientX, y: e.clientY, moved: true }
        move(x, y)
      }
    } else {
      const p = nearest(e)
      tip.hidden = !p
      canvas.style.cursor = p ? 'pointer' : 'grab'
      if (p) {
        tip.textContent = data[p.i].t
        tip.style.left = Math.max(0, Math.min(w - tip.offsetWidth, p.x - tip.offsetWidth / 2)) + 'px'
        tip.style.top = (p.y > tip.offsetHeight + 20 ? p.y - tip.offsetHeight - 14 : p.y + 14) + 'px'
      }
    }
  }
  canvas.onpointerleave = () => {
    tip.hidden = true
  }
  canvas.onpointerup = (e) => {
    if (drag && !drag.moved) {
      const p = nearest(e)
      if (p) onPick(p.i)
    }
    drag = null
  }
  canvas.onlostpointercapture = () => {
    drag = null
  }
  canvas.onkeydown = (e) => {
    const dir = { ArrowRight: [18, 0], ArrowLeft: [-18, 0], ArrowUp: [0, -18], ArrowDown: [0, 18] }[e.key]
    if (dir) {
      e.preventDefault()
      move(...dir)
    }
    if (e.key === '+' || e.key === '-') magnify(e.key === '+' ? 1.4 : 1 / 1.4)
  }
  bindGroup(id + 'dim', (v) => {
    three = !!v
    reset()
  })
  wrap
    .querySelectorAll('[data-map]')
    .forEach(
      (el) =>
        (el.onclick = () =>
          el.dataset.map === 'reset' ? reset() : magnify(el.dataset.map === 'in' ? 1.45 : 1 / 1.45)),
    )
  reset()
  const resize = new ResizeObserver(() => {
    const scale = Math.min(2, devicePixelRatio)
    w = canvas.clientWidth
    h = canvas.clientHeight
    canvas.width = w * scale
    canvas.height = h * scale
    ctx.scale(scale, scale)
    draw()
  })
  resize.observe(canvas)
  window.addEventListener('colors', draw)
  document.fonts.ready.then(draw)
  return {
    select(i, edges, c = -1, b = -1) {
      chosen = i
      compareId = b
      others = edges
      cluster = c
      focus()
      draw()
    },
    destroy() {
      resize.disconnect()
      window.removeEventListener('colors', draw)
    },
  }
}
export function lab(ui, d) {
  const { $, icon, html, t } = ui,
    items = d.items
  const root = $('#lab')
  const options =
    items
      .map(
        (r, i) =>
          (i === 0 || i === d.nWords
            ? (i ? '</optgroup>' : '') +
              '<optgroup label="' +
              (i ? t('文章', 'Sentences') : t('単語', 'Words')) +
              '">'
            : '') +
          '<option value="' +
          i +
          '">' +
          html(r.t) +
          '</option>',
      )
      .join('') + '</optgroup>'
  const select = (name, title) =>
    `<label><span><b class="letter">${name}</b>${title}</span><select id="${name}">${options}</select></label>`
  root.innerHTML = `<div class="panel lab-panel">${mapMarkup(ui, 'pca', false)}
    <div class="compare">
      ${select('A', t('基準にする言葉', 'Anchor'))}
      ${select('B', t('比較する言葉', 'Compare with'))}
      <div class="quick"><button id="close">${t('近い例', 'Closest')}</button><button id="far">${t('遠い例', 'Farthest')}</button></div>
      <div id="reading" aria-live="polite"></div>
      <details id="vectors"><summary>${icon('binary', 17)}${t('ベクトル値を見る', 'Show vectors')} <span>384D</span>${icon('chevron-down', 16)}</summary><div></div></details>
    </div>
    <div id="neighbors"></div>
  </div>
  <p class="aside">${icon('info', 18)}${t('コサイン類似度は、元の384次元のベクトルの向きから計算します。地図は PCA（主成分分析）で情報を圧縮したものです。見た目の距離と数値の順番が入れ替わることもあります。', 'Cosine similarity compares directions in the original 384 dimensions. PCA (principal component analysis) compresses the data, so the closest dots on screen may differ from the closest vectors.')}</p>`
  let a = 24,
    b = 25,
    rank = []
  function pick(i) {
    a = i
    rank = items
      .map((r, j) => ({ j, val: cosine(items[a].v, r.v) }))
      .filter((r) => r.j !== a)
      .sort((x, y) => y.val - x.val)
    b = rank.find((r) => a < d.nWords === r.j < d.nWords).j
    update()
  }
  function update() {
    $('#A').value = a
    $('#B').value = b
    const score = cosine(items[a].v, items[b].v)
    $('#reading').innerHTML =
      `<div class="bar"><span>${t('コサイン類似度', 'Cosine similarity')}</span><strong>${score.toFixed(3)}</strong></div><div class="meter"><i style="left:${(1 + score) * 50}%"></i></div>
      <div class="bar"><span>−1</span><span>0</span><span>1</span></div>
      <div class="small">${t('1 に近いほど、ベクトルの向きが似ています。', 'Closer to 1 means more similar directions.')}</div>`
    const vectors = [items[a].v, items[b].v]
    const max = Math.max(...vectors.flat().map(Math.abs))
    const strips = vectors
      .map(
        (v, j) =>
          '<div><b>' +
          ['A', 'B'][j] +
          '</b>' +
          v
            .slice(0, 32)
            .map(
              (n) =>
                '<i style="background:' +
                (n >= 0 ? 'var(--purple)' : '#f38842') +
                ';opacity:' +
                (Math.abs(n) / max + 0.06) +
                '"></i>',
            )
            .join('') +
          '</div>',
      )
      .join('')
    $('#vectors>div').innerHTML =
      `<div class="strips">${strips}</div><p class="small">${t('上は先頭32次元。紫は正、オレンジは負で、濃いほど絶対値が大きくなります。表は長さを1にそろえた全384次元の値です。', 'First 32 dimensions above. Purple is positive and orange negative. Darker means larger magnitude. The table lists all 384 components of both unit vectors.')}</p><div class="vector-list" tabindex="0"><table><thead><tr><th>#</th><th>A</th><th>B</th></tr></thead><tbody>${items[a].v.map((_, i) => `<tr><td>${i + 1}</td>${vectors.map((v) => '<td>' + v[i].toFixed(5) + '</td>').join('')}</tr>`).join('')}</tbody></table></div>`
    $('#neighbors').innerHTML =
      `<h4>${t('A に近い言葉', 'Nearest to A')}</h4>` +
      rank
        .slice(0, 3)
        .map(
          (r) =>
            `<button data-n="${r.j}" aria-pressed="${r.j === b}"><span>${html(items[r.j].t)}</span><b>${r.val.toFixed(3)}</b></button>`,
        )
        .join('')
    chart.select(
      a,
      [...new Set([b, ...rank.slice(0, 3).map((r) => r.j)])].filter((i) => i !== a),
      -1,
      b,
    )
  }
  const chart = plot(ui, 'pca', items, false, pick)
  $('#A').onchange = (e) => pick(+e.target.value)
  $('#B').onchange = (e) => {
    b = +e.target.value
    update()
  }
  const sameKind = (r) => a < d.nWords === r.j < d.nWords
  $('#close').onclick = () => {
    b = rank.find(sameKind).j
    update()
  }
  $('#far').onclick = () => {
    b = rank.findLast(sameKind).j
    update()
  }
  $('#neighbors').onclick = (e) => {
    const el = e.target.closest('button')
    if (el) {
      b = +el.dataset.n
      update()
    }
  }
  ui.pick = pick
  pick(a)
  return () => {
    chart.destroy()
    delete ui.pick
  }
}

export function library(ui, data) {
  const { $, icon, html, t, group, bindGroup } = ui
  const tags = t(
    [
      '未分類',
      '冒険',
      '恋愛',
      'SF・幻想',
      '戯曲',
      'ミステリー',
      '児童文学',
      '詩',
      '哲学',
      '随筆・書簡',
      '小説',
      '短編',
      '伝記',
      '神話・伝承',
      '宗教',
      'ユーモア',
    ],
    [
      'Unclassified',
      'Adventure',
      'Romance',
      'SF & fantasy',
      'Drama',
      'Mystery',
      'Children’s',
      'Poetry',
      'Philosophy',
      'Essays & letters',
      'Novel',
      'Short stories',
      'Biography',
      'Myth & folklore',
      'Religion',
      'Humor',
    ],
  )
  const jp = {
    2701: '白鯨',
    1342: '高慢と偏見',
    84: 'フランケンシュタイン',
    1513: 'ロミオとジュリエット',
    11: '不思議の国のアリス',
    2554: '罪と罰',
    1184: 'モンテ・クリスト伯',
    43: 'ジキルとハイド',
    345: '吸血鬼ドラキュラ',
    1260: 'ジェーン・エア',
    768: '嵐が丘',
    35: 'タイム・マシン',
    22566: 'ドロシーとオズの魔法使い',
    514: '若草物語',
    25344: '緋文字',
    4300: 'ユリシーズ',
    2600: '戦争と平和',
    36: '宇宙戦争',
    5200: '変身',
    174: 'ドリアン・グレイの肖像',
    1400: '大いなる遺産',
    120: '宝島',
    74: 'トム・ソーヤーの冒険',
    16: 'ピーター・パン',
    55: 'オズの魔法使い',
  }
  const name = (d) => html(t(jp[d.g] || d.t, d.t))
  const author = (d) => html(d.a || t('著者情報なし', 'Author not listed'))
  const counts = new Map()
  data.forEach((d) => counts.set(d.c, (counts.get(d.c) || 0) + 1))
  const readings = {
    11: t(
      '『ドロシーとオズの魔法使い』にも、少女が未知の世界を旅するという共通点があります。',
      'Dorothy and the Wizard in Oz also follows a girl on a journey through an unfamiliar world.',
    ),
    1342: t(
      '『若草物語』も、姉妹のつながりや結婚をめぐる選択を描いています。',
      'Little Women also explores bonds between sisters and choices about marriage.',
    ),
    1513: t(
      '『緋文字』と読み比べると、個人の愛と社会の規範が衝突する場面が見えてきます。',
      'Look for the conflict between personal love and social rules in The Scarlet Letter.',
    ),
    2701: t(
      '『ユリシーズ』も、旅の物語に多彩な文体や語り手の視点を織り込みます。',
      'Ulysses also weaves shifts in style and point of view into a journey.',
    ),
    84: t(
      '『ジェーン・エア』にも、自らの孤独を一人称で語る人物が登場します。',
      'Jane Eyre also features a narrator who speaks in the first person about isolation.',
    ),
  }
  const keys = [...counts.keys()].sort()
  const dot = (c) => `<i class="dot" style="background:${palette[c]}"></i>`
  const root = $('#library')
  root.innerHTML = `<div class="panel">
    <div class="find-books">
     <label for="booksearch">${icon('search', 18)}<input id="booksearch" type="search" autocomplete="off" placeholder="${t('作品名・作者名・書籍 ID で検索', 'Title, author or Gutenberg ID')}" aria-label="${t('作品を検索', 'Find a work')}"></label>
     <div id="matches" hidden></div>
     <div class="presets">${[9, 2, 5, 1].map((i) => `<button data-book="${i}">${name(data[i])}</button>`).join('')}</div>
    </div>
    <div class="library-grid">
      <div>${mapMarkup(ui, 'umap', true)}
        <div class="clusters"><span>${t('クラスタ', 'Clusters')}</span>${[-1, ...keys].map((c) => `<button data-cluster="${c}">${c < 0 ? t('すべて', 'All') : dot(c) + 'C' + c}</button>`).join('')}</div>
        <div id="clusterInfo" class="small"></div>
      </div>
      <div class="work-detail">
        <div id="work"></div>
        ${group('relations', t(['近い作品', '異ジャンル', '作者'], ['Similar', 'Other genres', 'Authors']))}
        <div id="related"></div><div id="bookNote" class="small"></div>
      </div>
    </div>
  </div><p class="small source-note">${t('ThoughtMap 収録の公開書籍から 2,999 件を抽出。座標は公式の UMAP（近傍関係を重視した次元削減）を使用し、近さは抽出分の384次元ベクトルから計算しています。', '2,999 public books from ThoughtMap. Coordinates come from its official UMAP projection, which emphasizes local neighborhoods. Similarities are calculated from the subset’s 384-dimensional vectors.')}</p>`
  let i = 9,
    tab = 0,
    cluster = -1
  const chart = plot(ui, 'umap', data, true, pick)
  const input = $('#booksearch'),
    matches = $('#matches')
  const searchables = data.map((d) => [d.t, d.a, jp[d.g] || '', d.g].join(' ').toLowerCase())
  input.oninput = () => {
    const q = input.value.toLowerCase().trim()
    const result = []
    searchables.forEach((s, j) => {
      if (q && s.includes(q)) result.push(j)
    })
    matches.hidden = !q
    matches.innerHTML = result.length
      ? result
          .slice(0, 60)
          .map(
            (j) =>
              `<button data-book="${j}">${name(data[j])}<span>${author(data[j])} · #${data[j].g}</span></button>`,
          )
          .join('') +
        (result.length > 60
          ? '<p class="small">' +
            t(
              '上位60件を表示。検索語を追加して絞り込めます。',
              'First 60 shown. Type more to narrow results.',
            ) +
            '</p>'
          : '')
      : '<p>' +
        t(
          '該当する作品がありません。原題や作者の姓でもお試しください。',
          'No works found. Try the original title or surname.',
        ) +
        '</p>'
  }
  input.onkeydown = (e) => {
    if (e.key === 'Enter' && !matches.hidden) matches.querySelector('button')?.click()
    if (e.key === 'Escape') matches.hidden = true
  }
  input.onfocus = input.oninput
  function close(e) {
    if (!e.target.closest('.find-books')) matches.hidden = true
  }
  document.addEventListener('click', close)
  function pick(j) {
    i = j
    if (cluster !== data[i].c) cluster = -1
    matches.hidden = true
    input.value = ''
    update()
  }
  root.onclick = (e) => {
    const el = e.target.closest('button')
    if (!el) return
    if (el.dataset.book !== undefined) pick(+el.dataset.book)
    if (el.dataset.cluster !== undefined) {
      cluster = +el.dataset.cluster
      if (cluster >= 0 && cluster !== data[i].c) i = data.findIndex((d) => d.c === cluster)
      update()
    }
  }
  function update() {
    const d = data[i]
    const rows = [d.near, d.cross, d.authors][tab]
    const [other, s] = d.other[0]
    $('#work').innerHTML = `<div class="bar"><span class="badge">${dot(d.c)}C${d.c} · ${tags[d.k]}</span>
      <a class="small" target="_blank" rel="noopener noreferrer" href="https://www.gutenberg.org/ebooks/${d.g}">Gutenberg #${d.g} ${icon('external-link', 13)}</a></div>
      <h3>${name(d)}</h3><p class="small">${author(d)}</p>`
    $('#related').innerHTML =
      (tab === 2
        ? `<p class="small">${t('別の作者の作品ベクトルの平均と比較。下段はその作者の中で最も近い一作です。', 'Compared with each other author’s average vector. Open their closest book below.')}</p>`
        : tab === 1
          ? `<p class="small">${t('別のジャンルの中から、特徴の近い別の作者の作品を表示。', 'Nearest works by other authors with a different genre label.')}</p>`
          : '') +
      rows
        .map(([j, v, count]) => {
          const r = data[j]
          return `<button class="result" data-book="${j}">${dot(r.c)}<span><b>${tab === 2 ? author(r) : name(r)}</b>
          <small>${tab === 2 ? count + t('作 · ', ' works · ') + name(r) : '#' + r.g + ' · ' + tags[r.k] + ' · ' + author(r)}</small></span><em>${v.toFixed(3)}</em>${icon('chevron-right', 15)}</button>`
        })
        .join('') +
      (!rows.length
        ? '<p class="small">' +
          t(
            'この作品はジャンル未分類です。別の作品を選んでください。',
            'This work has no genre tag. Try a different title.',
          ) +
          '</p>'
        : '')
    document
      .querySelectorAll('[data-cluster]')
      .forEach((b) => b.setAttribute('aria-pressed', +b.dataset.cluster === cluster))
    $('#clusterInfo').innerHTML = `<span>C${d.c} · ${counts.get(d.c)}${t('作品', ' works')}</span>
      <button data-book="${other}">${t('別のクラスタで最も近い作品', 'Closest in a different cluster')} → ${dot(data[other].c)}C${data[other].c} ${name(data[other])} (${s.toFixed(3)})</button>`
    $('#bookNote').textContent =
      tab === 2
        ? t(
            '数値は作品と作者の平均ベクトルのコサイン類似度です。',
            'Cosine similarity between this work and each author’s mean vector.',
          )
        : t(
            '数値はコサイン類似度。別版は書籍 ID で区別します。',
            'Cosine similarity scores. IDs distinguish different editions.',
          )
    if (tab === 1 && readings[d.g]) {
      const note = document.createElement('p')
      note.className = 'small interpretation'
      note.textContent =
        t('読み比べのヒント（編集例）　', 'Editorial observation · ') +
        readings[d.g] +
        t(' 類似度の理由は数値だけでは特定できません。', ' The score alone cannot explain why.')
      $('#bookNote').append(note)
    }
    chart.select(
      i,
      rows.map((row) => row[0]),
      cluster,
    )
  }
  bindGroup('relations', (v) => {
    tab = v
    update()
  })
  update()
  return () => {
    chart.destroy()
    document.removeEventListener('click', close)
  }
}
