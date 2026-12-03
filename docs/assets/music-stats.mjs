// Both the site and the maintenance command count the records used by the public player.
export function summarizeMusic(catalog, manifest) {
  if (!Array.isArray(catalog?.tracks) || !catalog.tracks.length ||
      !manifest?.tracks || typeof manifest.tracks !== 'object' || Array.isArray(manifest.tracks)) {
    throw new Error('Invalid music catalogue or lyric index');
  }

  const ids = new Set();
  const genres = new Set();
  const subgenres = new Set();
  let lyrics = 0;
  for (const track of catalog.tracks) {
    if (typeof track?.id !== 'string' || !track.id || ids.has(track.id) ||
        !track.tags || typeof track.tags !== 'object' || Array.isArray(track.tags)) {
      throw new Error('Invalid or duplicate recording');
    }
    ids.add(track.id);
    const lyricFile = Object.hasOwn(manifest.tracks, track.id) && manifest.tracks[track.id];
    if (typeof lyricFile === 'string' && lyricFile.trim()) lyrics++;
    for (const [axis, terms] of [['genre', genres], ['subgenre', subgenres]]) {
      const values = track.tags[axis] ?? [];
      if (!Array.isArray(values)) throw new Error('Invalid genre list');
      for (const value of values) {
        if (typeof value !== 'string') throw new Error('Invalid genre label');
        if (value.trim()) terms.add(value.trim());
      }
    }
  }
  return { tracks: ids.size, lyrics, genres: genres.size, subgenres: subgenres.size };
}

async function readJson(url) {
  const response = await fetch(url, { signal: AbortSignal.timeout(15000) });
  if (!response.ok) throw new Error('Unable to read ' + url + ' (HTTP ' + response.status + ')');
  return response.json();
}

export async function fetchMusicStats(sources) {
  const [catalog, manifest] = await Promise.all([readJson(sources.catalog), readJson(sources.lyrics)]);
  return { ...summarizeMusic(catalog, manifest), checked: new Date().toISOString(), sources };
}

const metricNames = ['tracks', 'lyrics', 'genres', 'subgenres'];
const day = 86400000;

function usable(stats, sources) {
  return stats?.sources?.catalog === sources.catalog && stats?.sources?.lyrics === sources.lyrics &&
    Number.isFinite(Date.parse(stats.checked)) && metricNames.every(name =>
      Number.isSafeInteger(stats[name]) && stats[name] >= 0) &&
    stats.tracks > 0 && stats.lyrics <= stats.tracks;
}

function showStats(region, stats) {
  const lang = region.closest('[lang]')?.lang || 'en';
  const numbers = new Intl.NumberFormat(lang);
  const date = new Intl.DateTimeFormat(lang, { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'Asia/Tokyo' });
  for (const element of region.querySelectorAll('[data-metric]')) {
    const metric = element.dataset.metric;
    if (metric === 'checked') {
      element.textContent = date.format(new Date(stats.checked));
      if (element.tagName === 'TIME') element.dateTime = stats.checked;
    } else if (metricNames.includes(metric)) {
      element.textContent = numbers.format(stats[metric]);
    }
  }
}

async function loadMusicStats(region) {
  const sources = { catalog: region.dataset.catalog, lyrics: region.dataset.lyrics };
  const cacheKey = 'jinn.music.v1:' + sources.catalog + ':' + sources.lyrics;
  let latest;
  function use(statistics) {
    if (usable(statistics, sources) &&
        (!latest || Date.parse(statistics.checked) > Date.parse(latest.checked))) {
      latest = statistics;
      showStats(region, statistics);
    }
  }
  try {
    use(JSON.parse(localStorage.getItem(cacheKey)));
  } catch { /* Browser storage is optional. */ }
  try {
    use(await readJson(region.dataset.snapshot));
  } catch { /* The catalogue can still be used directly. */ }
  if (latest && Date.now() - Date.parse(latest.checked) < day) return;

  async function refresh() {
    try {
      const statistics = await fetchMusicStats(sources);
      use(statistics);
      localStorage.setItem(cacheKey, JSON.stringify(statistics));
    } catch { /* Keep the last dated result or the page's fallback. */ }
  }
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) {
        observer.disconnect();
        void refresh();
      }
    }, { rootMargin: '250px' });
    observer.observe(region);
  } else {
    await refresh();
  }
}

if (typeof document !== 'undefined') {
  for (const region of document.querySelectorAll('[data-music-stats]')) void loadMusicStats(region);
}
