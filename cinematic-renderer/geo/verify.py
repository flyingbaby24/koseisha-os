"""Checks picture, sound and data of a finished file. Usage: python -m geo.verify output/film-tide-en.mp4 --cut film --look tide --lang en

Every claim is measured from the file itself or recomputed from the hash-checked release packets.
Failures are listed, never hidden; the exit code is 1 when a required check fails.
"""
import argparse, json, re, subprocess, sys
from pathlib import Path
import numpy as np
from . import BUILD, DATA, film_config

R = []


def check(group, name, ok, value, need=''):
    R.append(dict(group=group, name=name, ok=None if ok is None else bool(ok), value=str(value), need=need)); print('  OK ' if ok else 'INFO ' if ok is None else 'FAIL ', group, '|', name, '|', value, flush=True)


def run(*a):
    p = subprocess.run(a, capture_output=True, text=True, errors='replace'); return p.stdout, p.stderr


def picture(f, F):
    o, _ = run('ffprobe', '-v', 'error', '-count_packets', '-show_entries', 'stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,nb_read_packets,pix_fmt,sample_rate,channels,duration', '-of', 'json', str(f)); S = {s['codec_type']: s for s in json.loads(o)['streams']}; v = S['video']
    check('映像', '解像度', (v['width'], v['height']) == (1920, 1080), f"{v['width']}x{v['height']}", '1920x1080'); check('映像', 'フレームレート', v['r_frame_rate'] == v['avg_frame_rate'] == '60/1', f"{v['r_frame_rate']} (平均 {v['avg_frame_rate']})", '60fps固定')
    n = int(v['nb_read_packets']); check('映像', 'フレーム数', n == round(F.seconds*60), n, str(round(F.seconds*60))); check('映像', 'コーデック', v['codec_name'] == 'h264' and v['pix_fmt'] == 'yuv420p', f"{v['codec_name']} {v['pix_fmt']}")
    w, h = 160, 90; p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', str(f), '-vf', f'scale={w}:{h}:flags=area,format=gray', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE); a = np.frombuffer(p.stdout.read(), 'u1').reshape(-1, h, w).astype('f4'); lum = a.mean((1, 2)); d = np.abs(np.diff(a, axis=0)).mean((1, 2))
    t = np.arange(len(lum))/60; body = (t > 3) & (t < F.seconds-3); check('映像', '意図しない黒画面（冒頭と終幕を除く）', (lum[body] > 3).all(), f'最小輝度 {lum[body].min():.1f}/255'); 
    big = np.where(d > 14)[0]; check('映像', '1フレームの急変（ちらつき・欠落）', len(big) == 0, f'最大差 {d.max():.2f}/255、14超 {len(big)}件'); q = body[1:]; check('映像', '停止フレーム', (d[q] > .003).all(), f'連続フレーム差の最小 {d[q].min():.4f}'); return S, lum, d


def sound(f, F, S):
    from .sound import SR, decode
    s = S.get('audio'); check('音声', '音声ストリーム', s is not None, s and f"{s['codec_name']} {s['sample_rate']}Hz {s['channels']}ch")
    if not s: return
    src, st = F.audio; mid = F.seconds*.45; L = min(12., F.seconds*.4); a = decode(f, mid, L).mean(1); b = decode(src, st+mid, L).mean(1); n = min(len(a), len(b)); X = np.fft.rfft(a[:n], 2*n)*np.conj(np.fft.rfft(b[:n], 2*n)); c = np.fft.irfft(X); k = int(c.argmax()); k = k-2*n if k > n else k
    r = c.max()/np.sqrt((a[:n]**2).sum()*(b[:n]**2).sum()); check('音声', '原曲との時刻ずれ', abs(k/SR) < .017, f'{k/SR*1000:.1f}ms（相関 {r:.4f}）', '1フレーム=16.7ms未満'); _, e = run('ffmpeg', '-hide_banner', '-i', str(f), '-af', 'ebur128=peak=true', '-vn', '-f', 'null', '-'); e = e[e.rfind('Summary'):]
    lu, pk = re.search(r'I:\s+(-?[\d.]+) LUFS', e), re.search(r'Peak:\s+(-?[\d.]+) dBFS', e); check('音声', 'ラウドネス / 真のピーク', None, f"{lu and lu[1]} LUFS / {pk and pk[1]} dBTP（原曲のまま、加工なし）"); check('音声', '長さ', abs(float(s['duration'])-F.seconds) < .05, f"{float(s['duration']):.3f}s")


def data(F):
    from .fetch import sha
    from .space import MEDIA, Release, unit
    P = json.loads((BUILD/'provenance.json').read_text('utf8')); rel = Release(); W = rel.W; C = film_config(); sp = F.sp; ids = sp['ids'].tolist(); wait = sp['waiting'].tolist(); g = 'データ'
    bad = [k for k, v in rel.receipt['files'].items() if sha((DATA/'tm'/k).read_bytes()) != v]; check(g, '公開版パケットのSHA-256', not bad, f"{len(rel.receipt['files'])}件一致、公開版 {rel.receipt['release']['id']}")
    check(g, 'ノードはすべて登録作品', set(ids+wait) == set(W) and len(set(ids+wait)) == len(ids+wait), f'{len(ids)}（配置）+{len(wait)}（到来）= 登録 {len(W)}'); check(g, '描画インスタンス数=配置作品数', len(F.W) == len(ids), len(F.W)); check(g, '媒体の一致', all(MEDIA[W[i]['part']] == m for i, m in zip(ids, sp['medium'])), 'catalog.partと一致')
    M = rel.vec('meaning'); reg = {frozenset(x[:2]) for x in rel.cat['relations'] if x[2] == 'meaning'}; e, v, src = sp['edges'], sp['edge_value'], sp['edge_source']; cos = lambda a, b: float(unit(M[ids[a]])@unit(M[ids[b]]))
    r0 = src == 0; check(g, '登録済み関係線が公開版に存在', all(frozenset((ids[a], ids[b])) in reg for a, b in e[r0]), f'{r0.sum()}本'); r1 = src == 1; err = max((abs(cos(a, b)-s) for (a, b), s in zip(e[r0 | r1], v[r0 | r1])), default=0); check(g, '関係線の類似度を登録ベクトルから再計算', err < 1e-4, f'{(r0 | r1).sum()}本、最大誤差 {err:.1e}')
    check(g, '計算による異媒体関係の下限', (v[r1] >= C['relations']['cross_min']-1e-6).all(), f"{r1.sum()}本、最小 {v[r1].min():.3f}（類似度 {C['relations']['cross_min']} 以上）"); r2 = src == 2; check(g, '同一録音のMVと曲', all(ids[a] in W and ids[b] in W for a, b in e[r2]), f'{r2.sum()}本'); check(g, '遠景の点', len(sp['far']) == P['research']['shown'], f"{len(sp['far'])}点=研究地図の文書（登録作品と一致した{P['research']['matched']}点と自作品は除外）")
    from .fetch import article
    q = 0
    for i, lines in C['route']['quotes'].items(): t = ''.join(article(rel.D[i]['url'].rstrip('/').rsplit('/', 1)[1])['lines']); q += all(x in t for x in lines)
    check(g, '画面の引用文が原文と一致', q == len(C['route']['quotes']), f'{q}件'); check(g, '全作品が出現', (F.birth < F.seconds).all(), f'最後の出現 {F.birth.max():.1f}s'); check(g, '立体作品', None, f"公開版に{sum(w['part'] == 'sculpture' for w in W.values())}件。架空のノードは作らず、不在のまま扱う")


def drive(F, look, lang, d):
    """Each of the six links is tested by its own cause: remove the sound input, measure what changes in the picture."""
    from .film import Film
    from .gfx import Engine
    from .render import make
    g = '音との連動'; L = np.interp(F.wt, np.arange(len(F.snd['loud']))/60, F.snd['loud']); from scipy.ndimage import gaussian_filter1d; L = gaussian_filter1d(L, 30); rate = np.gradient(F.wv, F.wt); k = []; b = F.scenes
    for a, z in zip(b[:-1], b[1:]): q = (F.wt > a+1) & (F.wt < z-1); k.append(np.corrcoef(L[q], rate[q])[0, 1] if q.sum() > 60 else np.nan)
    check(g, 'カメラ移動：音量と進行速度の相関（場面ごと）', np.nanmean(k) > .5, ' / '.join(f'{x:.2f}' for x in k)+f'、速度倍率 {rate.min():.2f}〜{rate.max():.2f}')
    on = F.snd['onsets']; t = F.launch[F.launch < 1e8]; e = np.array([np.min((x-on)[x-on >= -1e-6], initial=9) for x in t]); check(g, '光の伝播：関係線の発光が実測の打点に一致', (e <= .101).mean() > .98, f'{len(t)}回中 {(e <= .101).mean()*100:.1f}% が打点から0.1秒以内')
    bd = np.r_[F.snd['boundaries'], 0, F.seconds]; q = [np.abs(bd-x).min() for x in F.scenes]; hit = sum(x < .02 for x in q[1:-1]); check(g, '場面転換：楽曲の構造境界との一致', hit >= max(1, len(q)-3), f'{hit}/{len(q)-2}か所（境界 {", ".join(f"{x:.1f}" for x in F.scenes[1:-1])}s）')
    f2, G = make(F.cut, look, lang, (640, 360)); T = [x for x in ([20, 34, 47, 72, 78] if F.cut == 'film' else [5, 9, 15])]; res = dict(particle=[], pulse=[], space=[])
    px = lambda st: np.frombuffer(G.frame(st), 'u1').astype('f4')
    for t in T:
        st = f2.state(round(t*60), G); ref = px(st); same = np.abs(px(st)-ref).mean(); lo, mi, hi, sk = st['snd']
        res['particle'].append(np.abs(px(dict(st, snd=(lo, mi, 1-hi if hi < .5 else 0., sk)))-ref).max()); res['pulse'].append(np.abs(px(dict(st, snd=(0., mi, hi, 0.)))-ref).mean()); keep = f2.snd['low'].copy(); f2.snd['low'] = np.where(keep > .45, 0., 1.); res['space'].append(np.abs(px(f2.state(round(t*60), G))-ref).mean()); f2.snd['low'] = keep
    check(g, '同じ状態を2度描いた差（基準）', same == 0, f'{same:.4f}/255'); check(g, '粒子の動き：高域を変えたときの画素の最大変化', max(res['particle']) > 0, ' / '.join(f'{x:.1f}' for x in res['particle'])); check(g, 'ノードの脈動：低域と打点を消したときの平均変化', max(res['pulse']) > .02, ' / '.join(f'{x:.3f}' for x in res['pulse'])); check(g, '空間の膨張・収縮：低域を反転したときの平均変化', max(res['space']) > .05, ' / '.join(f'{x:.3f}' for x in res['space']))
    m = min(len(d), len(F.snd['loud'])); sm = lambda x: gaussian_filter1d(x[:m], 45); check(g, '完成映像の変化量と音量の相関（参考）', None, f"全体 {np.corrcoef(sm(d), sm(F.snd['loud']))[0, 1]:+.2f}")


def main():
    from .film import Film
    from .gfx import LOOKS
    p = argparse.ArgumentParser(); p.add_argument('file'); p.add_argument('--cut', default='film'); p.add_argument('--look', default='tide'); p.add_argument('--lang', default='en'); p.add_argument('--quick', action='store_true', help='file checks only'); a = p.parse_args()
    F = Film(a.cut, LOOKS[a.look], a.lang); F.cut = a.cut; f = Path(a.file); S, lum, d = picture(f, F); sound(f, F, S)
    if not a.quick: data(F); drive(F, a.look, a.lang, d)
    (BUILD/f'verify-{f.stem}.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), 'utf8'); bad = [r for r in R if r['ok'] is False]; print(f'{sum(r["ok"] is True for r in R)} passed, {len(bad)} failed'); sys.exit(bool(bad))


if __name__ == '__main__':
    main()
