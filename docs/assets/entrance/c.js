(function(){var d=document.documentElement,b=document.querySelector('[data-motion-toggle]');function paint(){var on=d.dataset.motion!=='off';if(b){b.setAttribute('aria-pressed',on);b.querySelector('[data-motion-text]').textContent=on?b.dataset.on:b.dataset.off}}paint();
var preference=matchMedia('(prefers-reduced-motion: reduce)'),manual=false;
function sync(ev){if(ev.type==='storage'&&ev.key!=='jinn-motion')return;
var saved;try{saved=localStorage.getItem('jinn-motion')}catch(e){}
if(manual&&ev.type!=='storage')return;
d.dataset.motion=/^(on|off)$/.test(saved)?saved:preference.matches?'off':'on';paint();document.dispatchEvent(new CustomEvent('jinn-motion'))}
if(preference.addEventListener)preference.addEventListener('change',sync);else preference.addListener(sync);
addEventListener('storage',function(e){manual=false;sync(e)});
if(b)b.addEventListener('click',function(){manual=true;var on=d.dataset.motion!=='off';d.dataset.motion=on?'off':'on';try{localStorage.setItem('jinn-motion',d.dataset.motion)}catch(e){}paint();document.dispatchEvent(new CustomEvent('jinn-motion'))});document.querySelectorAll('[data-keep-hash]').forEach(function(a){a.addEventListener('click',function(){a.href=a.href.split('#')[0]+location.hash})})})();
// Project Map (Phase 2.0, based on candidate C revision 2): the constellation.
// The 18 projects and 6 fields are real buttons laid over the map, so pointer, touch and keyboard
// all work the same way: choose a field, choose a star, follow its link. Two canvases sit behind them:
// one for the ThoughtMap dust (repainted a few times a second) and one for the connecting lines.
// No libraries. ?rest=0 keeps the animation running; ?dust=0.5 thins the background.
(function () {
  var data = JSON.parse(document.getElementById('uni-data').textContent);
  var map = document.getElementById('map'), stage = map.parentNode;
  var dustCv = document.getElementById('uni-dust'), cv = document.getElementById('uni'), dctx = dustCv.getContext('2d'), ctx = cv.getContext('2d');
  var rail = stage.querySelector('.rail'), panel = stage.querySelector('.panel'), copy = stage.querySelector('.uni-copy'), legend = map.querySelector('.legend');
  var COLORS = { research: '#7fd8f0', game: '#f2b55c', art: '#f08fb6', rights: '#ff7a59', tool: '#9db4ff', body: '#8fe0a6' };
  var PAPER = '236,232,223';
  var q = location.search, DUST = +((q.match(/[?&]dust=([\d.]+)/) || [])[1] || 1), REST = /[?&]rest=0/.test(q) ? Infinity : 8000;
  var W = 0, H = 0, dpr = 1, free, narrow = false, hubs = [], nodes = [], byId = {}, pts = null;
  var sel = null, fld = null, hov = null, visible = true, clock = 0, last = 0, raf = 0, dustAt = -1e9, active = performance.now();
  var starEl = {}, hubEl = {}, lblEl = {};
  map.querySelectorAll('.lbl').forEach(function (e) { lblEl[e.dataset.select] = e; });
  map.querySelectorAll('.star').forEach(function (e) { starEl[e.dataset.select] = e; });
  map.querySelectorAll('.hub').forEach(function (e) { hubEl[e.dataset.field] = e; });
  var motion = function () { return document.documentElement.dataset.motion !== 'off'; };
  var desktop = function () { return getComputedStyle(rail).display !== 'none'; };
  var linked = function (id) { var o = {}; data.edges.forEach(function (e) { if (e[0] === id) o[e[1]] = 1; if (e[1] === id) o[e[0]] = 1; }); return o; };

  function size() {
    var r = map.getBoundingClientRect(), d = desktop();
    W = r.width; H = r.height;
    // The lines stay sharp; the dust is one-pixel points, so its layer is kept at 1x to halve the pixels moved per frame.
    dpr = Math.max(1, Math.min(window.devicePixelRatio || 1, W < 700 ? 1.5 : 2, Math.sqrt(2.4e6 / (W * H))));
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); dustCv.width = Math.round(W); dustCv.height = Math.round(H);
    var left = d ? rail.getBoundingClientRect().right - r.left : 0, right = d ? panel.getBoundingClientRect().left - r.left : W;
    var top = d ? copy.getBoundingClientRect().bottom - r.top : 0, bottom = legend.getBoundingClientRect().top - r.top;
    free = { x: left, y: top, w: right - left, h: bottom - top }; narrow = free.w < 620;
    // Each field gets a share of the circle in proportion to its number of projects.
    // Reserve space for the initial hint even after a selection so stars stay put.
    if (narrow) { free.y += 54; free.h -= 54; }
    var counts = data.areas.map(function (a) { return data.nodes.filter(function (n) { return n.area === a.id; }).length; });
    var total = counts.reduce(function (m, c) { return m + c + 1.6; }, 0), acc = 0;
    var unit = Math.max(27, Math.min(56, Math.min(free.w, free.h) * 0.085));
    hubs = data.areas.map(function (a, i) {
      var share = (counts[i] + 1.6) / total, ang = -Math.PI / 2 + (acc + share / 2 - (counts[0] + 1.6) / total / 2) * Math.PI * 2; acc += share;
      // The ring is wide enough for its stars to clear the field's name tag in the middle.
      var tag = hubEl[a.id].offsetWidth / 2 + 18, n = counts[i];
      var rx = n > 2 ? Math.max(unit * (0.75 + 0.2 * n), tag) : 0, ry = n > 1 ? Math.max(unit * (0.75 + 0.2 * n) * 0.88, 36) : 0;
      var h = { id: a.id, ang: ang, n: n, rx: rx, ry: ry, x: free.x + free.w / 2 + Math.cos(ang) * (free.w / 2 - Math.max(rx, tag) - (narrow ? 8 : 104)), y: free.y + free.h / 2 + Math.sin(ang) * (free.h / 2 - Math.max(ry, 44) - (narrow ? 26 : 34)) - (n === 1 ? 18 : 0) };
      h.x = Math.max(free.x + tag - 12, Math.min(free.x + free.w - tag + 12, h.x));
      return h;
    });
    // Keep the fields' name tags (and the stars directly under single-project fields) off each other.
    for (var pass = 0; pass < 40; pass++) hubs.forEach(function (a, i) {
      hubs.forEach(function (b, j) {
        if (j <= i) return;
        var wa = hubEl[a.id].offsetWidth, wb = hubEl[b.id].offsetWidth, ha = a.n === 1 ? 76 : 36, hb = b.n === 1 ? 76 : 36;
        var ox = (wa + wb) / 2 + 10 - Math.abs(a.x - b.x), oy = (ha + hb) / 2 - Math.abs((a.y + (a.n === 1 ? 20 : 0)) - (b.y + (b.n === 1 ? 20 : 0)));
        if (ox <= 0 || oy <= 0) return;
        var up = a.y <= b.y ? a : b, down = up === a ? b : a, room = function (h) { return [free.y + 18, free.y + free.h - (h.n === 1 ? 62 : 18)]; };
        up.y = Math.max(room(up)[0], up.y - oy / 2 - 1); down.y = Math.min(room(down)[1], down.y + oy / 2 + 1);
      });
    });
    nodes = []; byId = {};
    hubs.forEach(function (h) {
      var mine = data.nodes.filter(function (n) { return n.area === h.id; });
      mine.forEach(function (n, k) {
        var a = h.n === 2 ? -Math.PI / 2 + k * Math.PI : h.ang + Math.PI + (k + 0.5) * Math.PI * 2 / mine.length;
        var node = { id: n.id, hub: h, x: h.x + Math.cos(a) * h.rx, y: h.n > 1 ? h.y + Math.sin(a) * h.ry : h.y + 36 };
        // Prefer the original orbit. Move only targets that collide or leave the map.
        // Compare the full touch area with every field, including unrelated ones.
        function clear(x,y) {
          return x >= free.x+23 && x <= free.x+free.w-23 && y >= free.y+23 && y <= free.y+free.h-23 &&
            hubs.every(function(g){return Math.abs(g.x-x) >= hubEl[g.id].offsetWidth/2+24 ||
                Math.abs(g.y-y) >= hubEl[g.id].offsetHeight/2+24;}) &&
            nodes.every(function(o){return Math.hypot(o.x-x,o.y-y)>=46;});
        }
        if (!clear(node.x,node.y)) {
          var cost=Infinity,bx=node.x,by=node.y;
          for (var yy=free.y+24;yy<free.y+free.h-22;yy+=6) {
            for (var xx=free.x+24;xx<free.x+free.w-22;xx+=6) {
              var score=(xx-node.x)**2+(yy-node.y)**2+0.35*((xx-h.x)**2+(yy-h.y)**2);
              if (score<cost && clear(xx,yy)) { cost=score; bx=xx; by=yy; }
            }
          }
          node.x=bx; node.y=by;
        }
        nodes.push(node); byId[n.id] = node;
        starEl[n.id].style.left = node.x + 'px'; starEl[n.id].style.top = node.y + 'px';
      });
      hubEl[h.id].style.left = h.x + 'px'; hubEl[h.id].style.top = h.y + 'px';
    });
    var call = map.querySelector('.callout'); call.style.left = free.x + (narrow ? 10 : 14) + 'px'; call.style.top = (narrow ? free.y - 46 : free.y + free.h - 44) + 'px';
    rove();
    paint(); dustAt = -1e9;
  }

  // Which labels show, and on which side of their star, so that names do not sit on each other.
  function paint() {
    var focus = hov || sel, near = focus ? linked(focus) : {};
    var taken = [];
    var tip=map.querySelector('.callout');
    if (tip.offsetWidth) taken.push([tip.offsetLeft,tip.offsetTop,tip.offsetWidth,tip.offsetHeight]);
    hubs.forEach(function (h) { var e = hubEl[h.id], w = e.offsetWidth, hh = e.offsetHeight; taken.push([h.x - w / 2, h.y - hh / 2, w, hh]); e.setAttribute('aria-pressed', fld === h.id); });
    nodes.forEach(function (n) { taken.push([n.x - 15, n.y - 15, 30, 30, 4]); }); // a name must never cover another star's target
    var rank = function (n) { return n.id === focus ? 0 : near[n.id] ? 1 : n.hub.id === fld ? 2 : 3; };
    nodes.slice().sort(function (a, b) { return rank(a) - rank(b); }).forEach(function (n) {
      var e = starEl[n.id], l = lblEl[n.id], on = n.id === focus, peer = !!near[n.id], inField = fld && n.hub.id === fld;
      var dim = focus ? !on && !peer : fld ? !inField : false;
      var want = !narrow || on || peer || inField, must = on || peer;
      l.classList.toggle('on', n.id === sel);
      var w = l.offsetWidth, h = l.offsetHeight, out = n.x >= n.hub.x, g = on ? 23 : 16, far = 28, dy = h / 2 + 9;
      // Twelve places around the star; the first that touches nothing wins.
      var spots = [[out ? g : -g - w, -h / 2], [out ? -g - w : g, -h / 2], [-w / 2, g], [-w / 2, -g - h],
        [out ? 8 : -8 - w, dy - h / 2 + 4], [out ? 8 : -8 - w, -dy - h / 2 - 4], [out ? -8 - w : 8, dy - h / 2 + 4], [out ? -8 - w : 8, -dy - h / 2 - 4],
        [out ? far : -far - w, -h / 2], [out ? -far - w : far, -h / 2], [-w / 2, far], [-w / 2, -far - h]].map(function (o, i) {
        var rect = [n.x + o[0], n.y + o[1], w, h], cost = i * 0.001;
        if (rect[0] < free.x + 4 || rect[0] + w > free.x + free.w - 4 || rect[1] < free.y || rect[1] + h > free.y + free.h) cost += 50;
        taken.forEach(function (t) { if (t[0] === n.x - 15 && t[1] === n.y - 15) return; var ox = Math.min(rect[0] + w, t[0] + t[2]) - Math.max(rect[0], t[0]), oy = Math.min(rect[1] + h, t[1] + t[3]) - Math.max(rect[1], t[1]); if (ox > 0 && oy > 0) cost += (1 + ox * oy / 200) * (t[4] || 1); });
        return { rect: rect, cost: cost };
      }).sort(function (a, b) { return a.cost - b.cost; });
      // A name with no free place stays hidden until its star is pointed at, focused or selected: names never overlap.
      // A focused project always has a textual name, even in very narrow views.
      if (on && spots[0].cost >= 1) {
        var bestFree=Infinity, choice=null;
        for (var y=free.y+1;y+h<=free.y+free.h;y+=5) for (var x=free.x+4;x+w<=free.x+free.w-4;x+=5) {
          var distance=Math.hypot(x+w/2-n.x,y+h/2-n.y);
          if (distance<bestFree && taken.every(function(t){return x+w+2<t[0]||x>t[0]+t[2]+2||y+h+2<t[1]||y>t[1]+t[3]+2;})){
            bestFree=distance; choice=[x,y,w,h];
          }
        }
        if(choice) spots[0]={cost:0,rect:choice};
      }
      var show = want && spots[0].cost < 1;
      [e, l].forEach(function (x) { x.classList.toggle('on', n.id === sel); x.classList.toggle('peer', peer); x.classList.toggle('dim', dim); x.classList.toggle('show', show); x.classList.toggle('hot', on); });
      e.setAttribute('aria-pressed', n.id === sel);
      if (!show) return;
      var best = spots[0].rect; best[0] = Math.max(free.x + 2, Math.min(free.x + free.w - w - 2, best[0]));
      l.style.left = best[0] + 'px'; l.style.top = best[1] + 'px'; taken.push(best);
    });
    map.classList.toggle('has-focus', !!(focus || fld));
    lines();
  }

  function curve(a, b) { var cx = free.x + free.w / 2, cy = free.y + free.h / 2, mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2; return { x: mx + (cx - mx) * 0.4, y: my + (cy - my) * 0.4 }; }
  function lines() {
    if (!free) return;
    var focus = hov || sel;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    nodes.forEach(function (n) {
      if (n.hub.n < 2) return;
      var lit = fld === n.hub.id;
      ctx.strokeStyle = lit ? COLORS[n.hub.id] : 'rgba(' + PAPER + ',.13)'; ctx.globalAlpha = lit ? 0.5 : 1; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(n.hub.x, n.hub.y); ctx.lineTo(n.x, n.y); ctx.stroke(); ctx.globalAlpha = 1;
    });
    data.edges.forEach(function (e, i) {
      var a = byId[e[0]], b = byId[e[1]], c = curve(a, b), on = focus && (e[0] === focus || e[1] === focus);
      ctx.strokeStyle = on ? 'rgba(255,122,89,.95)' : 'rgba(' + PAPER + ',' + (focus || fld ? 0.16 : 0.42) + ')'; ctx.lineWidth = on ? 2.2 : 1.2;
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.quadraticCurveTo(c.x, c.y, b.x, b.y); ctx.stroke();
      if (motion()) {
        var u = ((clock / 5200) + i * 0.17) % 1, v = 1 - u;
        ctx.fillStyle = on ? '#ff7a59' : 'rgba(' + PAPER + ',.75)';
        ctx.beginPath(); ctx.arc(v * v * a.x + 2 * v * u * c.x + u * u * b.x, v * v * a.y + 2 * v * u * c.y + u * u * b.y, on ? 2.8 : 1.7, 0, 6.3); ctx.fill();
      }
    });
  }
  // The ThoughtMap dust: small, grey and faint, so it reads as background and never as something to press.
  function dust() {
    if (!pts || !free) return;
    dustAt = clock;
    var th = clock / 90000, c = Math.cos(th), s = Math.sin(th), S = Math.max(free.w, free.h) * 0.6 / 1000, ox = free.x + free.w / 2, oy = free.y + free.h / 2;
    var step = 4 * Math.max(1, Math.round(1 / DUST)), near = [], far = [];
    for (var i = 0; i < pts.length; i += step) { var X = pts[i] * c + pts[i + 2] * s; (pts[i + 2] * c - pts[i] * s < 0 ? far : near).push(ox + X * S, oy + pts[i + 1] * S * 0.8); }
    dctx.setTransform(1, 0, 0, 1, 0, 0); dctx.clearRect(0, 0, W, H);
    [[far, 0.2], [near, 0.34]].forEach(function (b) { dctx.fillStyle = 'rgba(150,162,176,' + b[1] + ')'; for (var j = 0; j < b[0].length; j += 2) dctx.fillRect(b[0][j], b[0][j + 1], 1, 1); });
  }
  function frame(now) {
    raf = 0;
    if (!visible || document.hidden) return;
    if (!motion()) { dust(); lines(); return; }
    if (now - last >= (narrow ? 48 : 31)) {
      clock += Math.min(64, now - (last || now)); last = now;
      if (clock - dustAt > 400) dust();
      lines();
    }
    if (now - active > REST) { last = 0; return; } // at rest: hold the last frame
    raf = requestAnimationFrame(frame);
  }
  function kick() { last = 0; if (!raf) raf = requestAnimationFrame(frame); }
  function wake() { if(!motion())return; active = performance.now(); if (!raf) kick(); }

  function show(key) { panel.querySelectorAll('[data-panel]').forEach(function (c) { c.hidden = c.dataset.panel !== key; }); }
  function select(id, scroll) {
    sel = id; if (id) fld = null;
    show(id || (fld ? 'field-' + fld : 'intro'));
    stage.querySelectorAll('.rail [data-select]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.select === id); });
    stage.querySelectorAll('.rail [data-field]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.field === fld); });
    map.classList.add('used');
    paint(); rove();
    var card = panel.querySelector('[data-panel]:not([hidden])'), title = card && card.querySelector('h2'), st = card && card.querySelector('.status');
    status.textContent = title ? title.textContent + (st ? ' — ' + st.textContent : '') :
      document.documentElement.lang==='ja'?'選択を解除しました':'Selection cleared';
    try { history.replaceState(null, '', id ? '#p-' + id : fld ? '#area-' + fld : location.pathname + location.search); } catch (e) {}
    if (scroll && !desktop() && (id || fld)) { // small screens: keep the map and the top of the card on one screen
      var m = map.getBoundingClientRect(), pt = panel.getBoundingClientRect().top;
      if (pt > innerHeight - 220 || m.top < 60) scrollTo({ top: Math.max(0, scrollY + m.bottom - (innerHeight - 300)), behavior: motion() ? 'smooth' : 'auto' });
    }
  }
  function field(id) { fld = fld === id && !sel ? null : id; select(null, true); }

  document.addEventListener('click', function (ev) {
    var b = ev.target.closest('[data-select],[data-field],[data-clear]'); if (!b) return;
    var fromPanel = panel.contains(b);
    if (b.dataset.select) select(sel === b.dataset.select && b.closest('.map') ? null : b.dataset.select, !!b.closest('.map'));
    else if (b.dataset.field) field(b.dataset.field);
    else { var back = (sel && starEl[sel]) || (fld && hubEl[fld]); fld = null; select(null, false); if (back) back.focus(); }
    if (fromPanel && b.dataset.select) panel.querySelector('[data-panel]:not([hidden]) [data-clear]').focus();
  });
  stage.querySelectorAll('.star,.lbl,.rail [data-select]').forEach(function (b) {
    var id = b.dataset.select, set = function (v) { return function (ev) { if (ev.pointerType === 'touch') return; hov = v; paint(); }; };
    b.addEventListener('pointerenter', set(id)); b.addEventListener('pointerleave', set(null));
    b.addEventListener('focus', function () { hov = id; paint(); }); b.addEventListener('blur', function () { hov = null; paint(); });
  });
  document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && (sel || fld)) {
    var back = sel ? starEl[sel] : hubEl[fld], fromPanel = panel.contains(document.activeElement);
    fld = null; select(null, false); if(fromPanel) back.focus();
  } });
  // Keyboard: the map is one tab stop. Arrow keys step through the stars and fields in screen order; Enter or Space selects.
  var status = document.getElementById('map-status'), stops = [].slice.call(map.querySelectorAll('.hub,.star')), current = null;
  function rove() {
    var keep = (sel && starEl[sel]) || (fld && hubEl[fld]) || (current && stops.indexOf(current) > -1 ? current : null) || stops[0];
    stops.forEach(function (e) { e.tabIndex = e === keep ? 0 : -1; });
  }
  function spot(e) { return e.classList.contains('hub') ? hubs.filter(function (h) { return hubEl[h.id] === e; })[0] : byId[e.dataset.select]; }
  map.addEventListener('focusin', function (ev) { if (stops.indexOf(ev.target) > -1) { current = ev.target; stops.forEach(function (e) { e.tabIndex = e === current ? 0 : -1; }); } });
  map.addEventListener('keydown', function (ev) {
    var dir = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1] }[ev.key], from = stops.indexOf(ev.target);
    if (from < 0) return;
    var next = null;
    if (dir) {
      // Right/Left step through every stop from left to right, Down/Up from top to bottom, so nothing is out of reach.
      var axis = dir[0] ? 'x' : 'y', other = dir[0] ? 'y' : 'x', order = stops.slice().sort(function (m, n) { var p = spot(m), q = spot(n); return p[axis] - q[axis] || p[other] - q[other]; });
      next = order[order.indexOf(ev.target) + (dir[0] + dir[1])] || null;
    } else if (ev.key === 'Home') next = stops[0]; else if (ev.key === 'End') next = stops[stops.length - 1];
    if (dir || next) ev.preventDefault();
    if (next) next.focus();
  });
  stops.filter(function (e) { return e.classList.contains('hub'); }).forEach(function (e) { e.addEventListener('focus', wake); });
  // The address carries the selection (#p-… or #area-…), so links from the other pages and the language switch keep it.
  function fromHash() {
    var m = location.hash.match(/^#(p|area)-(.+)$/); if (!m) { if(sel||fld){fld=null;select(null,false);} return; }
    if (m[1] === 'p' && starEl[m[2]] && sel !== m[2]) select(m[2], false);
    else if (m[1] === 'area' && hubEl[m[2]] && (fld !== m[2] || sel)) { fld = m[2]; select(null, false); }
  }
  addEventListener('hashchange', fromHash);
  ['pointermove', 'pointerdown', 'keydown', 'touchstart', 'wheel', 'scroll', 'focusin'].forEach(function (t) { addEventListener(t, wake, { passive: true }); });
  if(window.IntersectionObserver) new IntersectionObserver(function (es) { visible = es[0].isIntersecting; if (visible) kick(); }).observe(map);
  document.addEventListener('visibilitychange', kick);
  document.addEventListener('jinn-motion', function () { active=performance.now(); paint(); kick(); });
  if(window.ResizeObserver) new ResizeObserver(function(){size();kick();}).observe(legend);
  var rt; addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(function () { size(); kick(); }, 120); });
  size(); kick();
  // Stars appear once their final positions are known (after the web fonts settle), so nothing jumps.
  var ready = function () { size(); map.classList.add('ready'); kick(); };
  fromHash();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(ready); setTimeout(ready, 900);
  fetch((document.body.dataset.own || '') + 'points.json').then(function (r) { return r.json(); }).then(function (j) { pts = j.points; dustAt = -1e9; kick(); }).catch(function () {});
})();
