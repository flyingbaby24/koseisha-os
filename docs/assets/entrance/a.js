(function(){var d=document.documentElement,b=document.querySelector('[data-motion-toggle]');function paint(){var on=d.dataset.motion!=='off';if(b){b.setAttribute('aria-pressed',on);b.querySelector('[data-motion-text]').textContent=on?b.dataset.on:b.dataset.off}}paint();
var preference=matchMedia('(prefers-reduced-motion: reduce)'),manual=false;
function sync(ev){if(ev.type==='storage'&&ev.key!=='jinn-motion')return;
var saved;try{saved=localStorage.getItem('jinn-motion')}catch(e){}
if(manual&&ev.type!=='storage')return;
d.dataset.motion=/^(on|off)$/.test(saved)?saved:preference.matches?'off':'on';paint();document.dispatchEvent(new CustomEvent('jinn-motion'))}
if(preference.addEventListener)preference.addEventListener('change',sync);else preference.addListener(sync);
addEventListener('storage',function(e){manual=false;sync(e)});
if(b)b.addEventListener('click',function(){manual=true;var on=d.dataset.motion!=='off';d.dataset.motion=on?'off':'on';try{localStorage.setItem('jinn-motion',d.dataset.motion)}catch(e){}paint();document.dispatchEvent(new CustomEvent('jinn-motion'))});document.querySelectorAll('[data-keep-hash]').forEach(function(a){a.addEventListener('click',function(){a.href=a.href.split('#')[0]+location.hash})})})();
// Candidate A: the particle stage. Canvas 2D, no libraries, no audio.
// The same particles re-form into each scene's material as the reader scrolls. With motion off
// (the switch, or the system "reduce motion" setting) each scene shows its settled form with no animation.
(function () {
  var cv = document.getElementById('stage'), ctx = cv.getContext('2d');
  var base = document.body.dataset.base || '';
  var scenes = [].slice.call(document.querySelectorAll('[data-form]'));
  var links = [].slice.call(document.querySelectorAll('.scene-nav a'));
  var small = Math.min(innerWidth, innerHeight) < 700, slow = (navigator.hardwareConcurrency || 4) <= 4;
  var N = small ? 2600 : slow ? 4200 : 6500;
  var TINT = { mark: [236, 232, 223], cloud: [95, 220, 242], land: [236, 232, 223], spectrum: [255, 107, 74], seal: [255, 107, 74], player: [150, 205, 235], sole: [236, 232, 223] };
  var forms = {}, phase = new Float32Array(N), speed = new Float32Array(N), pts = null, W = 0, H = 0, dpr = 1, tops = [], clock = 0, last = 0, raf = 0, lastScroll = 0;
  var motion = function () { return document.documentElement.dataset.motion !== 'off'; };
  var rnd = (function (s) { return function () { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; })(20261226);
  for (var i = 0; i < N; i++) { phase[i] = rnd() * 6.283; speed[i] = 0.4 + rnd() * 0.9; }

  var luma = function (r, g, b) { return 0.299 * r + 0.587 * g + 0.114 * b; };
  function disc() { var f = new Float32Array(N * 2); for (var i = 0; i < N; i++) { var a = rnd() * 6.283, r = Math.sqrt(rnd()) * 0.9; f[i * 2] = Math.cos(a) * r; f[i * 2 + 1] = Math.sin(a) * r; } return f; }
  // Particles take their places from the pixels of a real image.
  function fromImage(name, src, w, test) {
    forms[name] = forms[name] || disc();
    var img = new Image();
    img.onload = function () {
      var h = Math.round(w * img.naturalHeight / img.naturalWidth), c = document.createElement('canvas'); c.width = w; c.height = h;
      var x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(img, 0, 0, w, h);
      var d = x.getImageData(0, 0, w, h).data, pool = [];
      if (test === 'edge') { // outlines of an interface capture: keep pixels where brightness changes
        for (var yy = 0; yy < h - 1; yy++) for (var xx = 0; xx < w - 1; xx++) { var o = (yy * w + xx) * 4, l0 = luma(d[o], d[o + 1], d[o + 2]); if (Math.abs(l0 - luma(d[o + 4], d[o + 5], d[o + 6])) + Math.abs(l0 - luma(d[o + w * 4], d[o + w * 4 + 1], d[o + w * 4 + 2])) > 14) pool.push(yy * w + xx); }
      } else
      for (var p = 0; p < w * h; p++) if (test(d[p * 4], d[p * 4 + 1], d[p * 4 + 2], d[p * 4 + 3])) pool.push(p);
      if (!pool.length) return;
      var f = new Float32Array(N * 2), s = Math.max(w, h) / 2 / (w > h * 1.3 ? 1.25 : 1);
      for (var i = 0; i < N; i++) { var q = pool[(rnd() * pool.length) | 0]; f[i * 2] = ((q % w) + rnd() - w / 2) / s; f[i * 2 + 1] = (((q / w) | 0) + rnd() - h / 2) / s; }
      forms[name] = f; kick();
    };
    img.src = base + src;
  }
  fromImage('mark', 'assets/img/jinn-mark-192.png', 192, function (r, g, b, a) { return a > 110; });
  fromImage('land', 'assets/img/kunizukuri-world-960.webp', 320, function (r, g, b) { return luma(r, g, b) < 128; });
  fromImage('player', 'assets/img/jinnsp-960.webp', 400, 'edge');
  fromImage('sole', 'assets/img/zero-flat-insole-pair.webp', 180, function (r, g, b, a) { return a > 128 && luma(r, g, b) < 110; });

  // A seal: two rings, sixteen marks, five ruled lines.
  (function () {
    var f = new Float32Array(N * 2);
    for (var i = 0; i < N; i++) {
      var u = rnd(), a, r, x, y;
      if (u < 0.3) { a = rnd() * 6.283; r = 0.86 + (rnd() - 0.5) * 0.03; x = Math.cos(a) * r; y = Math.sin(a) * r; }
      else if (u < 0.45) { a = rnd() * 6.283; r = 0.6 + (rnd() - 0.5) * 0.02; x = Math.cos(a) * r; y = Math.sin(a) * r; }
      else if (u < 0.72) { a = ((rnd() * 16) | 0) / 16 * 6.283 + (rnd() - 0.5) * 0.03; r = 0.65 + rnd() * 0.17; x = Math.cos(a) * r; y = Math.sin(a) * r; }
      else { var row = ((rnd() * 5) | 0) - 2; y = row * 0.17 + (rnd() - 0.5) * 0.012; var half = Math.sqrt(Math.max(0, 0.5 * 0.5 - y * y)); x = (rnd() * 2 - 1) * half * (row === 2 ? 0.55 : 1); }
      f[i * 2] = x; f[i * 2 + 1] = y;
    }
    forms.seal = f;
  })();
  forms.cloud = disc(); forms.spectrum = disc();
  fetch((document.body.dataset.own || '') + 'genres.json').then(function (r) { return r.json(); }).then(function (g) {
    // One spoke per genre of the public catalog; its length follows the number of recordings.
    var max = g[0][1], weight = g.map(function (e) { return Math.sqrt(e[1]); }), total = weight.reduce(function (a, b) { return a + b; }, 0);
    var f = new Float32Array(N * 2), i = 0;
    g.forEach(function (e, k) {
      var n = k === g.length - 1 ? N - i : Math.round(N * weight[k] / total), len = 0.12 + 0.68 * Math.sqrt(e[1] / max), a0 = k / g.length * 6.283 - 1.5708;
      for (var j = 0; j < n && i < N; j++, i++) { var a = a0 + (rnd() - 0.5) * 0.11, r = 0.2 + rnd() * len; f[i * 2] = Math.cos(a) * r; f[i * 2 + 1] = Math.sin(a) * r; }
    });
    forms.spectrum = f; kick();
  }).catch(function () {});
  fetch((document.body.dataset.own || '') + 'points.json').then(function (r) { return r.json(); }).then(function (j) { pts = j.points; kick(); }).catch(function () {});
  function cloud() {
    if (!pts) return;
    var f = forms.cloud, th = clock / 24000, c = Math.cos(th), s = Math.sin(th), n = pts.length / 4;
    for (var i = 0; i < N; i++) { var k = (i % n) * 4, x = pts[k] / 1000, z = pts[k + 2] / 1000; f[i * 2] = (x * c + z * s) * 1.7; f[i * 2 + 1] = pts[k + 1] / 1000 * 1.4; }
  }

  function measure() {
    W = innerWidth; H = innerHeight;
    // Cap the canvas at about 3.2 million pixels so large high-density screens (tablets) do not pay for detail nobody sees.
    dpr = Math.max(1, Math.min(window.devicePixelRatio || 1, small ? 1.5 : 2, Math.sqrt(3.2e6 / (W * H))));
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    tops = scenes.map(function (s) { return s.getBoundingClientRect().top + scrollY; });
  }
  function state() {
    var mid = scrollY + H * 0.5, k = 0;
    for (var i = 0; i < tops.length; i++) if (mid >= tops[i]) k = i;
    var next = tops[k + 1], b = 0;
    if (next !== undefined) { b = (mid - (next - H * 0.4)) / (H * 0.8); b = b < 0 ? 0 : b > 1 ? 1 : b; b = b * b * (3 - 2 * b); }
    return { k: k, b: b };
  }
  function draw() {
    var st = state(), a = scenes[st.k].dataset.form, bform = scenes[Math.min(scenes.length - 1, st.k + 1)].dataset.form, b = motion() ? st.b : (st.b > 0.5 ? 1 : 0);
    if ((a === 'cloud' && b < 1) || (bform === 'cloud' && b > 0)) cloud();
    var fa = forms[a], fb = forms[bform], ta = TINT[a], tb = TINT[bform];
    var wide = W > 900, F = wide ? Math.min(W * 0.26, H * 0.4) : Math.min(W * 0.44, H * 0.21), ox = wide ? W * 0.71 : W * 0.5, oy = wide ? H * 0.52 : H * 0.25;
    var outro = st.k === scenes.length - 1 ? 1 : st.k === scenes.length - 2 ? b : 0;
    var cover = 1;
    if (!wide) { // On narrow screens the form sits above the text; fade it as the text scrolls over it.
      var tx = scenes[st.k].querySelector('.scene-text'), top = tx ? tx.getBoundingClientRect().top : H;
      cover = (top - (oy - F * 0.3)) / (F * 1.3); cover = cover < 0.16 ? 0.16 : cover > 1 ? 1 : cover;
    }
    var alpha = (wide ? 0.9 : 0.8) * (1 - outro * 0.72) * cover, turb = b * (1 - b) * 4, t = clock / 1000, live = motion();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = 'rgba(' + Math.round(ta[0] + (tb[0] - ta[0]) * b) + ',' + Math.round(ta[1] + (tb[1] - ta[1]) * b) + ',' + Math.round(ta[2] + (tb[2] - ta[2]) * b) + ',' + alpha + ')';
    // On sustained fast scroll, coalesce paints and sample a stable subset.
    // The next settled frame restores every particle and the original resolution.
    var fast = live && performance.now() < fastUntil;
    var sz = (wide ? 1.5 : 1.25) * (fast ? 1.32 : 1);
    for (var i = 0; i < N; i += fast ? 2 : 1) {
      var x = fa[i * 2] + (fb[i * 2] - fa[i * 2]) * b, y = fa[i * 2 + 1] + (fb[i * 2 + 1] - fa[i * 2 + 1]) * b;
      if (live) { var w = t * speed[i] + phase[i]; x += Math.cos(w) * (0.004 + turb * 0.09); y += Math.sin(w * 1.3) * (0.004 + turb * 0.09); }
      ctx.fillRect(ox + x * F, oy + y * F, sz, sz);
    }
    if (lastScene === st.k) return;
    lastScene = st.k;
    links.forEach(function (l, i) { if (i === st.k - 1) l.setAttribute('aria-current', 'true'); else l.removeAttribute('aria-current'); });
  }
  function frame(now) {
    raf = 0;
    if (document.hidden) return;
    if (!motion()) { draw(); return; }
    var idle = now - lastScroll > 400;
    if (now - last >= (idle ? (small ? 48 : 32) : now < fastUntil ? 30 : 15)) { clock += Math.min(64, now - (last || now)); last = now; draw(); }
    // At rest: once nothing has been scrolled, touched or typed for a while, and every form is in place, stop drawing.
    if (now - active > REST && !pending) { last = 0; return; }
    raf = requestAnimationFrame(frame);
  }
  var REST = /[?&]rest=0/.test(location.search) ? Infinity : 4000, active = performance.now(), pending = 0;
  var fastUntil = 0, lastY = scrollY, lastScene = -1;
  function wake() { if (!motion()) return; active = performance.now(); kick(); }
  function kick() { if (!raf) raf = requestAnimationFrame(frame); }
  ['pointermove', 'pointerdown', 'keydown', 'touchstart', 'wheel'].forEach(function (t) { addEventListener(t, wake, { passive: true }); });
  addEventListener('scroll', function () {
    var now = performance.now(), y = scrollY;
    if (Math.abs(y - lastY) > Math.max(6, (now - lastScroll) * 0.65)) fastUntil = now + 100;
    lastScroll = now; lastY = y;
    if (motion()) wake(); else kick();
  }, { passive: true });
  var rt; addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(function () { measure(); kick(); }, 120); });
  document.addEventListener('visibilitychange', function () { last = 0; active = performance.now(); kick(); });
  document.addEventListener('jinn-motion', function () { last = 0; active = performance.now(); kick(); });
  addEventListener('load', function () { measure(); kick(); });
  if (window.ResizeObserver) new ResizeObserver(function () { measure(); kick(); }).observe(document.querySelector('main'));
  measure(); kick();

})();
