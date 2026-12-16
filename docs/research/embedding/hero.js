// Abstract illustration only. The measured PCA and UMAP views live in maps.js.
export function hero(root, icon, t, explore) {
  const canvas = root.querySelector('canvas'),
    ctx = canvas.getContext('2d')
  const reduce = matchMedia('(prefers-reduced-motion: reduce)')
  const dots = [],
    links = [],
    tracks = []
  const groups = [
    [208, 166, 14, 103, 62, -0.45, '#7752f5', '#b697ff'],
    [452, 203, -38, 89, 53, 0.64, '#ff884a', '#ffb582'],
    [312, 353, 22, 114, 57, -0.27, '#288cea', '#59dce3'],
  ]
  const pins = [
    [169, 140, 16, 0, 0, 'cat', -43, -47],
    [270, 192, 35, 0, 2, 'dog', 36, 50],
    [429, 150, 4, 1, 12, 'music', 52, -45],
    [507, 239, 12, 1, 13, 'piano', 35, 49],
    [221, 355, 8, 2, 6, 'waves', -49, 31],
    [382, 370, 27, 2, 7, 'audio-lines', 50, 40],
  ]
  let seed = 1194
  function random() {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
    return seed / 4294967296
  }
  const gauss = () => Math.sqrt(-2 * Math.log(1 - random())) * Math.cos(6.283 * random())
  for (const [cx, cy, cz, rx, ry, angle, color, light] of groups) {
    const start = dots.length
    for (let i = 0; i < 1250; i++) {
      const size = random(),
        tail = i < 240
      let x = gauss() * rx * (tail ? 0.87 : 0.52),
        y = gauss() * ry * (tail ? 0.92 : 0.53),
        z = gauss() * 52
      y += ((x * x) / rx / rx - 0.3) * ry * 0.22 + Math.sin(x / 50 + z / 62) * ry * 0.31
      const dot = [
        cx + x * Math.cos(angle) - y * Math.sin(angle),
        cy + y * Math.cos(angle) + x * Math.sin(angle),
        cz + z,
        0.55 + size ** 3 * 2.2 + (random() < 0.035 ? 1.6 : 0),
        random() > 0.27 ? color : light,
        0.24 + random() * 0.65,
      ]
      if (dot[0] < 10 || dot[0] > 636 || dot[1] < 10 || dot[1] > 490) continue
      if (tail) dot[5] *= 0.67
      if (i < 185)
        for (let j = start; j < dots.length; j++) {
          const p = dots[j]
          if ((dot[0] - p[0]) ** 2 + (dot[1] - p[1]) ** 2 + (dot[2] - p[2]) ** 2 < 2350) links.push([p, dot])
        }
      dots.push(dot)
    }
  }
  // Sweeping strands between the clouds.
  for (const [a, b, c, d, e, f, g, h, ci] of [
    [88, 262, 137, 42, 404, 25, 543, 202, 0],
    [163, 151, 12, 373, 235, 499, 459, 349, 2],
    [234, 368, 431, 423, 624, 282, 498, 163, 1],
    [158, 150, 274, 77, 274, 408, 442, 309, 0],
    [118, 351, 325, 503, 327, 89, 527, 194, 2],
  ]) {
    const spline = (u, k) => {
      const v = 1 - u
      return [
        v ** 3 * a + 3 * v * v * u * (c + k) + 3 * v * u * u * e + u ** 3 * g,
        v ** 3 * b + 3 * v * v * u * d + 3 * v * u * u * (f + k) + u ** 3 * h,
        100 * Math.sin(6.28 * u + ci) + k,
      ]
    }
    for (let k = -2; k <= 2; k++) {
      const line = []
      for (let j = 0; j <= 70; j++) line.push(spline(j / 70, k * 11))
      tracks.push([line, groups[ci][6], k === 0 ? 0.32 : 0.1])
    }
    for (let i = 0; i < 260; i++) {
      const p = spline(random(), gauss() * 15)
      p[0] += gauss() * 6
      p[1] += gauss() * 6
      dots.push([...p, 0.6 + random() ** 4 * 1.2, groups[ci][6], random() * 0.5 + 0.16])
    }
  }
  const labels = pins.map((p) => {
    const el = document.createElement('button')
    el.className = 'pin'
    el.style.setProperty('--pin', groups[p[3]][6])
    el.innerHTML =
      icon(p[5]) +
      t(
        ...{
          0: ['猫', 'Cat'],
          2: ['犬', 'Dog'],
          6: ['海', 'Sea'],
          7: ['波', 'Waves'],
          12: ['音楽', 'Music'],
          13: ['ピアノ', 'Piano'],
        }[p[4]],
      )
    el.onclick = () => explore(p[4])
    root.append(el)
    return el
  })
  let yaw = 0,
    tilt = 0,
    time = 0,
    down = null,
    shown = false,
    frame = 0,
    last = 0,
    auto = !reduce.matches
  const pause = root.querySelector('.pause')
  function sync() {
    pause.innerHTML = icon(auto ? 'pause' : 'play')
    pause.title = pause.ariaLabel = auto ? t('動きを止める', 'Pause motion') : t('動かす', 'Animate')
  }
  sync()
  function line(a, b, color, alpha, width = 1) {
    ctx.beginPath()
    ctx.moveTo(a[0], a[1])
    ctx.lineTo(b[0], b[1])
    ctx.strokeStyle = color
    ctx.globalAlpha = alpha
    ctx.lineWidth = width
    ctx.stroke()
  }
  function circle(x, y, r, color, opacity) {
    ctx.beginPath()
    ctx.arc(x, y, r, 0, Math.PI * 2)
    ctx.fillStyle = color
    ctx.globalAlpha = opacity
    ctx.fill()
  }
  function draw() {
    const size = canvas.offsetWidth / 640,
      scale = canvas.width / 640
    ctx.setTransform(scale, 0, 0, scale, 0, 0)
    ctx.clearRect(0, 0, 640, 510)
    const ay = yaw + 0.2 * Math.sin(time / 4900),
      ax = tilt + 0.095 * Math.sin(time / 3100)
    const sy = Math.sin(ay),
      cy = Math.cos(ay),
      sx = Math.sin(ax),
      cx = Math.cos(ax)
    function project([xx, yy, z]) {
      const x = xx - 320,
        y = yy - 245,
        q = z * cy - x * sy,
        Z = q * cx + y * sx
      const m = 1 + Z / 1150
      return [320 + (x * cy + z * sy) * m, 245 + (y * cx - q * sx) * m, m]
    }
    for (const [points, c, alpha] of tracks) {
      ctx.beginPath()
      for (const p of points) {
        const [x, y] = project(p)
        ctx.lineTo(x, y)
      }
      ctx.globalAlpha = alpha
      ctx.lineWidth = 0.9
      ctx.strokeStyle = c
      ctx.stroke()
    }
    for (const p of dots) p.screen = project(p)
    for (const [a, b] of links) line(a.screen, b.screen, b[4], 0.2, 0.75)
    for (const p of dots) {
      const [x, y, m] = p.screen
      const fade = Math.max(0, Math.min(1, x / 72, (640 - x) / 70, y / 45, (492 - y) / 55))
      circle(x, y, p[3] * m, p[4], Math.min(0.97, p[5] * m * m * fade))
    }
    const projected = pins.map(project)
    ctx.setLineDash([3, 4])
    for (const [i, j] of [
      [0, 1],
      [2, 3],
      [4, 5],
      [1, 4],
      [1, 2],
      [3, 5],
    ])
      line(projected[i], projected[j], groups[pins[i][3]][6], 0.75, 1.1)
    ctx.setLineDash([])
    const rects = []
    for (let i = 0; i < pins.length; i++) {
      const p = pins[i],
        el = labels[i],
        color = groups[p[3]][6],
        [x, y] = projected[i]
      const w = el.offsetWidth / size / 2 + 3,
        h = el.offsetHeight / size / 2 + 5
      const lx = Math.max(w, Math.min(640 - w, x + p[6])),
        guess = y + p[7]
      let ly = guess
      for (const off of [0, -2 * h, 2 * h, -4 * h, 4 * h, -6 * h, 6 * h]) {
        ly = Math.min(487 - h, Math.max(h, guess + off))
        if (!rects.some((r) => Math.abs(r[0] - lx) < r[2] + w && Math.abs(r[1] - ly) < 2 * h)) break
      }
      rects.push([lx, ly, w])
      el.style.transform = 'translate(-50%,-50%) translate(' + lx * size + 'px,' + ly * size + 'px)'
      line([x, y], [lx, ly], color, 0.92, 1.2)
      circle(x, y, 15, color, 0.16)
      circle(x, y, 9, 'white', 0.98)
      circle(x, y, 6.6, color, 1)
    }
  }
  function render(now) {
    if (auto && shown && !down && now - last > 40) {
      time += Math.min(now - last, 70)
      last = now
      draw()
    }
    if (auto && shown) frame = requestAnimationFrame(render)
  }
  function schedule() {
    cancelAnimationFrame(frame)
    if (auto && shown) frame = requestAnimationFrame(render)
  }
  const resize = new ResizeObserver(() => {
    canvas.width = Math.ceil(canvas.offsetWidth * Math.min(2, devicePixelRatio))
    canvas.height = Math.ceil((canvas.width * 510) / 640)
    draw()
  })
  resize.observe(canvas)
  const vis = new IntersectionObserver((entries) => {
    shown = entries[0].isIntersecting
    schedule()
  })
  vis.observe(canvas)
  canvas.onpointerdown = (e) => {
    down = [e.clientX, e.clientY, yaw, tilt]
    canvas.setPointerCapture(e.pointerId)
  }
  canvas.onpointermove = (e) => {
    if (down) {
      yaw = down[2] + (e.clientX - down[0]) * 0.009
      tilt = down[3] - (e.clientY - down[1]) * 0.008
      draw()
    }
  }
  canvas.onlostpointercapture = () => {
    down = null
  }
  pause.onclick = () => {
    auto = !auto
    sync()
    schedule()
  }
  root.querySelector('.reset').onclick = () => {
    tilt = yaw = time = 0
    draw()
  }
  return () => {
    cancelAnimationFrame(frame)
    vis.disconnect()
    resize.disconnect()
  }
}
