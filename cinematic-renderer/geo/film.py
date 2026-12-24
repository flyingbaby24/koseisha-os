"""Direction: turns (space, sound, timeline) into the engine state of any frame.

Everything is a pure function of time, so frames can be rendered in any order, in parallel,
or again after a data update. Anchors in the timeline ("origin", "strait", "plate3") are
resolved from the data; no world coordinate of a work is written in the configuration.
"""
import json, os, re
import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import CubicHermiteSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d, label, map_coordinates
from . import BUILD, CONF, film_config
from .space import font

SMOOTH = lambda x: x*x*(3-2*x)
LOOK_POST = {0: dict(bloom=.30, knee=.55, vign=.55), 1: dict(bloom=0., knee=1., vign=.10), 2: dict(bloom=.34, knee=.45, vign=.62)}


def saddle(H):
    """Highest water level at which the two largest islands are still one land: a property of the density."""
    lo, hi = 0., float(H.max())
    n = H.shape[0]; a, b = H[:, :n//2], H[:, n//2:]; pa = np.unravel_index(a.argmax(), a.shape); q = np.unravel_index(b.argmax(), b.shape); pb = (q[0], q[1]+n//2)
    for _ in range(24):
        m = (lo+hi)/2; l, _n = label(H > m); joined = l[pa] == l[pb] and l[pa] > 0; lo, hi = (m, hi) if joined else (lo, m)
    return lo


class Film:
    def __init__(s, cut='film', look=0, lang='en', size=(1920, 1080), fps=60):
        s.sp = dict(np.load(BUILD/'space.npz')); s.C = film_config(); s.T = T = json.loads((CONF/'timeline.json').read_text('utf8'))[cut]; s.fps = fps; s.size = size; s.look = look; s.lang = lang
        from .sound import analyse, decode
        cache = BUILD/f'sound-{cut}.npz'; snd = s.C['music']; src = BUILD.parent/'data/audio'/(snd['work']+'.mp3'); s.audio = (src, T['music_start']); s.seconds = T['seconds']
        if not cache.exists() or cache.stat().st_mtime < (CONF/'timeline.json').stat().st_mtime:
            r = analyse(src, T['music_start'], s.seconds+.5); tmp = cache.with_name(f'{cache.stem}-{os.getpid()}.npz'); np.savez_compressed(tmp, **r['curves'], onsets=r['onsets'], onset_strength=r['onset_strength'], boundaries=r['boundaries']); os.replace(tmp, cache)   # parallel workers never see half a file
        s.snd = dict(np.load(cache)); s.saddle = saddle(s.sp['height'])
        # Scene changes move to the nearest measured structural boundary of the music.
        b = s.snd['boundaries']; s.scenes = []
        for q in T['scenes']:
            near = b[np.abs(b-q).argmin()] if len(b) else q; s.scenes.append(float(near) if 0 < q < s.seconds and abs(near-q) <= 3.3 else float(q))
        s.tr = {k: s.track(v) for k, v in T['tracks'].items()}; s.space(); s.events(); s.camera()

    def when(s, v):
        if isinstance(v, (int, float)): return float(v)
        m = re.fullmatch(r'(scene:(\d)|saddle)([+-][\d.]+)?', v); base = s.saddle if m[1] == 'saddle' else s.scenes[int(m[2])]; return base+float(m[3] or 0)

    def track(s, keys):
        q = sorted((s.when(a), s.when(b)) for a, b in keys); t, v = np.array(q).T; t = t+np.arange(len(t))*1e-6; return (lambda x: float(v[0])) if len(t) < 2 else (lambda x, f=PchipInterpolator(t, v), a=t[0], z=t[-1]: float(f(np.clip(x, a, z))))

    def space(s):
        sp = s.sp; pos = sp['pos']; N = len(pos); rng = np.random.default_rng(7); s.seed = rng.random(N).astype('f4'); ids = sp['ids'].tolist(); at = {i: n for n, i in enumerate(ids)}
        s.route = json.loads((BUILD/'plates/route.json').read_text('utf8')); s.stop = [at[r['id']] for r in s.route]; m, r = sp['medium'], sp['rule']; P = lambda n: np.array([pos[n, 0], 0., pos[n, 1]])
        mean = lambda q: np.array([pos[q, 0].mean(), 0., pos[q, 1].mean()])
        s.anchor = dict(origin=P(s.stop[0]), music=mean((m == 1) & (r == 'meaning')), text=mean(m == 0), strait=(mean((m == 1) & (r == 'meaning'))+mean(m == 0))/2, wordless=mean(r == 'wordless') if (r == 'wordless').any() else np.zeros(3))
        for n, i in enumerate(s.stop): s.anchor[f'stop{n}'] = P(i)
        # Births: emergence order is similarity to the origin; early ones wait for a heard onset.
        b = np.array([[s.when(t), c] for t, c in s.T['births']]); c = np.minimum(b[:, 1], N); rank = sp['order']*N; s.birth = np.interp(rank+1, c, b[:, 0]); on = s.snd['onsets']
        for n in np.where(rank < 30)[0]:
            if rank[n] >= 1 and len(on): s.birth[n] = on[np.abs(on-s.birth[n]).argmin()]+.02*rank[n]
        slip = np.zeros((N, 4), 'f4'); J = json.loads((BUILD/'slips.json').read_text()); 
        for j, k in J['index'].items(): slip[int(j)] = [(k % J['cols'])/J['cols'], (k//J['cols'])/J['rows'], 1/J['cols'], 1/J['rows']]
        slip[m > 0, 0] = (np.where(m > 0)[0]+.5)/N; foc = np.zeros((N, 1))
        s.W = np.concatenate([pos, sp['ground'][:, None], sp['lift'][:, None], s.birth[:, None], sp['sim'][:, None], m[:, None], s.seed[:, None], sp['tile'][:, None], sp['tint'], slip, foc, np.zeros((N, 2))], 1).astype('f4')

    def events(s):
        sp, T, on = s.sp, s.T, s.snd['onsets']; E, src, val = sp['edges'], sp['edge_source'], sp['edge_value']; m = sp['medium']; pos = sp['pos']; o = s.stop[0]; rng = np.random.default_rng(11)
        crossing = (m[E[:, 0]] != m[E[:, 1]]) & (src != 2) | (src == 3); E = E.copy(); flip = E[:, 1] == o; E[flip] = E[flip][:, ::-1]; far = np.linalg.norm(pos[E[:, 0]]-pos[E[:, 1]], axis=1)
        s.E = E; s.drape = ~crossing; s.travel = 2.6; launch = np.full((len(E), 3), 1e9)
        first = np.where(crossing & (E[:, 0] == o))[0]; first = first[(-val[first]).argsort()]; a, b = map(s.when, T['relations']['origin']); q = on[(on >= a) & (on <= b)]; q = q if len(q) else np.linspace(a, b, 6)
        for n, e in enumerate(first): launch[e, 0] = q[min(int(n*len(q)/max(len(first), 1)), len(q)-1)]
        # Every wave is distributed over the measured onsets: strong relations on strong strikes.
        for w, (a, b) in enumerate(T['relations']['waves']):
            a, b = s.when(a), s.when(b); k = np.where((on >= a) & (on <= b))[0]; idx = np.where(crossing)[0]; idx = idx[(-(val[idx]+.12*rng.random(len(idx)))).argsort()]
            if not len(k): k = np.array([np.abs(on-a).argmin()])
            g = s.snd['onset_strength'][k]; g = np.cumsum(g+.25)/np.sum(g+.25); slot = np.searchsorted(g, (np.arange(len(idx))+.5)/len(idx)); launch[idx, w+1] = on[k[np.minimum(slot, len(k)-1)]]+rng.random(len(idx))*.10
        s.launch = launch; s.val = val; ev = []
        near = np.where(sp['order']*len(pos) < 40)[0]; ev += [(pos[n, 0], pos[n, 1], s.birth[n]+.25, .9 if n == o else .42) for n in near]
        some = rng.permutation(len(pos))[:110]; ev += [(pos[n, 0], pos[n, 1], s.birth[n]+.3, .26) for n in some]
        for q, (e, w) in enumerate(zip(*np.where(launch < 1e8))):
            if q % 4 == 0 or E[e, 0] == o: ev.append((*pos[E[e, 1]], launch[e, w]+s.travel*.98, .30+.30*val[e])); ev.append((*pos[E[e, 0]], launch[e, w], .22))
        for t, g in zip(on, s.snd['onset_strength']):   # the origin work answers strong strikes: the pulse of one node
            if g > .45: ev.append((*pos[o], t, .34*g))
        n = len(sp['waiting']); s.arrivals = np.zeros((n, 6), 'f4')
        if 'arrivals' in T and n:
            a, b = T['arrivals']; i = np.arange(n); r = 13+30*np.sqrt((i+.5)/n); th = i*2.399963; land = np.stack([r*np.cos(th)*1.25, r*np.sin(th)], 1); t0 = a+(b-a)*rng.random(n); dur = 4.+3.*rng.random(n)
            s.arrivals = np.stack([land[:, 0], 9+13*rng.random(n), land[:, 1], t0, dur, rng.random(n)], 1).astype('f4'); ev += [(land[k, 0], land[k, 1], t0[k]+dur[k]*.96, 1.15) for k in range(0, n, 9)]   # every ninth arrival opens a ring, so rings have time to grow
        s.ev = np.array(ev)

    def warp(s, t):
        """Camera time: loud passages move faster, quiet ones hold still. Scene boundaries stay fixed."""
        return float(np.interp(t, s.wt, s.wv))

    def camera(s):
        n = int(s.seconds*60)+31; t = np.arange(n)/60; L = np.interp(t, np.arange(len(s.snd['loud']))/60, gaussian_filter1d(s.snd['loud'], 30)); s.wt = t; s.wv = t.copy(); b = s.scenes[:-1]+[s.seconds+.5]
        for a, z in zip(b[:-1], b[1:]):
            q = (t >= a-1e-9) & (t <= z+1e-9); r = 1+1.4*(L[q]-L[q].mean()); ease = np.sin(np.linspace(0, np.pi, q.sum()))**.5; r = 1+(r-1)*ease; c = np.r_[0, np.cumsum((r[1:]+r[:-1])/2)]; s.wv[q] = a+(z-a)*c/max(c[-1], 1e-9)
        for p in s.T['plates']: q = s.anchor[f"stop{p['stop']}"]+np.array(p['offset'], float); s.anchor[f"plate{p['stop']}"] = q
        K = sorted(s.T['camera'], key=lambda k: s.when(k['t'])); tk = np.array([s.when(k['t']) for k in K]); A = lambda v: s.anchor[v[0]]*[1, 1 if v[0].startswith('plate') else 0, 1]+np.array(v[1:], float)
        V = np.array([[*A(k['eye']), *A(k['look']), k['fov']] for k in K]); d = np.diff(V, axis=0)/np.diff(tk)[:, None]; h = np.diff(tk)[:, None]; m = np.zeros_like(V)
        m[1:-1] = (d[:-1]*h[1:]+d[1:]*h[:-1])/(h[1:]+h[:-1]); lim = 2.2*np.minimum(np.abs(d[:-1]), np.abs(d[1:])); m[1:-1] = np.clip(m[1:-1], -lim, lim); s.keys = tk; s.path = CubicHermiteSpline(tk, V, m)
        # A last low-pass over the sampled path removes the corners in acceleration that splines leave.
        q = s.path(np.clip(s.wv, tk[0], tk[-1])); s.cam = gaussian_filter1d(q, 16, axis=0, mode='nearest')

    def state(s, frame, engine=None):
        t = frame/s.fps; g = lambda k: float(np.interp(t*60, np.arange(len(s.snd[k])), s.snd[k])); S = {k: g(k) for k in ('low', 'mid', 'high', 'strike', 'loud', 'bright', 'width')}
        W = s.tr['tide'](t); c = np.array([np.interp(t, s.wt, s.cam[:, i]) for i in range(7)]); eye, look, fov = c[:3], c[3:6], c[6]+.9*(S['low']-.45); eye = eye+[0, W, 0]; look = look+[0, W, 0]
        eye = eye+.018*np.array([np.sin(t*.61), np.sin(t*.83+1), np.sin(t*.47+2)]); w, h = s.size; f = look-eye; f /= np.linalg.norm(f); r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f)
        V = np.eye(4); V[:3, :3] = [r, u, -f]; V[:3, 3] = -V[:3, :3]@eye; n_, z_ = .12, 2200.; k = 1/np.tan(np.radians(fov)/2); P = np.array([[k*h/w, 0, 0, 0], [0, k, 0, 0], [0, 0, -(z_+n_)/(z_-n_), -2*z_*n_/(z_-n_)], [0, 0, -1, 0]]); VP = P@V
        M = np.eye(4); M[1, 1] = -1; M[1, 3] = 2*W; col = lambda m: m.T.astype('f4').ravel(); f3 = lambda v: tuple(float(x) for x in v); dist = (s.W[:, 0]-eye[0])*f[0]+(W+.6-eye[1])*f[1]+(s.W[:, 1]-eye[2])*f[2]
        live = np.where((dist > .1) & (s.birth < t) & (np.abs((s.W[:, 0]-eye[0])*r[0]+(s.W[:, 1]-eye[2])*r[2]) < dist*(1.05*w/h/k)+1.5))[0]; live = live[(-dist[live]).argsort(kind='stable')]; swell = 1+.05*(S['low']-.4)*s.tr['settle'](t)
        # ripples: the strongest current events near the view
        age = t-s.ev[:, 2]; q = (age > 0) & (age < 14); e = s.ev[q]; a = age[q]; rise = eye[1]-W; focus = eye+f*np.clip(rise/max(-f[1], .02), 3., 2.+3.2*rise); wgt = e[:, 3]*np.exp(-a*.28)/(1+.10*np.hypot(e[:, 0]-focus[0], e[:, 1]-focus[2])) if len(e) else np.zeros(0); many = float(np.clip(s.tr['rings'](t), 1, 28)); o = (-wgt).argsort()[:int(np.ceil(many))]
        rip = np.stack([e[o, 0], e[o, 1], a[o], e[o, 3]*np.clip((wgt[o]/(np.interp(many, np.arange(len(wgt)), -np.sort(-wgt)) if len(wgt) > many else 1e-3)-1)*5, 0, 1)*np.clip(wgt[o]*30, 0, 1)], 1) if len(o) else np.zeros((0, 4))
        # relations: the most recent launch of each edge
        L = np.where(s.launch <= t, s.launch, -1e9).max(1); L = np.where(L < -1e8, 1e9, L); E = s.E; p = s.sp['pos']; y = .55+1.3*s.sp['lift']*(1-s.tr['settle'](t))
        edges = np.concatenate([p[E[:, 0]], p[E[:, 1]], y[E[:, 0], None], y[E[:, 1], None], L[:, None], s.val[:, None], s.drape[:, None], s.seed[E[:, 0], None], s.sp['sim'][E[:, 1], None], 0*L[:, None]], 1).astype('f4')
        plates = [] if engine is None else [y for q in s.T['plates'] for x in [s.plate(engine, q, t, eye, f, W, S)] if x for y in s.caption(engine, x)]; plates.sort(key=lambda q: -q['dist']); far = s.sp['far']; WK = s.W[live]
        # Room around the work being visited: neighbours on the sight line step back, they are not removed.
        for q in plates:
            if q['caption']: continue
            e0 = eye[[0, 2]]; ray = np.array(q['at'])[[0, 2]]-e0; on = np.clip(((WK[:, :2]-e0)@ray)/(ray@ray), 0, 1.9); r2 = ((WK[:, :2]-e0-on[:, None]*ray)**2).sum(1); wide = .85*q['size'][0]+.6; WK[:, 16] = np.maximum(WK[:, 16], q['alpha']*np.maximum(.98*np.exp(-(r2/(wide*wide))**2), .56))
        sun = far.mean(0) if len(far) else np.array([-1, 0, .5]); sun = sun/np.linalg.norm(sun[[0, 2]]); sun[1] = .10+.16*s.tr['dawn'](t); post = LOOK_POST[s.look]
        return dict(time=t, frame=frame, dawn=s.tr['dawn'](t), water=W, look_c_flow=1., eye=f3(eye), snd=(S['low'], S['mid'], S['high'], S['strike']), snd2=(S['loud'], S['bright']), sun=f3(sun), vp=col(VP), vp_mirror=col(VP@M), ivp=col(np.linalg.inv(VP)), view=col(np.block([[np.array([r, u, -f]), np.zeros((3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]]).T),
            px_scale=k*h/2, half=float(s.C['terrain']['half']), swell=swell, peak=float(s.sp['height'].max())*1.06, settle=s.tr['settle'](t), forms=1., hold=1., veil=s.tr['veil'](t), weight=(s.tr['cross'](t), s.tr['drape'](t)), travel=s.travel, edges=edges, n_edges=len(E), works=WK, work_dist=dist[live], plates=plates, rip=rip.astype('f4'), calm=1.,
            shore=s.tr['shore'](t), arrive=s.tr['arrive'](t), dust=s.tr['dust'](t), exposure=s.tr['exposure'](t)*(1+.05*(S['loud']-.5)), fade=s.tr['fade'](t), title=s.tr['title'](t), wash=s.tr['wash'](t), title_box=(0., 0., 1., 1.), camera=(*eye, *look, fov), sound=S, **post)

    def plate(s, G, q, t, eye, f, W, S):
        a, b = s.when(q['in']), s.when(q['out']); al = SMOOTH(np.clip((t-a)/1.5, 0, 1))*SMOOTH(np.clip((b-t)/1.3, 0, 1)); n = q['stop']; r = s.route[n]
        if al <= 0: return None
        kind = {'text': 0, 'music': 1, 'image': 1, 'video': 2}[r['as_']]
        if kind == 2:
            fr = sorted((BUILD/f'plates/{n}-frames').iterdir()); key, path = f'{n}', fr[int((t-a)*30) % len(fr)]
            if G.plates.get(key, (0,))[0] != str(path):
                if key in G.plates: G.plates[key][1].release()
                G.plates[key] = (str(path), G.image(path, 'RGB'))
        elif f'{n}' not in G.plates: G.plates[f'{n}'] = ('', G.image(BUILD/f"plates/{n}-{'text' if kind == 0 else 'image'}.png", 'L' if kind == 0 else 'RGB'))
        tex = G.plates[f'{n}'][1]; at = s.anchor[f'plate{n}']+[0, W+.03*np.sin(t*.7+n), 0]; d = float((at-eye)@f); hh = q['height']/2; ww = hh*tex.width/tex.height
        # Fixed in space, facing the approach of the camera at the middle of its presence: parallax, not a billboard.
        i = int(np.clip((a+b)/2*60, 0, len(s.cam)-1)); v = s.cam[i, :3]-s.anchor[f'plate{n}']; v[1] = 0; v /= np.linalg.norm(v); right = np.array([v[2], 0, -v[0]])
        fd = float(np.linalg.norm(s.cam[i, :3]-s.anchor[f'plate{n}'])); blur = min(4.5, 1.7*abs(np.log2(max(d, .05)/fd))*1.6) if d > 0 else 0
        return dict(tex=tex, at=tuple(at), right=tuple(right), size=(ww, hh), kind=float(kind), alpha=float(al), blur=float(max(0, blur-.35)), dist=d, stop=n, caption=False, drift=float(n*3.1)) if d > .2 else None


    def caption(s, G, p):
        """The registered title of a picture, small, just under its lower left corner. Writings carry their own."""
        if p['kind'] < .5: return [p]
        k = f"{p['stop']}t"
        if k not in G.plates: G.plates[k] = ('', G.image(BUILD/f"plates/{p['stop']}-text.png", 'L'))
        tex = G.plates[k][1]; h = .062; w = h*tex.width/tex.height; at = np.array(p['at'])+np.array(p['right'])*(w-p['size'][0]+.05)-[0, p['size'][1]+.13, 0]
        return [p, dict(p, tex=tex, at=tuple(at), size=(w, h), kind=0., blur=p['blur']*.6, dist=p['dist']-1e-3, caption=True)]


def title_image(lang, size, look):
    """Set in one serif family, wide air, no effects."""
    w, h = size; im = Image.new('L', size); d = ImageDraw.Draw(im); a, b, c = film_config()['title'][lang]; k = h/1080
    def spaced(y, text, f, track):
        x = (w-sum(d.textlength(ch, font=f)+track for ch in text)+track)/2
        for ch in text: d.text((x, y), ch, font=f, fill=255, anchor='ls'); x += d.textlength(ch, font=f)+track
    if lang == 'ja': spaced(h*.172, b, font(int(82*k), 'Light'), 30*k); spaced(h*.236, a, font(int(27*k), 'Regular'), 9*k)
    else: spaced(h*.165, a, font(int(80*k), 'Light'), 9*k); spaced(h*.228, b, font(int(32*k), 'Regular'), 7*k)
    spaced(h*.288, c, font(int(20*k), 'Regular'), 6*k); return im
