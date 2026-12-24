"""Turns the registered ThoughtMap data into one coordinate space. Usage: python -m geo.space

Every point is a registered work. Position rules (also written to build/provenance.json):
  meaning   works that carry the registered `meaning` vector: UMAP with the settings of the
            existing ThoughtMap research projection, applied to the current release.
  track     a music video stands on the song whose recording it contains.
  wordless  songs without lyrics have no place in the meaning space. They form their own
            island from the registered music embedding; only its location is a composition.
  waiting   registered works that have neither. They get no invented place: in the last
            scene they arrive from outside.
"""
import gzip, hashlib, json, re, subprocess, sys
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree
from . import BUILD, DATA, ROOT, film_config
from .fetch import article, film, packet

unit = lambda x: x/np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-9)
MEDIA = {'text': 0, 'music': 1, 'video': 2}


class Release:
    def __init__(s):
        s.cat = packet('catalog'); s.W = s.cat['works']; s.D = {}
        for p in MEDIA: s.D.update(packet('detail-' + p))
        s.receipt = json.loads((DATA/'tm/receipt.json').read_text())

    def vec(s, axis):
        m = s.cat['axes'][axis]; out = {}
        for part, n in m['parts'].items():
            b = gzip.decompress((DATA/'tm'/f'{axis}-{part}.bin.tmz').read_bytes())
            v = np.frombuffer(b, '<f4', offset=n*12).reshape(n, m['dim'])
            out.update((b[j*12:j*12+12].hex(), v[j].astype(float)) for j in range(n))
        return out


def layout(R, C):
    """UMAP is slow and only stable for identical input, so it is keyed by release and settings."""
    key = hashlib.sha256(json.dumps([R.receipt['release'], C['layout']], sort_keys=True).encode()).hexdigest()[:16]
    f = BUILD/f'layout-{key}.npz'
    M, S = R.vec('meaning'), R.vec('db_sound_audio')
    k = list(M); w = [i for i in S if i not in M and R.W[i]['part'] == 'music']
    if not f.exists():
        import umap, warnings
        warnings.filterwarnings('ignore')
        L = C['layout']
        u = lambda x: umap.UMAP(n_components=2, metric=L['metric'], n_neighbors=L['n_neighbors'], min_dist=L['min_dist'], random_state=L['seed']).fit_transform(np.array(x))
        np.savez(f, a=u([M[i] for i in k]), b=u([S[i] for i in w]))
    z = np.load(f); return M, k, z['a'].astype(float), w, z['b'].astype(float)


def spacing(p):
    return float(np.median(cKDTree(p).query(p, 2)[0][:, 1]))


def similarity(a0, a1, b0, b1):
    """The similarity transform (rotation, uniform scale, shift) that carries a0 -> b0 and a1 -> b1."""
    z = lambda p: p[..., 0]+1j*p[..., 1]; k = (z(b1)-z(b0))/(z(a1)-z(a0))
    def go(x):
        q = (z(x)-z(a0))*k+z(b0); return np.stack([q.real, q.imag], -1)
    return go, abs(k)


def choose_route(R, C, M):
    """text -> music -> video -> image -> music -> text, maximising the weakest link.

    Each hop is scored by its percentile among all alternatives on the same registered axis,
    because cosines of different models cannot be compared directly.
    """
    W = R.W; o, d = C['route']['origin'], C['route']['destination']
    vis, img = R.vec('film_film_visual'), R.vec('db_visual_image'); tr, snd = R.vec('film_track_sound'), R.vec('db_sound_audio')
    songs = [i for i in M if W[i]['part'] == 'music']; X = unit(np.array([M[i] for i in songs])); at = {i: n for n, i in enumerate(songs)}
    pct = lambda s: s.argsort().argsort()/max(1, len(s)-1)
    so = X@unit(M[o]); po = pct(so); best = None
    owner = tracks(R)
    for v, m in owner.items():
        if m in at and v in vis and (best is None or po[at[m]] > best[0]): best = (po[at[m]], m, v)
    _, m1, v = best
    sd = X@unit(M[d]); m2 = songs[int(np.argmax([s if W[i].get('preview') and i != m1 else -1 for s, i in zip(sd, songs)]))]
    c = [i for i in songs if i in img and W[i].get('preview') and i not in (m1, m2)]
    sv = np.array([unit(img[i])@unit(vis[v]) for i in c]); sm = np.array([X[at[i]]@X[at[m2]] for i in c])
    j = int(np.argmax(np.minimum(pct(sv), pct(sm)))); x = c[j]
    hop = lambda a, b, axis, s, p, how='registered vectors': dict(a=a, b=b, axis=axis, value=round(float(s), 4), percentile=round(float(p)*100, 1), basis=how)
    same = float(unit(tr[v])@unit(snd[m1])) if v in tr and m1 in snd else 1.0
    stops = [dict(id=o, as_='text'), dict(id=m1, as_='music'), dict(id=v, as_='video'), dict(id=x, as_='image'), dict(id=m2, as_='music'), dict(id=d, as_='text')]
    hops = [hop(o, m1, 'meaning', so[at[m1]], po[at[m1]]), hop(m1, v, 'film_track_sound / db_sound_audio', same, 1, 'same recording: title and audio vector'),
            hop(v, x, 'film_film_visual / db_visual_image', sv[j], pct(sv)[j]), hop(x, m2, 'meaning', sm[j], pct(sm)[j]), hop(m2, d, 'meaning', sd[at[m2]], pct(sd)[at[m2]])]
    return stops, hops


def tracks(R):
    """Music video -> song. Title must match, and the audio vectors must agree (or the title is the only candidate)."""
    W = R.W; T, S = R.vec('film_track_sound'), R.vec('db_sound_audio'); out = {}
    norm = lambda t: ''.join(ch for ch in t.lower() if ch.isalnum())
    by = {}
    for i, w in W.items():
        if w['part'] == 'music': by.setdefault(norm(w['title']).removesuffix('exe'), []).append(i)
    for v, w in W.items():
        if w['part'] != 'video': continue
        c = by.get(norm(w['title']), [])
        if len(c) > 1 and v in T: c = sorted(c, key=lambda i: -float(unit(S[i])@unit(T[v])) if i in S else 0)
        if c: out[v] = c[0]
    return out


def build():
    C = film_config(); R = Release(); W = R.W; BUILD.mkdir(exist_ok=True)
    M, k, A, wl, B = layout(R, C)
    part = np.array([MEDIA[W[i]['part']] for i in k]); T = C['terrain']
    # Orient the meaning space: writing to the left, music to the right. A rotation, never a reflection.
    ct, cm = A[part == 0].mean(0), A[part == 1].mean(0); ax = unit(cm-ct); rot = np.array([[ax[0], ax[1]], [-ax[1], ax[0]]])
    A = (A-(ct+cm)/2)@rot.T; scale = C['layout']['radius']/np.percentile(np.linalg.norm(A, axis=1), 98); A *= scale
    # Wordless island: same grain as the meaning space, beyond the strait.
    B = (B-B.mean(0))*spacing(A)/spacing(B)
    B += np.array([0, -(np.abs(A[np.abs(A[:, 0]) < 9][:, 1]).max(initial=6) + np.abs(B[:, 1]).max() + 5.0)])
    field = {n[0]: n[1:] for n in packet('meaning.field')['nodes']}
    lift = np.array([field[i][2] for i in k]); lift = np.clip(lift/np.abs(lift).max(), -1, 1)
    ids, pos, rule, lf = list(k), [*A], ['meaning']*len(k), [*lift]
    ids += wl; pos += [*B]; rule += ['wordless']*len(wl); lf += [0.]*len(wl)
    where = {i: p for i, p in zip(ids, pos)}; own = tracks(R)
    for v, m in own.items():
        if m in where: ids.append(v); pos.append(where[m]); rule.append('track'); lf.append(0.)
    waiting = [i for i in W if i not in set(ids)]
    pos = np.array(pos); lf = np.array(lf); N = len(ids); idx = {i: n for n, i in enumerate(ids)}
    med = np.array([MEDIA[W[i]['part']] for i in ids])
    # Terrain = kernel density of the placed works at three scales: places, regions, continuity.
    h, g = T['half'], T['grid']; solid = med != 2
    H0, _, _ = np.histogram2d(pos[solid, 1], pos[solid, 0], bins=g, range=[[-h, h]]*2); H = np.zeros((g, g))
    for s, w in zip(T['sigma'], T['weight']):
        q = gaussian_filter(H0, s/(2*h/g), mode='constant'); H += w*(q/q.max())**.75
    H = H/H.max()*T['height']; ground = lambda p: map_coordinates(H, [(p[:, 1]+h)/(2*h)*g-.5, (p[:, 0]+h)/(2*h)*g-.5], order=1, mode='nearest')
    # Emergence order: similarity to the origin work, the reason why something appears next.
    o = C['route']['origin']; X = unit(np.array([M[i] for i in k])); near = X@unit(M[o]); S = R.vec('db_sound_audio')
    stops, hops = choose_route(R, C, M); m1 = stops[1]['id']
    sim = np.zeros(N); sim[:len(k)] = near
    for n in range(len(k), N):
        i = ids[n]; sim[n] = sim[idx[own[i]]]-1e-4 if rule[n] == 'track' else (float(unit(S[i])@unit(S[m1])) if m1 in S else 0)
    rule_arr = np.array(rule); w = rule_arr == 'wordless'
    if w.any(): sim[w] = np.percentile(near, 20+70*(sim[w].argsort().argsort()/max(1, w.sum()-1)))
    order = np.empty(N); order[(-sim).argsort(kind='stable')] = np.arange(N)/N
    # Relations: registered nearest neighbours first, then the strongest further cross-media pairs.
    rel, seen = [], set()
    def add(a, b, s, src, axis):
        q = (min(a, b), max(a, b))
        if a != b and q not in seen: seen.add(q); rel.append((a, b, s, src, axis))
    cos = {i: n for n, i in enumerate(k)}
    for a, b, axis in R.cat['relations']:
        if axis == 'meaning' and a in cos and b in cos: add(idx[a], idx[b], float(X[cos[a]]@X[cos[b]]), 0, axis)
    tx, mx = np.where(part == 0)[0], np.where(part == 1)[0]; G = X[tx]@X[mx].T; extra = []
    for r, row in zip(tx, G):
        for c in np.argpartition(-row, C['relations']['per_text'])[:C['relations']['per_text']]:
            if row[c] >= C['relations']['cross_min']: extra.append((float(row[c]), int(r), int(mx[c])))
    cross = lambda e: med[e[0]] != med[e[1]]
    for s, a, b in sorted(extra, reverse=True):
        if sum(map(cross, rel)) < C['relations']['max']: add(a, b, s, 1, 'meaning')
    for v, m in own.items():
        if v in idx and m in idx: add(idx[v], idx[m], 1.0, 2, 'same recording')
    for q in hops:
        if q['a'] in idx and q['b'] in idx: add(idx[q['a']], idx[q['b']], q['value'], 3, q['axis'])
    # The film-visual hop links a video to a cover image; its owner song is the placed work.
    rhythm = R.vec('rhythm'); rh = np.ones((N, 16))*.5
    for n, i in enumerate(ids):
        q = rhythm.get(i) if med[n] else None
        if q is not None and len(q) == 16: rh[n] = q/max(q.max(), 1e-6)
    tint, tile = atlas(ids, W, med); slips(ids, W, R.D, med)
    far = research(C, R, ids, pos, idx, W)
    np.savez_compressed(BUILD/'space.npz', pos=pos.astype('f4'), ground=ground(pos).astype('f4'), lift=lf.astype('f4'), medium=med.astype('i4'), order=order.astype('f4'),
        sim=sim.astype('f4'), rhythm=rh.astype('f4'), tint=tint.astype('f4'), tile=tile.astype('i4'), height=H.astype('f4'), rule=rule_arr,
        edges=np.array([[a, b] for a, b, *_ in rel], 'i4'), edge_value=np.array([r[2] for r in rel], 'f4'), edge_source=np.array([r[3] for r in rel], 'i4'),
        far=far[0].astype('f4'), far_density=far[1].astype('f4'), waiting_medium=np.array([MEDIA[W[i]['part']] for i in waiting], 'i4'), ids=np.array(ids), waiting=np.array(waiting))
    media(stops, R, C)
    name = lambda i: dict(id=i, medium=W[i]['part'], title=W[i]['title'], url=R.D[i].get('url', ''))
    prov = dict(release=R.receipt['release'], fetched=R.receipt['fetched'], packets=R.receipt['files'], works=len(W),
        media={m: int(sum(w['part'] == m for w in W.values())) for m in MEDIA}, sculpture_in_release=0,
        placement={r: int((rule_arr == r).sum()) for r in ('meaning', 'wordless', 'track')} | {'waiting': len(waiting)},
        relations=dict(registered=int(sum(r[3] == 0 for r in rel)), registered_cross_media=int(sum(r[3] == 0 and cross(r) for r in rel)), computed_cross_media=int(sum(r[3] == 1 for r in rel)), same_recording=int(sum(r[3] == 2 for r in rel)), cross_cosine_min=C['relations']['cross_min']),
        route=dict(stops=[dict(name(s['id']), shown_as=s['as_']) for s in stops], hops=hops), research=far[2],
        music=dict(name(C['music']['work']), start=C['music']['start'], edited=False),
        relation_list=[dict(a=ids[a], b=ids[b], a_title=W[ids[a]]['title'], b_title=W[ids[b]]['title'], value=round(s, 4), source=['registered', 'computed from registered vectors', 'same recording', 'route'][src], axis=x) for a, b, s, src, x in rel if med[a] != med[b]],
        works_shown=[dict(name(i), rule=r) for i, r in zip(ids, rule)] + [dict(name(i), rule='waiting') for i in waiting])
    (BUILD/'provenance.json').write_text(json.dumps(prov, ensure_ascii=False, indent=1), 'utf8')
    print(json.dumps({q: prov[q] for q in ('works', 'media', 'placement', 'relations', 'research')}, ensure_ascii=False))
    for s in prov['route']['stops']: print('  ', s['shown_as'], '|', s['title'], where.get(s['id'], pos[idx[s['id']]] if s['id'] in idx else None))
    for q in hops: print('     ', q['axis'], q['value'], 'percentile', q['percentile'])


def atlas(ids, W, med, t=96):
    """One sheet with the real cover of every song and the poster of every film, plus its mean colour."""
    n = int(np.ceil(np.sqrt(len(ids)))); sheet = np.zeros((n*t, n*t, 3), 'u1'); tint = np.ones((len(ids), 3))*[.93, .89, .80]; tile = -np.ones(len(ids), int)
    for j, i in enumerate(ids):
        u = W[i].get('preview'); p = DATA/'covers'/u.rsplit('/', 1)[1] if u else None
        if med[j] == 0 or not p or not p.exists(): continue
        im = np.asarray(Image.open(p).convert('RGB').resize((t, t), Image.LANCZOS)); y, x = divmod(j, n)
        sheet[y*t:y*t+t, x*t:x*t+t] = im; tile[j] = j; tint[j] = ((im/255.)**2.2).mean((0, 1))**(1/2.2)
    Image.fromarray(sheet).save(BUILD/'covers.png'); return tint, tile


def font(size, weight='Light'):
    from PIL import ImageFont
    import os
    for f, n in (('/usr/share/fonts/opentype/noto/NotoSerifCJK-%s.ttc' % weight, 0), ('/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc', 0),
                 (r'C:\Windows\Fonts\NotoSerifJP-VF.ttf', 0), (r'C:\Windows\Fonts\yuminl.ttf' if weight != 'Regular' else r'C:\Windows\Fonts\yumin.ttf', 0), (r'C:\Windows\Fonts\yumin.ttf', 0), (r'C:\Windows\Fonts\msmincho.ttc', 0)):
        if os.path.exists(f):
            face = ImageFont.truetype(f, size, index=n)
            if f.endswith('-VF.ttf'): face.set_variation_by_axes([400 if weight == 'Regular' else 300])   # a variable font opens at its thinnest weight
            return face
    raise SystemExit('A Japanese serif font is required (Noto Serif CJK / Yu Mincho)')


ROTATE = set('ー—―−-~〜～…‥「」『』（）()［］[]【】〈〉《》“”"→←＝=:：')

WORD = re.compile(r"[!-~\u00a1-\u024f\u2018-\u201d\u2013]*[A-Za-z0-9\u00c0-\u024f][!-~\u00a1-\u024f\u2018-\u201d\u2013]*|\\s+|.", re.S)


def column(draw_on, x, y, s, f, size, fill, step=1.08, limit=None, end=''):
    """Vertical Japanese typesetting that does not depend on optional shaping libraries.
    Latin words are set with their own widths and turned as a whole; lines break between words.
    Returns the position reached and the text that did not fit."""
    from PIL import Image as I, ImageDraw as D
    def size_of(w):
        if w.isspace(): return size*.42
        if w.isdigit() and len(w) < 3: return size*step
        if len(w) > 1 or w.isascii() and w.isalnum(): return f.getlength(w)+size*.10
        return size*(.99 if w in '—―' else step)
    words = WORD.findall(s); room = (limit or 1e9)-y+size/2; at = np.cumsum([0]+[size_of(w) for w in words]); n = len(words)
    if at[-1] > room:
        n = int(np.searchsorted(at, room-(size if end else 0), 'right'))-1
        while n > 1 and (words[n-1].isspace() or end and words[n-1] in '、。，．「『（'): n -= 1
        if n < 1:   # a word longer than the whole column is cut where the column ends
            k = max([1]+[k for k in range(1, len(words[0])) if size_of(words[0][:k]) <= room-(size if end else 0)]); words[:1] = [words[0][:k], words[0][k:]]; at = np.array([0, size_of(words[0])]); n = 1
        elif not end:
            if words[n] in '、。，．': n += 1   # hanging punctuation
            while 1 < n < len(words) and words[n] in '、。，．」』）】ー々！？っゃゅょッャュョぁぃぅぇぉァィゥェォ': n -= 1
    top = y-size/2
    for w, a in zip(words[:n]+[end]*(n < len(words) and bool(end)), at):
        if w.isspace(): continue
        run = len(w) > 1 or w.isascii() and w.isalnum(); flat = w.isdigit() and len(w) < 3; L = int(f.getlength(w))+size*2 if run and not flat else size*2
        t = I.new('L', (L, size*2)); D.Draw(t).text((L/2, size), w, font=f, fill=255, anchor='mm')
        if run and not flat or w in ROTATE: t = t.transpose(I.Transpose.ROTATE_270)
        dx, dy = (int(size*.55), -int(size*.55)) if w in '、。，．' else (int(size*.12), -int(size*.12)) if w in 'っゃゅょッャュョぁぃぅぇぉァィゥェォ' else (0, 0)
        draw_on.paste(fill, (int(x-t.width/2+dx), int(top+a+size_of(w)/2-t.height/2+dy)), t)
    return top+at[n]+size/2, ''.join(words[n:]).lstrip()


def slips(ids, W, D, med, w=128, h=512):
    """A strip of the real article for every text: title and opening lines, set vertically."""
    tx = [j for j in range(len(ids)) if med[j] == 0]; n = 40; rows = -(-len(tx)//n); sheet = Image.new('L', (n*w, rows*h)); f1, f2 = font(30, 'Regular'), font(14, 'Regular')
    for c, j in enumerate(tx):
        a = article(D[ids[j]]['url'].rstrip('/').rsplit('/', 1)[1]); t = Image.new('L', (w, h))
        column(t, 103, 30, W[ids[j]]['title'], f1, 30, 255, limit=h-18, end='…')
        rest = '\u3000'.join(re.sub(r'https?://\S+', '', l) for l in a['lines'] if l != a['title']).strip()[:900]
        for q in range(4): _, rest = column(t, 68-q*17, 32+q*6, rest, f2, 14, 150, limit=h-18)
        sheet.paste(t, (c % n*w, c//n*h))
    sheet.save(BUILD/'slips.png')
    (BUILD/'slips.json').write_text(json.dumps(dict(cols=n, rows=rows, index={str(j): c for c, j in enumerate(tx)})))


def research(C, R, ids, pos, idx, W):
    """The 63,891-document research map, carried into the film's space by the similarity
    transform that matches the centres of the writings and of the songs present in both maps.
    It supplies the far shore; nothing in it is moved by hand."""
    f = (ROOT/C['research_projection']).resolve()
    if not f.exists(): return np.zeros((0, 3)), np.zeros(0), dict(present=False)
    raw = f.read_bytes(); J = json.loads(raw); by = {}
    for i in ids:
        if W[i]['part'] != 'video': by.setdefault((W[i]['part'], W[i]['title'].strip()), i)
    a, b, kinds, rest = [], [], [], []
    for n in J['nodes']:
        p = (n['x'], n['z']); kind = {'user_suno': 'music', 'user_note': 'text', 'zip': 'text'}.get(n['source'])
        i = by.get((kind, n['title'].strip()))
        if i: a.append(p); b.append(pos[idx[i]]); kinds.append(kind)
        elif kind is None: rest.append((*p, n['y']))
    if len(a) < 50: return np.zeros((0, 3)), np.zeros(0), dict(present=False, matched=len(a))
    a, b, t = np.array(a), np.array(b), np.array(kinds) == 'text'; go, k = similarity(np.median(a[t], 0), np.median(a[~t], 0), np.median(b[t], 0), np.median(b[~t], 0)); rest = np.array(rest); q = go(rest[:, :2])
    H, xe, ye = np.histogram2d(q[:, 0], q[:, 1], bins=240); H = gaussian_filter(H, 2.); H /= H.max()
    den = H[np.clip(np.digitize(q[:, 0], xe)-1, 0, 239), np.clip(np.digitize(q[:, 1], ye)-1, 0, 239)]
    y = (rest[:, 2]-np.median(rest[:, 2]))*k
    return np.stack([q[:, 0], y, q[:, 1]], 1), den, dict(present=True, documents=len(J['nodes']), shown=len(rest), matched=len(a), scale=round(float(k), 3), centre=[round(float(v), 1) for v in q.mean(0)], sha256=hashlib.sha256(raw).hexdigest(), generated_at=J['projection']['generated_at'], algorithm=J['projection']['algorithm'])


def media(stops, R, C):
    """Large plates for the route: quotation, cover, and moving frames from one registered interval."""
    d = BUILD/'plates'; d.mkdir(exist_ok=True)
    for n, s in enumerate(stops):
        i = s['id']; w = R.W[i]
        if s['as_'] == 'text':
            a = article(R.D[i]['url'].rstrip('/').rsplit('/', 1)[1]); q = C['route']['quotes'].get(i) or [w['title']]; joined = ''.join(a['lines'])
            for line in q:
                if line not in joined and line != w['title']: raise SystemExit(f'Quotation is not in the article: {line}')
            size = 46; wd = 300+int(size*1.9)*len(q); im = Image.new('L', (wd, 1024)); f = font(size, 'Light'); g = font(20, 'Regular'); x = wd-100
            for m, line in enumerate(q): column(im, x, 120+m*64, line, f, size, 255, limit=1010); x -= int(size*1.9)
            column(im, 60, 330, w['title'], g, 20, 170, limit=1010)
        else:
            if s['as_'] == 'video':
                seg = R.D[i]['segments']; L = C['route']['film_segment_seconds']; t0 = max(seg, key=lambda q: min(q[1]-q[0], L)-.001*q[0])[0]; src = film(i); fd = d/f'{n}-frames'; fd.mkdir(exist_ok=True)
                if not any(fd.iterdir()):
                    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t0), '-t', str(L), '-i', str(src), '-vf', 'fps=30,scale=540:960:force_original_aspect_ratio=decrease,pad=540:960:-1:-1', '-q:v', '3', str(fd/'%04d.jpg')], check=True)
                s['interval'] = [t0, t0+L]
            else: Image.open(DATA/'covers'/w['preview'].rsplit('/', 1)[1]).convert('RGB').resize((768, 768), Image.LANCZOS).save(d/f'{n}-image.png')
            im = Image.new('L', (900, 64)); from PIL import ImageDraw; ImageDraw.Draw(im).text((6, 32), w['title'], font=font(34, 'Regular'), fill=255, anchor='lm')
        im.save(d/f'{n}-text.png')
    (d/'route.json').write_text(json.dumps(stops, ensure_ascii=False), 'utf8')


if __name__ == '__main__':
    build()
