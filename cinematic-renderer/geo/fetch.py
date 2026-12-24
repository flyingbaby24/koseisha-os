"""Read-only acquisition of the current ThoughtMap release and the works the film shows.

Only GET requests are made. The release is accepted only when every packet matches the
SHA-256 manifest that the ThoughtMap client itself verifies, so a partial or stale copy
can never become a film.  Usage: python -m geo.fetch [--refresh]
"""
import concurrent.futures as cf, datetime, gzip, hashlib, json, re, subprocess, sys, urllib.parse
from . import DATA, ROOT, film_config

TM = 'https://thoughtmap.jinn-project.com'
PORTFOLIO = 'https://portfolio.jinn-project.com'
ARCHIVE = 'https://www.jinn-project.com/archive/articles/'
HOSTS = {'thoughtmap.jinn-project.com', 'portfolio.jinn-project.com', 'media.jinn-project.com', 'www.jinn-project.com'}
# Vector packets the renderer needs. Everything else in the release is left alone.
AXES = ['meaning', 'db_sound_audio', 'db_visual_image', 'film_film_visual', 'film_track_sound', 'rhythm', 'pulse']


def curl(url, out=None, timeout=300):
    if urllib.parse.urlsplit(url).netloc not in HOSTS:
        raise SystemExit('Host is not on the read-only list: ' + url)
    cmd = ['curl', '-sS', '--fail', '--retry', '3', '--max-time', str(timeout), url]
    r = subprocess.run(cmd + (['-o', str(out)] if out else []), capture_output=True)
    if r.returncode:
        raise RuntimeError(f'{url}: {r.stderr.decode(errors="replace").strip()}')
    return r.stdout


def sha(b):
    return hashlib.sha256(b).hexdigest()


def release(refresh):
    d = DATA/'tm'; d.mkdir(parents=True, exist_ok=True)
    rec = d/'receipt.json'
    if rec.exists() and not refresh:
        return json.loads(rec.read_text())
    active = json.loads(curl(TM + '/active.json'))
    check = curl(f"{TM}/data/{active['id']}/check.json")
    if sha(check) != active['sha']:
        raise SystemExit('Release manifest checksum mismatch')
    man = json.loads(check)
    if man['scope'] != 'approved-public':
        raise SystemExit('Only the approved public scope may be used')
    want = [f for f in man['files'] if f.split('.')[0] in ('catalog', 'detail-text', 'detail-music', 'detail-video')
            or f.split('.')[0].rsplit('-', 1)[0] in AXES or f == 'meaning.field.tmz']

    def one(f):
        p = d/f
        if not (p.exists() and sha(p.read_bytes()) == man['files'][f]):
            b = curl(f"{TM}/data/{active['id']}/{f}")
            if sha(b) != man['files'][f]:
                raise SystemExit('Packet checksum mismatch: ' + f)
            p.write_bytes(b)
        return f, man['files'][f]
    with cf.ThreadPoolExecutor(4) as pool:
        files = dict(pool.map(one, want))
    out = dict(release=active, fetched=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), files=files)
    rec.write_text(json.dumps(out, indent=1))
    return out


def packet(name):
    return json.loads(gzip.decompress((DATA/'tm'/(name + '.tmz')).read_bytes()))


def many(pairs, workers=4, group=30):
    """Small public images: a few keep-alive connections, never a burst."""
    todo = [(u, p) for u, p in pairs if not p.exists()]

    def go(chunk):
        a = ['curl', '-sS', '--fail', '--retry', '3', '--max-time', '60']
        for u, p in chunk:
            if urllib.parse.urlsplit(u).netloc not in HOSTS:
                raise SystemExit('Unexpected host ' + u)
            a += ['-o', str(p), u]
        return subprocess.run(a, capture_output=True).returncode
    with cf.ThreadPoolExecutor(workers) as pool:
        bad = [c for c in pool.map(go, [todo[i:i+group] for i in range(0, len(todo), group)]) if c]
    if bad:
        raise SystemExit(f'{len(bad)} image batches failed; run the fetch again')
    return len(todo)


def article(aid):
    """Approved public article text. The repository copy is preferred when present."""
    p = DATA/'articles'/(aid + '.json'); p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        src = ROOT.parent/'archive/content/articles'/(aid + '.json')
        if src.exists():
            a = json.loads(src.read_text('utf8')); html = a['html']; title = a['title']
        else:
            page = curl(ARCHIVE + aid + '/').decode()
            m = re.search(r'<article.*?</article>', page, re.S)
            html = m.group(0) if m else page
            title = re.search(r'<h1[^>]*>(.*?)</h1>', page, re.S).group(1)
        text = re.sub('<[^>]+>', '', re.sub(r'<br ?/?>|</p>|</h\d>|</li>', '\n', html))
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        p.write_text(json.dumps(dict(id=aid, title=re.sub('<[^>]+>', '', title), url=ARCHIVE + aid + '/', lines=lines), ensure_ascii=False), 'utf8')
    return json.loads(p.read_text('utf8'))


def song(work_id, detail):
    url = detail['music'][work_id]['body']
    p = DATA/'audio'/(work_id + '.mp3'); p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        curl(url, p)
    return p


def film(work_id):
    p = DATA/'mv'/(work_id + '.mp4'); p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        curl(f'{TM}/film/{work_id}', p, 900)
    return p


def main():
    rec = release('--refresh' in sys.argv)
    cat = packet('catalog'); W = cat['works']
    detail = {p: packet('detail-' + p) for p in ('text', 'music', 'video')}
    print('Release', rec['release']['id'], '|', len(W), 'works')
    cv = DATA/'covers'; cv.mkdir(exist_ok=True)
    n = many([(w['preview'], cv/(w['preview'].rsplit('/', 1)[1])) for w in W.values() if w['part'] in ('music', 'video') and w.get('preview')])
    print('Images', n, 'new')
    song(film_config()['music']['work'], detail)
    print('Ready. Route media is fetched by geo.space after the route is known.')


if __name__ == '__main__':
    main()
