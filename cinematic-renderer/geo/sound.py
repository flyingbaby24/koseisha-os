"""Measured sound -> control curves at the film's frame rate. Usage: python -m geo.sound

Curves are 0..1 and smoothed with separate attack and release, so space breathes instead of
flickering. `onsets` and `boundaries` are times in seconds.
"""
import json, subprocess
import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from . import BUILD, DATA, film_config

SR, HOP, N = 24000, 400, 2048   # 60 analysis frames per second, the film's frame rate
BANDS = dict(low=(25, 140), mid=(140, 1200), high=(3000, 11000))


def decode(path, start, dur, ch=2):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(start), '-t', str(dur), '-i', str(path), '-ac', str(ch), '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(r, '<f4').reshape(-1, ch)


def follow(x, up, down, fps=60):
    a, b = np.exp(-1/(up*fps)), np.exp(-1/(down*fps)); y = np.empty_like(x); v = x[0]
    for i, q in enumerate(x):
        k = a if q > v else b; v = q+(v-q)*k; y[i] = v
    return y


def scale(x, lo=5, hi=97):
    a, b = np.percentile(x, [lo, hi]); return np.clip((x-a)/max(b-a, 1e-9), 0, 1)


def analyse(path, start, dur):
    y = decode(path, start, dur+1); m = y.mean(1); n = int(dur*60)
    m = np.pad(m, (N//2, N+HOP)); X = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(m, N)[::HOP][:n]*np.hanning(N))); f = np.fft.rfftfreq(N, 1/SR)
    db = 20*np.log10(1e-5+np.sqrt((X**2).mean(1))/N*4); out = {}
    out['loud'] = scale(follow(db, .25, 1.2), 4, 98); out['tide'] = scale(gaussian_filter1d(db, 150), 0, 100)
    for k, (a, b) in BANDS.items():
        e = 20*np.log10(1e-5+np.sqrt((X[:, (f >= a) & (f < b)]**2).mean(1))/N*4); out[k] = scale(follow(e, .02, .35 if k != 'low' else .55), 15, 98)
    out['bright'] = scale(gaussian_filter1d((X*f).sum(1)/(X.sum(1)+1e-6), 30))
    side = y[:, 0]-y[:, 1]; w = np.sqrt(np.convolve(np.pad(side, (0, N))**2, np.ones(N)/N, 'same')[::HOP][:n]); out['width'] = scale(gaussian_filter1d(w, 40))
    L = np.log1p(X*8); flux = np.r_[0, np.maximum(0, np.diff(L, axis=0)).mean(1)]; flux = flux-gaussian_filter1d(flux, 24)
    pk = (flux == maximum_filter1d(flux, 13)) & (flux > 1.6*flux.std()); t = np.where(pk)[0]; out['strike'] = follow(np.where(pk, np.clip(flux/np.percentile(flux[pk], 90), 0, 1), 0), .004, .5)
    # Structure: distance between the mean band profile of the 4 s before and after each moment.
    edges = np.geomspace(40, 11000, 25); G = np.stack([L[:, (f >= a) & (f < b)].mean(1) for a, b in zip(edges[:-1], edges[1:]) if ((f >= a) & (f < b)).any()], 1); W = 240; c = np.vstack([0*G[:1], G.cumsum(0)])
    nov = np.array([np.linalg.norm((c[i+W]-c[i])/W-(c[i]-c[i-W])/W) if W <= i < n-W else 0 for i in range(n)]); nov = gaussian_filter1d(nov, 20)
    b = np.where((nov == maximum_filter1d(nov, 300)) & (nov > np.percentile(nov, 60)))[0]
    return dict(curves=out, onsets=t/60, onset_strength=np.clip(flux[t]/flux[t].max(), 0, 1), boundaries=b/60, novelty=nov/nov.max())


def build(dur=90.0):
    C = film_config()['music']; p = DATA/'audio'/(C['work']+'.mp3'); r = analyse(p, C['start'], dur)
    np.savez_compressed(BUILD/'sound.npz', **r['curves'], onsets=r['onsets'], onset_strength=r['onset_strength'], boundaries=r['boundaries'], novelty=r['novelty'])
    print('onsets', len(r['onsets']), '| structural boundaries (s):', r['boundaries'].round(1).tolist()); return r


if __name__ == '__main__':
    build()
