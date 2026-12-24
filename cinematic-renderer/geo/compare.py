"""Comparison film of the three directions. Usage: python -m geo.compare

Part 1: one picture divided into three upright fields (same instant, same camera, same data).
Part 2: the three complete pictures side by side with their names.
"""
import subprocess
from PIL import Image, ImageDraw
from . import BUILD, OUT
from .render import encoder
from .space import font

NAMES = [('tide', 'A', '潮汐', 'Still Water'), ('suminagashi', 'B', '墨流し', 'Suminagashi'), ('liquid', 'C', '液体光', 'Liquid Light')]


def label(path, size, items):
    im = Image.new('RGBA', size, (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for x, y, s, px, a in items:
        f = font(px, 'Regular')
        for o in ((1, 1), (-1, 1), (0, 2), (0, 0)): d.text((x+o[0], y+o[1]), s, font=f, fill=(0, 0, 0, 90) if o != (0, 0) else (244, 240, 230, a), anchor='ls')
    im.save(path)


def main():
    d = BUILD/'compare'; d.mkdir(exist_ok=True); src = [OUT/f'proto-{k}-en.mp4' for k, *_ in NAMES]
    label(d/'a.png', (1920, 1080), [(640*n+36, 1040, f'{t}  {ja}', 26, 235) for n, (_, t, ja, en) in enumerate(NAMES)])
    c = [(24, 516, 0, 0), (984, 516, 0, 0), (24, 1056, 0, 0)]; it = [(x, y, f'{t}  {ja}  {en}', 20, 235) for (x, y, *_), (_, t, ja, en) in zip(c, NAMES)]
    it += [(1040, 700, '思考の地形  —  3つの方向性', 30, 235), (1040, 752, '同じ実データ・同じカメラ・同じ音楽', 20, 200), (1040, 800, 'A  夜明け前の静水に、作品が灯る', 20, 200), (1040, 836, 'B  墨が紙へ滲み、等高線だけが残る', 20, 200), (1040, 872, 'C  波の干渉が、五つの顔料になる', 20, 200)]
    label(d/'b.png', (1920, 1080), it)
    f = ('[0:v]split[a0][a1];[1:v]split[b0][b1];[2:v]split[c0][c1];' + ''.join(f'[{k}0]crop=640:1080:640:0[{k}s];' for k in 'abc') + '[as][bs][cs]hstack=3[h];[h][3:v]overlay=0:0,setsar=1[p1];'
         + ''.join(f'[{k}1]scale=960:540:flags=lanczos[{k}g];' for k in 'abc') + '[ag]pad=1920:1080:0:0:color=0x0b0c0f[g0];[g0][bg]overlay=960:0[g1];[g1][cg]overlay=0:540[g2];[g2][4:v]overlay=0:0,setsar=1[p2];'
         + '[p1][p2]concat=n=2:v=1:a=0,format=yuv420p[v];[0:a]asplit[x][y];[x][y]concat=n=2:v=0:a=1[s]')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *sum((['-i', str(p)] for p in src), []), '-i', str(d/'a.png'), '-i', str(d/'b.png'), '-filter_complex', f, '-map', '[v]', '-map', '[s]', *encoder(), '-r', '60', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', str(OUT/'comparison.mp4')], check=True)
    print('Wrote', OUT/'comparison.mp4')


if __name__ == '__main__':
    main()
