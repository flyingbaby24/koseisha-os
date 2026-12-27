(function(){var d=document.documentElement,b=document.querySelector('[data-motion-toggle]');function paint(){var on=d.dataset.motion!=='off';if(b){b.setAttribute('aria-pressed',on);b.querySelector('[data-motion-text]').textContent=on?b.dataset.on:b.dataset.off}}paint();if(b)b.addEventListener('click',function(){var on=d.dataset.motion!=='off';d.dataset.motion=on?'off':'on';try{localStorage.setItem('jinn-motion',d.dataset.motion)}catch(e){}paint();document.dispatchEvent(new CustomEvent('jinn-motion'))});document.querySelectorAll('[data-keep-hash]').forEach(function(a){a.addEventListener('click',function(){if(location.hash)a.href=a.href.split('#')[0]+location.hash})})})();
// Candidate B: field filter and arc highlighting. The page is complete without this script.
(function () {
  var buttons = document.querySelectorAll('[data-filter]');
  buttons.forEach(function (b) {
    b.addEventListener('click', function () {
      var f = b.dataset.filter;
      buttons.forEach(function (o) { o.setAttribute('aria-pressed', o === b); });
      document.querySelectorAll('.area').forEach(function (a) { a.hidden = f !== 'all' && a.dataset.area !== f; });
    });
  });
  // Arriving at a hidden entry (e.g. from the arc list) shows every field again.
  addEventListener('hashchange', function () {
    var t = document.getElementById(location.hash.slice(1));
    if (t && t.closest('.area[hidden]')) buttons[0].click(), t.scrollIntoView();
  });
  var edges = document.querySelectorAll('[data-edge]');
  function light(test) {
    edges.forEach(function (e) { e.classList.toggle('is-on', test(e)); });
    document.querySelectorAll('.arc-node').forEach(function (n) {
      var id = n.dataset.node, peer = false;
      edges.forEach(function (e) { if (e.classList.contains('is-on') && (e.dataset.a === id || e.dataset.b === id)) peer = true; });
      n.classList.toggle('is-peer', peer);
    });
  }
  var off = function () { light(function () { return false; }); };
  document.querySelectorAll('.arc-node').forEach(function (n) {
    var id = n.dataset.node, on = function () { light(function (e) { return e.dataset.a === id || e.dataset.b === id; }); };
    n.addEventListener('pointerenter', on); n.addEventListener('focusin', on);
    n.addEventListener('pointerleave', off); n.addEventListener('focusout', off);
  });
  document.querySelectorAll('.reasons li').forEach(function (r) {
    var i = r.dataset.edge, on = function () { light(function (e) { return e.dataset.edge === i; }); };
    r.addEventListener('pointerenter', on); r.addEventListener('focusin', on);
    r.addEventListener('pointerleave', off); r.addEventListener('focusout', off);
  });
})();
