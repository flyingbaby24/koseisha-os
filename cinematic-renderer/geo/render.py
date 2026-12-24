"""Render, preview and encode.

  python -m geo.render still --cut film --look tide --at 5 30 62        PNG frames
  python -m geo.render video --cut film --look suminagashi --lang en    full MP4 with sound
  python -m geo.render thumbs --look suminagashi                        thumbnail candidates
"""
import argparse, json, os, shutil, subprocess, sys, time
from pathlib import Path
import numpy as np
from . import BUILD, CONF, OUT, ROOT, film_config

FPS = 60


def make(cut, look, lang, size):
    from .film import Film, title_image
    from .gfx import Engine, LOOKS
    F = Film(cut, LOOKS[look], lang, size, FPS); G = Engine(look, size, F.sp); far = F.sp['far']
    if len(far): G.cloud('far', far, np.stack([F.sp['far_density'], np.zeros(len(far)), np.zeros(len(far))], 1))
    if F.arrivals.any(): G.cloud('waiting', F.arrivals[:, :3], F.arrivals[:, 3:])
    r = np.random.default_rng(3); G.cloud('dust', r.random((900, 3)), r.random((900, 3)))
    im = title_image(lang, size, look); G.title = G.g.texture(size, 1, im.tobytes(), alignment=1); return F, G


def encoder():
    """NVENC when the machine really has it, otherwise x264."""
    try:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=s=320x240:d=0.1', '-c:v', 'h264_nvenc', '-f', 'null', '-'], capture_output=True)
        if r.returncode == 0: return ['-c:v', 'h264_nvenc', '-preset', 'p7', '-tune', 'hq', '-rc', 'vbr', '-cq', '18', '-b:v', '0', '-spatial-aq', '1', '-bf', '0']
    except OSError: pass
    return ['-c:v', 'libx264', '-preset', os.environ.get('GEO_PRESET', 'medium'), '-crf', os.environ.get('GEO_CRF', '17')]


def chunk(a, first, last, path):
    F, G = make(a.cut, a.look, a.lang, a.size); w, h = a.size; log = []
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', str(FPS), '-i', '-', '-vf', 'vflip,scale=out_color_matrix=bt709:out_range=tv', *encoder(), '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-g', '120', '-threads', '2', str(path)], stdin=subprocess.PIPE)
    t0 = time.time()
    for n in range(first, last):
        st = F.state(n, G); p.stdin.write(G.frame(st)); log.append([n, *st['camera'], st['water'], st['dawn'], len(st['works']), len(st['rip']), *st['sound'].values()])
        if (n-first) % 60 == 59: print(f'{path.name} {n-first+1}/{last-first} {(n-first+1)/(time.time()-t0):.1f} fps', flush=True)
    p.stdin.close()
    if p.wait(): raise SystemExit('Encoder failed')
    np.save(path.with_suffix('.npy'), np.array(log))


def signature(cut):
    """Parts are reused only while data, direction and code are unchanged."""
    import hashlib
    h = hashlib.sha256(); T = json.loads((CONF/'timeline.json').read_text('utf8'))[cut]; h.update(json.dumps([T, film_config()], sort_keys=True).encode())
    for p in [BUILD/'space.npz', BUILD/'slips.png', BUILD/'covers.png', *sorted((BUILD/'plates').glob('*.png')), *sorted((ROOT/'geo/glsl').iterdir()), *(ROOT/'geo'/f for f in ('film.py', 'gfx.py', 'sound.py'))]: h.update(p.read_bytes())
    return h.hexdigest()[:10]


def video(a):
    from .film import Film
    F = Film(a.cut, 0, a.lang, a.size, FPS); total = round(F.seconds*FPS); sig = signature(a.cut); w = BUILD/f'parts-{a.cut}-{a.look}-{a.lang}-{a.size[1]}-{sig}'; w.mkdir(parents=True, exist_ok=True); step = 300; parts = [(i, min(total, i+step), w/f'{i:06d}.mp4') for i in range(0, total, step)]
    # Languages differ only while the title is visible; everything before it is shared.
    if a.share:
        t0 = min((F.when(k) for k, v in F.T['tracks']['title'] if v), default=0); keys = sorted((F.when(k), v) for k, v in F.T['tracks']['title']); t0 = max([k for k, v in keys if v == 0 and k < t0], default=0)
        for i, j, p in parts:
            q = BUILD/f'parts-{a.cut}-{a.look}-{a.share}-{a.size[1]}-{sig}'/p.name
            if j <= t0*FPS and q.exists() and not p.exists(): shutil.copy(q, p); shutil.copy(q.with_suffix('.npy'), p.with_suffix('.npy'))
    todo = [x for x in parts if not x[2].with_suffix('.npy').exists()]; run = []; env = dict(os.environ); cpu = 'llvmpipe' in a.device; jobs = a.jobs or (2 if cpu else 1); 
    if cpu: env['LP_NUM_THREADS'] = str(max(1, (os.cpu_count() or 2)//jobs))
    while todo or run:
        while todo and len(run) < jobs:
            i, j, p = todo.pop(0); run.append((subprocess.Popen([sys.executable, '-m', 'geo.render', 'chunk', '--cut', a.cut, '--look', a.look, '--lang', a.lang, '--size', *map(str, a.size), '--range', str(i), str(j), '--out', str(p)], env=env), p))
        for q in run[:]:
            if q[0].poll() is not None:
                run.remove(q)
                if q[0].returncode: [x[0].terminate() for x in run]; raise SystemExit(f'Part failed: {q[1]}')
        time.sleep(.3)
    lst = w/'list.txt'; lst.write_text(''.join(f"file '{p.name}'\n" for *_, p in parts)); OUT.mkdir(exist_ok=True); out = Path(a.out) if a.out else OUT/f'{a.cut}-{a.look}-{a.lang}.mp4'; src, st = F.audio; end = F.seconds
    np.save(BUILD/f'log-{a.cut}-{a.look}-{a.lang}.npy', np.vstack([np.load(p.with_suffix('.npy')) for *_, p in parts]))
    fd = 2.4 if a.cut == 'film' else 1.0; af = f'afade=t=in:d=0.15,afade=t=out:st={end-fd}:d={fd},apad' if a.cut == 'film' else f'afade=t=in:d=0.4,afade=t=out:st={end-fd}:d={fd},apad'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-i', str(lst), '-ss', str(st), '-i', str(src), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', af, '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-t', str(end), '-movflags', '+faststart', str(out)], check=True); print('Wrote', out)


def main():
    p = argparse.ArgumentParser(); p.add_argument('mode', choices=['still', 'thumbs', 'video', 'chunk', 'device']); p.add_argument('--cut', default='film'); p.add_argument('--look', default='suminagashi'); p.add_argument('--lang', default='en'); p.add_argument('--size', nargs=2, type=int, default=(1920, 1080)); p.add_argument('--at', nargs='*', type=float, default=[]); p.add_argument('--range', nargs=2, type=int); p.add_argument('--out'); p.add_argument('--jobs', type=int, default=0); p.add_argument('--share', help='reuse parts already rendered in this language'); a = p.parse_args(); a.size = tuple(a.size)
    if a.mode == 'chunk': return chunk(a, *a.range, Path(a.out))
    if a.mode == 'still':
        from PIL import Image
        F, G = make(a.cut, a.look, a.lang, a.size); d = Path(a.out or BUILD/'stills'); d.mkdir(parents=True, exist_ok=True); print(G.device, '| scenes', [round(x, 1) for x in F.scenes], '| saddle', round(F.saddle, 3)); 
        for t in a.at:
            s = time.time(); b = G.frame(F.state(round(t*FPS), G)); Image.frombytes('RGB', a.size, b).transpose(Image.FLIP_TOP_BOTTOM).save(d/f'{a.cut}-{a.look}-{t:05.1f}.png'); print(f'{t:.1f}s  {time.time()-s:.2f}s/frame')
        return
    if a.mode == 'thumbs':
        from PIL import Image
        d = OUT/'thumbnails'; d.mkdir(parents=True, exist_ok=True)
        for lang in ('en', 'ja'):
            F, G = make(a.cut, a.look, lang, a.size)
            for q in film_config()['thumbnails']:
                if lang == 'ja' and not q['title']: continue
                st = F.state(round(q['t']*FPS), G); st.update(title=float(q['title']), wash=0.); Image.frombytes('RGB', a.size, G.frame(st)).transpose(Image.FLIP_TOP_BOTTOM).save(d/f"{q['name']}{'-'+lang if q['title'] else ''}.png")
        print('Wrote', d); return
    from .gfx import context
    a.device = context().info['GL_RENDERER']; print('Device:', a.device, '| encoder:', encoder()[1])
    if a.mode == 'video': video(a)


if __name__ == '__main__':
    main()
