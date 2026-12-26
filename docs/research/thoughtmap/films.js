/* Films of the ThoughtMap introduction. The browser's own controls do the playing; nothing of a
   video file is requested before the visitor presses play. */
(() => {
  const films = [...document.querySelectorAll('.film video')];

  // A poster is fetched when its film is about to scroll into view.
  const show = v => { v.poster = v.dataset.poster; };
  if ('IntersectionObserver' in window) {
    const near = new IntersectionObserver(entries => {
      for (const e of entries) if (e.isIntersecting) { show(e.target); near.unobserve(e.target); }
    }, { rootMargin: '600px 0px' });
    films.forEach(v => near.observe(v));
  } else films.forEach(show);

  for (const v of films) {
    const error = v.parentElement.querySelector('.film-error');
    const fail = () => { error.hidden = false; };
    v.addEventListener('error', fail);
    v.querySelector('source').addEventListener('error', fail);
    v.addEventListener('playing', () => { error.hidden = true; });
    // One film at a time.
    v.addEventListener('play', () => films.forEach(o => { if (o !== v) o.pause(); }));
  }
})();
