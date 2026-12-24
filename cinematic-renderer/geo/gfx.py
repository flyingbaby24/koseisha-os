"""OpenGL engine. One code path for an RTX card on Windows and for software GL in a container."""
import os, sys
from pathlib import Path
import moderngl
import numpy as np
from PIL import Image
from . import BUILD

Image.MAX_IMAGE_PIXELS = None
GL = Path(__file__).parent/'glsl'
LOOKS = {'tide': 0, 'suminagashi': 1, 'liquid': 2}


def context():
    if sys.platform.startswith('linux') and not os.environ.get('DISPLAY'): return moderngl.create_standalone_context(backend='egl', require=330)
    return moderngl.create_standalone_context(require=330)


class Engine:
    def __init__(s, look, size=(1920, 1080), space=None):
        s.g = g = context(); s.size = size; s.look = LOOKS[look]; w, h = size
        g.enable(moderngl.PROGRAM_POINT_SIZE); s.device = g.info['GL_RENDERER']
        common = (GL/'common.glsl').read_text(); head, rest = common.split('\n', 1); pre = f'{head}\n#define LOOK {s.look}\n{rest}\n'
        prog = lambda v, f: g.program(vertex_shader=pre+(GL/(v+'.vert')).read_text(), fragment_shader=pre.replace('\n', '\n#define FRAG\n', 1)+(GL/(f+'.frag')).read_text())
        s.p = {k: prog(*v) for k, v in dict(terrain=('terrain', 'terrain'), water=('full', 'water'), work=('work', 'work'), edge=('edge', 'edge'), point=('point', 'point'), plate=('plate', 'plate'), blur=('full', 'blur'), final=('full', 'final')).items()}
        tex = lambda sz, n=4, d='f2': g.texture(sz, n, dtype=d)
        s.scene, s.lit = tex(size), tex(size); s.depth = g.depth_texture(size); s.depth.compare_func = ''; s.depth.filter = (moderngl.NEAREST,)*2
        s.f_scene = g.framebuffer([s.scene], s.depth); s.f_water = g.framebuffer([s.lit]); s.f_lit = g.framebuffer([s.lit], s.depth)
        m = (w//2, h//2); s.mir = tex(m); s.f_mir = g.framebuffer([s.mir], g.depth_renderbuffer(m)); s.b = []
        for d in (4, 8, 16): a, b = tex((w//d, h//d)), tex((w//d, h//d)); s.b.append((a, b, g.framebuffer([a]), g.framebuffer([b])))
        s.out = g.texture(size, 3); s.f_out = g.framebuffer([s.out])
        for t in (s.scene, s.lit, s.mir): t.repeat_x = t.repeat_y = False
        s.full = {k: g.vertex_array(s.p[k], []) for k in ('water', 'blur', 'final')}; s.load(space); s.plates = {}
        s.title = None; s.v_plate = g.vertex_array(s.p['plate'], [(g.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], 'f4')), '2f', 'corner')])

    def image(s, path, mode, mip=True, aniso=4.):
        im = Image.open(path).convert(mode); t = s.g.texture(im.size, len(mode), im.tobytes(), alignment=1); t.repeat_x = t.repeat_y = False
        if mip: t.build_mipmaps(); t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); t.anisotropy = aniso
        return t

    def load(s, sp):
        g = s.g; H = sp['height']; s.height = g.texture(H.shape[::-1], 1, H.astype('f4').tobytes(), dtype='f4'); s.height.repeat_x = s.height.repeat_y = False
        n = 420; v = np.linspace(0, 1, n, dtype='f4'); uv = np.stack(np.meshgrid(v, v), -1).reshape(-1, 2); i = (np.arange(n-1)[:, None]*n+np.arange(n-1)).ravel()
        q = np.stack([i, i+1, i+n, i+1, i+n+1, i+n], 1).astype('i4'); s.v_ter = g.vertex_array(s.p['terrain'], [(g.buffer(uv.tobytes()), '2f', 'uv')], g.buffer(q.tobytes()))
        s.covers, s.slips = s.image(BUILD/'covers.png', 'RGB'), s.image(BUILD/'slips.png', 'L'); s.atlas_n = s.covers.width//96
        r = sp['rhythm'].astype('f4'); s.rhythm = g.texture((16, len(r)), 1, r.tobytes(), dtype='f4'); s.rhythm.repeat_x = s.rhythm.repeat_y = False
        corner = g.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], 'f4')); s.stride = 19
        s.wb = g.buffer(reserve=len(r)*s.stride*4, dynamic=True)
        names = ('xz', 'ground', 'lift', 'birth', 'sim', 'medium', 'seed', 'tile', 'tint', 'slip', 'focus', 'pad'); widths = (2, 1, 1, 1, 1, 1, 1, 1, 3, 4, 1, 2)
        have = [k in s.p['work'] for k in names]; fmt = ' '.join(f'{w}f' if ok else f'{w*4}x' for w, ok in zip(widths, have))+'/i'
        s.v_work = g.vertex_array(s.p['work'], [(corner, '2f', 'corner'), (s.wb, fmt, *[k for k, ok in zip(names, have) if ok])])
        t = np.linspace(0, 1, 49, dtype='f4'); strip = np.stack([np.repeat(t, 2), np.tile([-1, 1], 49)], 1).astype('f4')
        s.eb = g.buffer(reserve=max(1, len(sp['edges']))*48, dynamic=True); s.v_edge = g.vertex_array(s.p['edge'], [(g.buffer(strip.tobytes()), '2f', 'uvs'), (s.eb, '4f 4f 4f/i', 'ab', 'prop', 'prop2')])
        s.points = {}

    def cloud(s, name, p, attr):
        b = s.g.buffer(np.concatenate([p, attr], 1).astype('f4').tobytes()); s.points[name] = s.g.vertex_array(s.p['point'], [(b, '3f 3f', 'p', 'attr')])

    def set(s, prog, **kw):
        p = s.p[prog]
        for k, v in kw.items():
            if k in p: p[k].value = v if not isinstance(v, np.ndarray) else tuple(np.asarray(v, float).ravel())

    def sprites(s, st, vp, mirror, k):
        """Relations, works, plates and points, back to front. Used for the scene and for its reflection."""
        g = s.g; g.enable(moderngl.BLEND); g.blend_func = moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA
        view = st['view']; P = dict(vp=vp, mirror=mirror, px_scale=st['px_scale']*k)
        def points(name, kind, amount):
            if amount > 0 and name in s.points: s.set('point', kind=kind, amount=amount, **P); s.points[name].render(moderngl.POINTS)
        points('far', 0., st['shore'])
        if max(st['weight']) > .002:
            s.height.use(0); s.set('edge', height=0, weight=st['weight'], travel=st['travel'], **P); s.v_edge.render(moderngl.TRIANGLE_STRIP, instances=st['n_edges'])
        W = st['works']; d = st['work_dist']; plates = [q for q in st['plates'] if q['alpha'] > .003]; cut = [len(d)]
        for q in plates: cut.insert(-1, int(np.searchsorted(-d, -q['dist'])))
        a = 0
        for n, b in enumerate(cut):
            if b > a:
                s.wb.orphan(); s.wb.write(W[a:b].tobytes()); s.covers.use(0); s.slips.use(1); s.rhythm.use(2); s.height.use(3)
                s.set('work', covers=0, slips=1, rhythm=2, height=3, half_=st['half'], veil=st['veil'], atlas_n=float(s.atlas_n), view_right=view, settle=st['settle'], swell=st['swell'], forms=st['forms'], hold=st['hold'], glow=1., **P); s.v_work.render(moderngl.TRIANGLE_STRIP, instances=b-a)
            if n < len(plates):
                q = plates[n]; q['tex'].use(0); s.set('plate', img=0, at=q['at'], right=q['right'], size=q['size'], kind=q['kind'], alpha=q['alpha'], blur=q['blur']+mirror*1.5, drift=q['drift'], **P); s.v_plate.render(moderngl.TRIANGLE_STRIP)
            a = max(a, b)
        points('waiting', 1., st['arrive'])
        if not mirror: points('dust', 2., st['dust'])
        g.disable(moderngl.BLEND)

    def frame(s, st):
        g = s.g; w, h = s.size; sh = {k: st[k] for k in ('time', 'dawn', 'water', 'look_c_flow', 'eye', 'snd', 'snd2', 'sun')}; sh['res'] = (float(w), float(h))
        for k in s.p: s.set(k, **sh)
        vpr = lambda w, h: [s.set(k, vpr=(float(w), float(h))) for k in s.p]; vpr(w//2, h//2); s.eb.write(st['edges'].tobytes()); T = dict(height=0, half_=st['half'], swell=st['swell'], clip_y=st['water']); g.depth_func = '<='; vp = st['vp']
        # reflection: the world mirrored in the water plane
        s.set('edge', half_=st['half'], swell=st['swell'], settle=st['settle']); s.f_mir.use(); g.viewport = (0, 0, w//2, h//2); g.clear(0, 0, 0, 0); g.enable(moderngl.DEPTH_TEST)
        if st['water'] < st['peak']: s.height.use(0); s.set('terrain', vp=st['vp_mirror'], mirror=1., **T); s.v_ter.render()
        s.f_mir.depth_mask = False; s.sprites(st, vp, 1., .5); s.f_mir.depth_mask = True
        vpr(w, h); s.f_scene.use(); g.viewport = (0, 0, w, h); g.clear(0, 0, 0, 0, depth=1.); s.height.use(0)
        if st['water'] < st['peak']+3.: s.set('terrain', vp=vp, mirror=0., **T); s.v_ter.render()
        g.disable(moderngl.DEPTH_TEST); s.f_water.use(); s.scene.use(0); s.depth.use(1); s.mir.use(2); s.set('water', scene=0, depth=1, mirror_=2, ivp=st['ivp'], nrip=len(st['rip']), calm=st['calm'])
        if 'rip' in s.p['water']: s.p['water']['rip'].write(np.vstack([st['rip'], np.zeros((28-len(st['rip']), 4))]).astype('f4').tobytes())
        s.full['water'].render(moderngl.TRIANGLES, 3); s.f_lit.use(); s.f_lit.depth_mask = False; g.enable(moderngl.DEPTH_TEST); s.sprites(st, vp, 0., 1.); g.disable(moderngl.DEPTH_TEST); s.f_lit.depth_mask = True
        src = s.lit
        for a, b, fa, fb in s.b if st['bloom'] > 0 else []:
            ww, hh = a.size; fa.use(); g.viewport = (0, 0, ww, hh); src.use(0); s.set('blur', src=0, step_=(1.4/ww, 0.), knee=st['knee'] if src is s.lit else 0.); s.full['blur'].render(moderngl.TRIANGLES, 3); fb.use(); a.use(0); s.set('blur', step_=(0., 1.4/hh), knee=0.); s.full['blur'].render(moderngl.TRIANGLES, 3); src = b
        s.f_out.use(); g.viewport = (0, 0, w, h); s.lit.use(0)
        for n, q in enumerate(s.b): q[1].use(1+n)
        if s.title: s.title.use(4)
        s.set('final', src=0, b0=1, b1=2, b2=3, title=4, exposure=st['exposure'], bloom=st['bloom'], fade=st['fade'], title_a=st['title'] if s.title else 0., title_box=st['title_box'], frame=float(st['frame'] % 997), vign=st['vign'], wash=st['wash']); s.full['final'].render(moderngl.TRIANGLES, 3)
        return s.f_out.read(components=3, alignment=1)
