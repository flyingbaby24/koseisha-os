(function(){var d=document.documentElement,b=document.querySelector('[data-motion-toggle]');function paint(){var on=d.dataset.motion!=='off';if(b){b.setAttribute('aria-pressed',on);b.querySelector('[data-motion-text]').textContent=on?b.dataset.on:b.dataset.off}}paint();if(b)b.addEventListener('click',function(){var on=d.dataset.motion!=='off';d.dataset.motion=on?'off':'on';try{localStorage.setItem('jinn-motion',d.dataset.motion)}catch(e){}paint();document.dispatchEvent(new CustomEvent('jinn-motion'))})})();
// Candidate C: the constellation. Canvas 2D, no libraries. Every star is also a button in the index
// and a link in the directory, so the canvas is an enhancement and is hidden from assistive technology.
(function () {
  var data = JSON.parse(document.getElementById('uni-data').textContent);
  var cv = document.getElementById('uni'), ctx = cv.getContext('2d'), stage = cv.parentNode;
  var rail = stage.querySelector('.rail'), panel = stage.querySelector('.panel'), copy = stage.querySelector('.uni-copy');
  var COLORS = { research: '#7fd8f0', game: '#f2b55c', art: '#f08fb6', rights: '#ff7a59', tool: '#9db4ff', body: '#8fe0a6' };
  var PAPER = '236,232,223';
  var W = 0, H = 0, dpr = 1, free, hubs = [], nodes = [], pts = null, sel = null, hov = null, fld = null, dust = null, dustAt = null, visible = true, clock = 0, last = 0, raf = 0;
  var byId = {};
  data.nodes.forEach(function (n) { byId[n.id] = n; });
  var motion = function () { return document.documentElement.dataset.motion !== 'off'; };
  var desktop = function () { return getComputedStyle(rail).display !== 'none'; };

  function size() {
    var r = cv.getBoundingClientRect();
    dpr = Math.min(window.devicePixelRatio || 1, 2); W = r.width; H = r.height;
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    var d = desktop();
    var left = d ? rail.getBoundingClientRect().right - r.left : 0;
    var right = d ? panel.getBoundingClientRect().left - r.left : W;
    var top = d ? copy.getBoundingClientRect().bottom - r.top : 0;
    free = { x: left, y: top, w: right - left, h: H - top };
    // Each field gets a share of the circle in proportion to its number of projects.
    var counts = data.areas.map(function (a) { return data.nodes.filter(function (n) { return n.area === a.id; }).length; });
    var total = counts.reduce(function (m, c) { return m + c + 1.6; }, 0), acc = 0;
    var unit = Math.max(26, Math.min(58, Math.min(free.w, free.h) * 0.085));
    hubs = data.areas.map(function (a, i) {
      var share = (counts[i] + 1.6) / total, ang = -Math.PI / 2 + (acc + share / 2 - (counts[0] + 1.6) / total / 2) * Math.PI * 2;
      acc += share;
      var ring = counts[i] > 1 ? unit * (0.7 + 0.2 * counts[i]) : 0.0001;
      return { id: a.id, name: a.name, ang: ang, ring: ring, x: free.x + free.w / 2 + Math.cos(ang) * (free.w / 2 - ring - (d ? 120 : 30)), y: free.y + free.h / 2 + Math.sin(ang) * (free.h / 2 - ring - 34) };
    });
    nodes = [];
    hubs.forEach(function (h) {
      var mine = data.nodes.filter(function (n) { return n.area === h.id; });
      mine.forEach(function (n, k) {
        nodes.push({ id: n.id, name: n.name, hub: h, r: h.ring, a0: h.ang + Math.PI + (k + 0.5) * Math.PI * 2 / mine.length, x: 0, y: 0 });
      });
    });
    if (!fld) fld = hubs[0].id;
    place();
  }
  function place() {
    var spin = clock * (Math.PI * 2 / 240000);
    nodes.forEach(function (n) { var a = n.a0 + spin; n.ca = Math.cos(a); n.x = n.hub.x + n.ca * n.r; n.y = n.hub.y + Math.sin(a) * n.r * 0.86; });
  }
  function linked(id) {
    var out = {};
    data.edges.forEach(function (e) { if (e[0] === id) out[e[1]] = 1; if (e[1] === id) out[e[0]] = 1; });
    return out;
  }
  function curve(a, b) {
    var cx = free.x + free.w / 2, cy = free.y + free.h / 2, mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
    return { x: mx + (cx - mx) * 0.4, y: my + (cy - my) * 0.4 };
  }
  function paintDust() {
    if (!dust) dust = document.createElement('canvas');
    if (dust.width !== cv.width || dust.height !== cv.height) { dust.width = cv.width; dust.height = cv.height; }
    var ctx = dust.getContext('2d'); ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H); dustAt = clock;
      var th = clock / 90000, c = Math.cos(th), s = Math.sin(th), S = Math.max(free.w, free.h) * 0.6 / 1000, ox = free.x + free.w / 2, oy = free.y + free.h / 2;
      var buckets = [[], [], []];
      for (var i = 0; i < pts.length; i += 4) {
        var X = pts[i] * c + pts[i + 2] * s, depth = pts[i + 2] * c - pts[i] * s;
        buckets[depth < -330 ? 0 : depth < 330 ? 1 : 2].push(ox + X * S, oy + pts[i + 1] * S * 0.8);
      }
      [0.16, 0.27, 0.42].forEach(function (alpha, k) {
        ctx.fillStyle = 'rgba(' + PAPER + ',' + alpha + ')';
        var b = buckets[k], sz = 1 + k * 0.35;
        for (var j = 0; j < b.length; j += 2) ctx.fillRect(b[j], b[j + 1], sz, sz);
      });
  }
  function draw() {
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    // ThoughtMap dust: real coordinates, slowly turning. Painted to its own layer a few times a second.
    if (pts) {
      if (!dust || dustAt === null || clock - dustAt > 240 || dust.width !== cv.width || dust.height !== cv.height) paintDust();
      ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.drawImage(dust, 0, 0); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    var focus = sel || hov, near = focus ? linked(focus) : {};
    var narrow = free.w < 560;
    // Field membership.
    ctx.lineWidth = 1;
    nodes.forEach(function (n) {
      ctx.strokeStyle = 'rgba(' + PAPER + ',' + (focus && n.id !== focus && !near[n.id] ? 0.07 : 0.16) + ')';
      ctx.beginPath(); ctx.moveTo(n.hub.x, n.hub.y); ctx.lineTo(n.x, n.y); ctx.stroke();
    });
    // Documented relationships.
    data.edges.forEach(function (e, i) {
      var a = nodes.find(function (n) { return n.id === e[0]; }), b = nodes.find(function (n) { return n.id === e[1]; }), q = curve(a, b);
      var on = focus && (e[0] === focus || e[1] === focus);
      ctx.strokeStyle = on ? 'rgba(255,122,89,.95)' : 'rgba(' + PAPER + ',' + (focus ? 0.14 : 0.38) + ')';
      ctx.lineWidth = on ? 2 : 1.1;
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.quadraticCurveTo(q.x, q.y, b.x, b.y); ctx.stroke();
      if (motion()) {
        var u = ((clock / 5200) + i * 0.17) % 1, v = 1 - u;
        ctx.fillStyle = on ? '#ff7a59' : 'rgba(' + PAPER + ',.7)';
        ctx.beginPath(); ctx.arc(v * v * a.x + 2 * v * u * q.x + u * u * b.x, v * v * a.y + 2 * v * u * q.y + u * u * b.y, on ? 2.6 : 1.6, 0, 6.3); ctx.fill();
      }
    });
    // Fields.
    ctx.textBaseline = 'middle';
    hubs.forEach(function (h) {
      ctx.strokeStyle = COLORS[h.id]; ctx.lineWidth = 1.2; ctx.globalAlpha = 0.75;
      ctx.beginPath(); ctx.arc(h.x, h.y, 4, 0, 6.3); ctx.stroke(); ctx.globalAlpha = 1;
      ctx.font = '500 ' + (narrow ? 10 : 11) + 'px "Plex Mono",ui-monospace,monospace'; ctx.fillStyle = COLORS[h.id];
      var label = h.name.toUpperCase(), tw = ctx.measureText(label).width, x = Math.max(free.x + tw / 2 + 6, Math.min(free.x + free.w - tw / 2 - 6, h.x));
      ctx.textAlign = 'center';
      ctx.fillStyle = 'rgba(7,9,12,.78)'; ctx.fillRect(x - tw / 2 - 4, h.y - 25, tw + 8, 17);
      ctx.fillStyle = COLORS[h.id]; ctx.fillText(label, x, h.y - 16);
      if (narrow && h.id === fld) { ctx.strokeStyle = COLORS[h.id]; ctx.globalAlpha = .35; ctx.beginPath(); ctx.ellipse(h.x, h.y, h.ring + 14, (h.ring + 14) * 0.86, 0, 0, 6.3); ctx.stroke(); ctx.globalAlpha = 1; }
    });
    // Projects.
    nodes.slice().sort(function (m, n) { var w = function (k) { return k.id === focus ? 2 : near[k.id] ? 1 : 0; }; return w(m) - w(n); }).forEach(function (n) {
      var on = n.id === focus, peer = !!near[n.id], dim = focus && !on && !peer;
      ctx.globalAlpha = dim ? 0.35 : 1;
      if (on) { ctx.fillStyle = 'rgba(' + PAPER + ',.12)'; ctx.beginPath(); ctx.arc(n.x, n.y, 17, 0, 6.3); ctx.fill(); }
      ctx.fillStyle = COLORS[n.hub.id]; ctx.beginPath(); ctx.arc(n.x, n.y, on ? 7 : peer ? 6 : 4.5, 0, 6.3); ctx.fill();
      if (!narrow || on || peer || n.hub.id === fld) {
        ctx.font = (on ? '600 ' : '400 ') + (narrow ? 12 : 13) + 'px "Inter var",system-ui,"Hiragino Sans","Noto Sans JP",sans-serif';
        var right = n.r < 1 ? true : n.ca >= 0, tw = ctx.measureText(n.name).width;
        var lo = free.x + 6, hi = free.x + free.w - tw - 6;
        var x = right ? n.x + 11 : n.x - 11 - tw; if (x < lo || x > hi) x = right ? n.x - 11 - tw : n.x + 11; x = Math.max(lo, Math.min(hi, x));
        var y = n.r < 1 ? n.y + 18 : n.y; if (n.r < 1) x = Math.max(lo, Math.min(hi, n.x - tw / 2));
        ctx.textAlign = 'left';
        ctx.fillStyle = 'rgba(7,9,12,.72)'; ctx.fillRect(x - 3, y - 9, tw + 6, 18);
        ctx.fillStyle = 'rgb(' + PAPER + ')'; ctx.fillText(n.name, x, y + 0.5);
      }
      ctx.globalAlpha = 1;
    });
  }
  function frame(now) {
    raf = 0;
    if (!visible || document.hidden) return;
    if (motion()) {
      if (now - last >= (W < 700 ? 48 : 31)) { clock += Math.min(64, now - (last || now)); last = now; place(); draw(); }
      // At rest: with no pointer, key or scroll activity for a while, hold the last frame and stop drawing.
      if (now - active > REST) { last = 0; return; }
      raf = requestAnimationFrame(frame);
    } else draw();
  }
  var REST = /[?&]rest=0/.test(location.search) ? Infinity : 8000, active = performance.now();
  function wake() { active = performance.now(); if (!raf) kick(); }
  function kick() { last = 0; if (!raf) raf = requestAnimationFrame(frame); }
  ['pointermove', 'pointerdown', 'keydown', 'touchstart', 'wheel', 'scroll', 'focusin'].forEach(function (t) { addEventListener(t, wake, { passive: true }); });

  function select(id, fromCanvas) {
    sel = id;
    panel.querySelectorAll('[data-panel]').forEach(function (c) { c.hidden = c.dataset.panel !== (id || 'intro'); });
    stage.querySelectorAll('.rail [data-select]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.select === id); });
    if (fromCanvas && !desktop() && id) panel.scrollIntoView({ block: 'nearest', behavior: motion() ? 'smooth' : 'auto' });
    if (!motion()) draw();
  }
  function hit(ev) {
    var r = cv.getBoundingClientRect(), x = ev.clientX - r.left, y = ev.clientY - r.top, best = null, bd = 26 * 26;
    nodes.forEach(function (n) { var d = (n.x - x) * (n.x - x) + (n.y - y) * (n.y - y); if (d < bd) { bd = d; best = n.id; } });
    return best;
  }
  cv.addEventListener('pointermove', function (ev) { var h = hit(ev); if (h !== hov) { hov = h; cv.style.cursor = h ? 'pointer' : ''; if (!motion()) draw(); } });
  cv.addEventListener('pointerleave', function () { hov = null; if (!motion()) draw(); });
  cv.addEventListener('click', function (ev) {
    var h = hit(ev);
    if (!h) {
      var r = cv.getBoundingClientRect(), x = ev.clientX - r.left, y = ev.clientY - r.top, hub = null, bd = 1e9;
      hubs.forEach(function (k) { var d = Math.hypot(k.x - x, k.y - 12 - y); if (d < bd && d < k.ring + 30) { bd = d; hub = k.id; } });
      if (hub) { fld = hub; if (!motion()) draw(); return; }
    } else fld = byId[h].area;
    select(h, true);
  });
  document.addEventListener('click', function (ev) { var b = ev.target.closest('[data-select]'); if (b) select(b.dataset.select, false); });
  stage.querySelectorAll('.rail [data-select]').forEach(function (b) {
    b.addEventListener('pointerenter', function () { hov = b.dataset.select; if (!motion()) draw(); });
    b.addEventListener('pointerleave', function () { hov = null; if (!motion()) draw(); });
    b.addEventListener('focus', function () { hov = b.dataset.select; if (!motion()) draw(); });
    b.addEventListener('blur', function () { hov = null; if (!motion()) draw(); });
  });
  document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && sel) select(null, false); });

  new IntersectionObserver(function (es) { visible = es[0].isIntersecting; if (visible) kick(); }).observe(cv);
  document.addEventListener('visibilitychange', kick);
  document.addEventListener('jinn-motion', kick);
  var rt; addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(function () { size(); dustAt = null; draw(); kick(); }, 120); });
  size(); draw(); kick();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { size(); draw(); });
  fetch('points.json').then(function (r) { return r.json(); }).then(function (j) { pts = j.points; dustAt = null; if (!motion()) draw(); else kick(); }).catch(function () {});
})();
