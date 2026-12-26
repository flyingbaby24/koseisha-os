// Writes the film section of the ThoughtMap introduction (English and Japanese)
// from docs/research/thoughtmap/films.json.
//
//   node docs/tools/build-thoughtmap-films.mjs
//
// To add a film:
//   1. Encode a web version of each language (H.264 + AAC, 720p, index first):
//        ffmpeg -i master.mp4 -vf scale=1280:720:flags=lanczos -c:v libx264 -preset slow
//          -crf 27 -maxrate 8M -bufsize 16M -x264-params chroma-qp-offset=-4:aq-mode=3
//          -pix_fmt yuv420p -g 120 -c:a copy -movflags +faststart web.mp4
//   2. Upload it to R2 under videos/ (served by media.jinn-project.com). Video files never go into this repository.
//      Give a changed file a new key: viewers may have the old one cached.
//   3. Put a poster per language (1280x720 WebP, up to 100 KB) in docs/research/thoughtmap/films/.
//   4. Append one entry to films.json (status "draft" keeps it off the page) and run this script.
//
// Only the part between the films:start and films:end markers is replaced.
// tests/jinn-thoughtmap-films.test.mjs checks that the pages are in sync.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../research/thoughtmap');
export const PAGES = { en: 'index.html', ja: 'index-ja.html' };
const START = '<!-- films:start -->', END = '<!-- films:end -->';

const TEXT = {
  en: {
    eyebrow: 'FILM', heading: 'Films made<br>from the map.',
    lead: 'Works of moving-image art that grow out of ThoughtMap’s real data. They are not feature demonstrations.',
    music: 'Music', length: 'Length', year: 'Year', player: t => `Video player: ${t}`,
    open: 'Open the video file', error: 'The video could not be loaded. Please check your connection and reload the page.',
  },
  ja: {
    eyebrow: '映像作品', heading: '思考地図から<br>生まれた映像。',
    lead: 'ThoughtMapの実データから生まれた映像芸術作品です。機能を紹介する動画ではありません。',
    music: '使用楽曲', length: '長さ', year: '制作年', player: t => `動画プレイヤー：${t}`,
    open: '動画ファイルを開く', error: '動画を読み込めませんでした。通信環境を確認し、ページを再読み込みしてください。',
  },
};

const esc = v => String(v).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const clock = s => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
// Same rule as the music-video site: encode each part of the object key, keep the slashes.
export const mediaUrl = (base, key) => `${base.replace(/\/+$/, '')}/${key.split('/').map(encodeURIComponent).join('/')}`;

export function validate({ mediaBaseUrl, films }) {
  if (!/^https:\/\//.test(mediaBaseUrl ?? '')) throw Error('films.json: mediaBaseUrl must be an https URL');
  const slugs = new Set();
  for (const f of films) {
    const need = (ok, what) => { if (!ok) throw Error(`films.json: ${f.slug ?? '(no slug)'}: ${what}`); };
    need(/^[a-z0-9]+(-[a-z0-9]+)*$/.test(f.slug ?? ''), 'slug must be lower-case words joined by hyphens');
    need(!slugs.has(f.slug), 'duplicate slug');
    slugs.add(f.slug);
    need(['draft', 'published'].includes(f.status), 'status must be draft or published');
    for (const k of ['duration', 'width', 'height', 'year']) need(Number.isInteger(f[k]) && f[k] > 0, `${k} must be a positive whole number`);
    need(/^https:\/\//.test(f.music?.url ?? ''), 'music.url must be an https URL');
    for (const l of Object.keys(PAGES)) {
      for (const [name, v] of [['title', f.title], ['description', f.description], ['music.title', f.music.title]]) need(v?.[l], `${name}.${l} is missing`);
      need(/\.mp4$/.test(f.media?.[l]?.videoKey ?? ''), `media.${l}.videoKey must be an .mp4 object key`);
      need(/^films\/[\w.-]+\.webp$/.test(f.media[l].poster ?? ''), `media.${l}.poster must be a .webp file in films/`);
    }
  }
}

function film(f, lang, base) {
  const t = TEXT[lang], other = lang === 'ja' ? 'en' : 'ja', id = `film-${f.slug}`;
  const src = esc(mediaUrl(base, f.media[lang].videoKey)), title = esc(f.title[lang]);
  return `      <article class="film" id="${id}" aria-labelledby="${id}-title">
        <video controls playsinline preload="none" width="${f.width}" height="${f.height}" style="--ar:${f.width}/${f.height}" data-poster="${esc(f.media[lang].poster)}" aria-label="${t.player(title)}"><source src="${src}" type="video/mp4"><a href="${src}">${t.open}</a></video>
        <p class="film-error" role="alert" hidden>${t.error}</p>
        <div class="film-text">
          <h3 id="${id}-title">${title}<span lang="${other}">${esc(f.title[other])}</span></h3>
          <div><p>${esc(f.description[lang])}</p>${f.note?.[lang] ? `<p class="film-note">${esc(f.note[lang])}</p>` : ''}
            <dl><div><dt>${t.music}</dt><dd><a href="${esc(f.music.url)}">${esc(f.music.title[lang])} <span lang="${other}">/ ${esc(f.music.title[other])}</span></a></dd></div><div><dt>${t.length}</dt><dd>${clock(f.duration)}</dd></div><div><dt>${t.year}</dt><dd>${f.year}</dd></div></dl></div>
        </div>
      </article>`;
}

export function renderSection(data, lang) {
  validate(data);
  const t = TEXT[lang], films = data.films.filter(f => f.status === 'published');
  if (!films.length) return '';
  return `
    <section class="section films" id="films" aria-labelledby="films-title">
      <div class="section-head"><div><p class="eyebrow">${t.eyebrow}</p><h2 id="films-title">${t.heading}</h2></div><p>${t.lead}</p></div>
${films.map(f => film(f, lang, data.mediaBaseUrl)).join('\n')}
    </section>
    <script defer src="films.js"></script>
    `;
}

export function applySection(html, section) {
  const a = html.indexOf(START), b = html.indexOf(END);
  if (a < 0 || b < a) throw Error('films:start / films:end markers not found');
  return html.slice(0, a + START.length) + section + html.slice(b);
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const data = JSON.parse(fs.readFileSync(path.join(dir, 'films.json'), 'utf8'));
  for (const [lang, page] of Object.entries(PAGES)) {
    const file = path.join(dir, page);
    fs.writeFileSync(file, applySection(fs.readFileSync(file, 'utf8'), renderSection(data, lang)));
    console.log(`wrote ${path.relative(process.cwd(), file)}`);
  }
}
