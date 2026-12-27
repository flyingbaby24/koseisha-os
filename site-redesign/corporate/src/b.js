// Candidate B: field filter and arc highlighting. The page is complete without this script.
(function () {
  var buttons = document.querySelectorAll('[data-filter]');
  buttons.forEach(function (b) {
    b.addEventListener('click', function () {
      var f = b.dataset.filter;
      buttons.forEach(function (o) { o.setAttribute('aria-pressed', o === b); });
      document.querySelectorAll('.area').forEach(function (a) { a.hidden = f !== 'all' && a.dataset.area !== f; });
      var live = document.getElementById('filter-status');
      live.textContent = live.dataset.template.replace('{n}',document.querySelectorAll('.area:not([hidden]) .entry').length).replace('{total}',document.querySelectorAll('.area .entry').length);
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

(function(){
  const root=document.documentElement;
  // MAM owns this local projection. Never interpolate a count or HTML from the network into the template.
  fetch('../assets/music-stats.json',{cache:'no-cache'}).then(r=>r.json()).then(data=>{
    const keys=['tracks','lyrics','genres','subgenres'];
    if(!keys.every(k=>Number.isSafeInteger(data[k])&&data[k]>=0)||!data.tracks||data.lyrics>data.tracks||
       !Number.isFinite(Date.parse(data.checked))||data.sources?.catalog!==document.querySelector('[data-catalog]').dataset.catalog) return;
    document.querySelectorAll('[data-metric]').forEach(e=>{
      const key=e.dataset.metric;
      e.textContent=key==='checked'?data.checked.slice(0,10):data[key].toLocaleString(root.lang);
    });
  }).catch(()=>{});
  const product = document.querySelector('[data-store-product]');
  if (product && 'fetch' in window) product.addEventListener('toggle', function update(){
    if(!product.open)return;
    product.removeEventListener('toggle',update);
    const labels = {labelOnsale:['On sale','販売中'],labelSoldout:['Sold out','受付終了'],labelSoon:['Sales not yet open','販売準備中'],labelTax:['tax incl.','税込'],labelTba:['See store','ストアで確認'],labelBuy:['Buy from the store','公式ストアで購入'],labelView:['View the product','商品ページを見る']};
    const label = key => labels[key][root.lang === 'ja' ? 1 : 0];
    const controller = new AbortController();
    setTimeout(() => controller.abort(), 8000);
    fetch(product.dataset.storeProduct, { signal: controller.signal, credentials: 'omit' })
      .then((response) => (response.ok ? response.json() : Promise.reject(new Error(String(response.status)))))
      .then((item) => {
        const sizes = (item.sizes || []).filter((size) => size.active !== false);
        const onSale = Boolean(item.buyable) && sizes.some((size) => size.inStock);
        const soldOut = item.status === 'SOLD_OUT' || (Boolean(item.buyable) && !onSale);
        const status = product.querySelector('[data-store-status]');
        status.textContent = label(onSale ? 'labelOnsale' : soldOut ? 'labelSoldout' : 'labelSoon');
        document.querySelectorAll('[data-sale-state]').forEach(el => { el.textContent = status.textContent; });
        const price = product.querySelector('[data-store-price]');
        if (item.displayPrice > 0) {
          const currency = String(item.currency || 'jpy').toUpperCase();
          price.textContent = new Intl.NumberFormat(root.lang === 'ja' ? 'ja-JP' : 'en-US', { style: 'currency', currency }).format(item.displayPrice) + ' ';
          const tax = document.createElement('small');
          tax.textContent = label('labelTax');
          price.append(tax);
        } else price.textContent = label('labelTba');
        if (sizes.length) product.querySelector('[data-store-sizes]').textContent = sizes.map((size) => (size.label ? `${size.code} (${size.label})` : size.code)).join(' · ');
        const buy = product.querySelector('[data-store-buy]');
        buy.textContent = label(onSale ? 'labelBuy' : 'labelView') + ' ';
      })
      .catch(() => {});
  });
})();
