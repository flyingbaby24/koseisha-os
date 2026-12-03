// Jinn Project top page. Progressive enhancement only: every section is
// readable and every link works before (or without) this file.
(() => {
  const root = document.documentElement;
  root.classList.add('enhanced');

  const header = document.querySelector('[data-header]');

  // Mobile navigation sheet.
  const nav = document.getElementById('site-nav');
  const toggle = document.querySelector('.nav-toggle');
  const setOpen = (open, { focusToggle = false } = {}) => {
    nav.classList.toggle('is-open', open);
    toggle.setAttribute('aria-expanded', String(open));
    root.style.overflow = open ? 'hidden' : '';
    if (open) nav.querySelector('a')?.focus();
    else if (focusToggle) toggle.focus();
  };
  if (nav && toggle) {
    toggle.hidden = false;
    toggle.addEventListener('click', () => setOpen(toggle.getAttribute('aria-expanded') !== 'true'));
    nav.addEventListener('click', (event) => { if (event.target.closest('a')) setOpen(false); });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && nav.classList.contains('is-open')) setOpen(false, { focusToggle: true });
    });
    // Keep keyboard focus inside header while the sheet is open.
    header.addEventListener('focusout', (event) => {
      if (nav.classList.contains('is-open') && !header.contains(event.relatedTarget) && event.relatedTarget) setOpen(false);
    });
    matchMedia('(min-width: 851px)').addEventListener('change', (e) => { if (e.matches) setOpen(false); });
  }

  // Current section in the main navigation.
  const navLinks = [...document.querySelectorAll('.site-nav a[href^="#"]')];
  const byId = new Map(navLinks.map((a) => [a.hash.slice(1), a]));
  const sections = [...byId.keys()].map((id) => document.getElementById(id)).filter(Boolean);
  if ('IntersectionObserver' in window && sections.length) {
    const spy = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        navLinks.forEach((a) => a.removeAttribute('aria-current'));
        byId.get(entry.target.id)?.setAttribute('aria-current', 'location');
      }
    }, { rootMargin: '-40% 0px -55% 0px' });
    sections.forEach((s) => spy.observe(s));
  }

  const plateButtons = [...document.querySelectorAll('[data-plate-select]')];
  const plates = [...document.querySelectorAll('[data-plate]')];
  plateButtons.forEach((button, index) => button.addEventListener('click', () => {
    plates.forEach((plate, i) => { plate.hidden = i !== index; });
    plateButtons.forEach((b, i) => b.setAttribute('aria-pressed', String(i === index)));
  }));
  if (plateButtons.length > 1) document.querySelector('.plate-controls').hidden = false;

  const filters = document.querySelector('.filters');
  const groups = [...document.querySelectorAll('[data-area]')];
  const cards = [...document.querySelectorAll('.work-item')];
  const counter = document.getElementById('filter-status');
  function filter(area) {
    groups.forEach(group => { group.hidden = area !== 'all' && group.dataset.area !== area; });
    filters.querySelectorAll('button').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.filter === area));
    });
    const count = cards.filter(card => area === 'all' || card.dataset.kind === area).length;
    counter.textContent = counter.dataset.template.replace('{n}',count).replace('{total}',cards.length);
  }
  filters.addEventListener('click', event => {
    const button = event.target.closest('[data-filter]');
    if (button) filter(button.dataset.filter);
  });
  filters.hidden = false;

  const nodes = [...document.querySelectorAll('[data-node]')];
  const panels = [...document.querySelectorAll('[data-panel]')];
  function showPanel(panel, focus = false) {
    for (const other of panels) other.hidden = other !== panel;
    for (const node of nodes) {
      if (node.dataset.node === panel.dataset.panel) node.setAttribute('aria-current','true');
      else node.removeAttribute('aria-current');
    }
    if (focus) panel.focus({preventScroll:true});
  }
  function revealHash(hash, focus) {
    const target = document.getElementById(hash.slice(1));
    if (!target) return;
    const group = target.closest('[data-area]');
    if (group?.hidden) filter('all');
    if (target.matches('[data-panel]')) showPanel(target, focus);
  }
  if (panels.length) showPanel(panels[0]);
  // Reveal before native fragment navigation calculates the destination.
  document.addEventListener('click', event => {
    const anchor = event.target.closest('a[href^="#"]');
    if (anchor) revealHash(anchor.hash, anchor.classList.contains('node-link'));
  });
  function restoreHash() {
    revealHash(location.hash, false);
    if (location.hash.startsWith('#node-') || location.hash.startsWith('#p-')) {
      document.getElementById(location.hash.slice(1))?.scrollIntoView({behavior:'instant'});
    }
  }
  restoreHash();
  addEventListener('hashchange', restoreHash);
  document.querySelectorAll('.lang-switch a').forEach(anchor => anchor.addEventListener('click', () => {
    anchor.hash = location.hash;
  }));
  // Jinn Project Store product: price, sizes and sales status are read live from the
  // store, so this page never shows a price or "on sale" the store does not.
  const product = document.querySelector('[data-store-product]');
  if (product && 'fetch' in window) {
    const label = (key) => product.dataset[key] || '';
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
  }
})();
