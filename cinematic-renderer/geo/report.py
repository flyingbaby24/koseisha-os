"""Writes the record of the real data used and the measured checks as Markdown. Usage: python -m geo.report"""
import csv, json
from . import BUILD, OUT, film_config

RULE = dict(meaning='意味ベクトルによる配置', wordless='歌詞のない曲：音響ベクトルによる島', track='MV：同じ録音の曲の位置', waiting='第6幕で外から到来')
KIND = dict(text='文章', music='音楽', video='映像', sculpture='立体')


def main():
    P = json.loads((BUILD/'provenance.json').read_text('utf8')); C = film_config(); OUT.mkdir(exist_ok=True); esc = lambda s: str(s).replace('|', '/').replace('\n', ' '); r, m = P['relations'], P['research']; o = []
    o += ['# 参照した実データの記録', '', '本番環境へは読み取りだけを行い、公開版の配布物をSHA-256で照合してから使いました。', '', '| 項目 | 値 |', '|---|---|', f"| ThoughtMap公開版 | `{P['release']['id']}` |", f"| 公開版マニフェスト SHA-256 | `{P['release']['sha']}` |", f"| 取得日時（UTC） | {P['fetched']} |", f"| 登録作品 | {P['works']:,}件（" + '、'.join(f'{KIND[k]}{v:,}' for k, v in P['media'].items()) + f"、立体{P['sculpture_in_release']}） |"]
    o += ['| 作品の置き方 | ' + '、'.join(f'{RULE[k]} {v:,}' for k, v in P['placement'].items()) + ' |', f"| 登録済みの関係線 | {r['registered']:,}本（うち異なる媒体間 {r['registered_cross_media']}本）。登録された関係のうち意味の軸だけを、往復の重複をまとめて描いた。音響と映像の動きの軸は線にしていない |", f"| 登録ベクトルから計算した異媒体の関係 | {r['computed_cross_media']}本（コサイン類似度 {r['cross_cosine_min']} 以上） |", f"| 同じ録音の曲とMV | {r['same_recording']}組 |"]
    if m.get('present'): o += [f"| 遠景（研究地図） | {m['shown']:,}点／{m['documents']:,}文書、生成 {m['generated_at'][:10]}、SHA-256 `{m['sha256']}` |"]
    o += [f"| 音楽 | [{esc(P['music']['title'])}]({P['music']['url']})、冒頭から90秒、編集なし |", '', '## 第4幕の経路', '', '| 順 | 媒体 | 作品 | 映像での見せ方 | 使用区間 |', '|---|---|---|---|---|']
    st = json.loads((BUILD/'plates/route.json').read_text('utf8')); how = dict(text='原文の引用', music='公開カバー画像', video='公開MVの断片', image='公開カバー画像（視覚として）')
    for n, (s, q) in enumerate(zip(P['route']['stops'], st), 1): o.append(f"| {n} | {KIND[s['medium']]} | [{esc(s['title'])}]({s['url']}) | {how[s['shown_as']]} | {'〜'.join(f'{x:g}' for x in q['interval'])+'秒' if 'interval' in q else '—'} |")
    o += ['', '| つながり | 登録軸 | 類似度 | 全候補中の順位（百分位） |', '|---|---|---|---|']; t = {s['id']: s['title'] for s in P['route']['stops']}
    for h in P['route']['hops']: o.append(f"| {esc(t[h['a']])} → {esc(t[h['b']])} | {h['axis']} | {h['value']:.3f} | {h['percentile']:.1f} |")
    o += ['', '## 実データではないもの', '', '次は演出です。作品としては数えず、`works_shown` にも含みません。', '', '- 微細な塵（900点、カメラ周辺だけ）', '- 水面、波紋の広がり方、空と太陽の色', '- 作品が水面から浮く高さの一部（意味地図の第3主成分に、固定の小さな揺らぎを加えたもの）', '- 歌詞のない曲の島と、到来する作品の着地点（作品は実在、場所だけが構図）', '', '## 異なる媒体を結ぶ関係', '', '| 作品A | 作品B | 値 | 根拠 |', '|---|---|---|---|']
    src = {'registered': '登録済み', 'computed from registered vectors': '登録ベクトルから計算', 'same recording': '同じ録音', 'route': '経路'}
    for x in sorted(P['relation_list'], key=lambda x: (x['source'] != 'registered', -x['value'])): o.append(f"| {esc(x['a_title'])} | {esc(x['b_title'])} | {x['value']:.3f} | {src[x['source']]} |")
    o += ['', f"## 映像に登場する全作品（{len(P['works_shown']):,}件）", '', '| 媒体 | 作品 | 置き方 |', '|---|---|---|'] + [f"| {KIND[w['medium']]} | [{esc(w['title']).replace('[', '(').replace(']', ')')}]({w['url']}) | {RULE[w['rule']]} |" for w in P['works_shown']]
    names = ['frame', 'time', 'eye_x', 'eye_y', 'eye_z', 'look_x', 'look_y', 'look_z', 'fov', 'water', 'dawn', 'works_in_view', 'ripples', 'low', 'mid', 'high', 'strike', 'loud', 'bright', 'width']
    for f in sorted(BUILD.glob('log-film-*.npy')):   # the camera and the sound that drove it, for every rendered frame
        import numpy as np
        with open(OUT/f'camera-path-{f.stem[9:]}.csv', 'w', newline='', encoding='utf-8') as h:
            w = csv.writer(h); w.writerow(names); [w.writerow([int(q[0]), f'{q[0]/60:.4f}', *(f'{x:.4f}' for x in q[1:])]) for q in np.load(f)]
    (OUT/'data-record.md').write_text('\n'.join(o)+'\n', 'utf8'); v = ['# 検証結果', '']
    for f in sorted(BUILD.glob('verify-*.json')):
        if not (OUT/(f.stem[7:]+'.mp4')).exists(): continue
        R = json.loads(f.read_text('utf8')); v += [f'## {f.stem[7:]}.mp4', '', '| 分類 | 確認項目 | 結果 | 実測値 | 基準 |', '|---|---|---|---|---|'] + [f"| {x['group']} | {x['name']} | {'参考' if x['ok'] is None else '合格' if x['ok'] else '**不合格**'} | {esc(x['value'])} | {x['need'] or '—'} |" for x in R] + ['']
    (OUT/'verification.md').write_text('\n'.join(v), 'utf8'); print('Wrote', OUT/'data-record.md', OUT/'verification.md')


if __name__ == '__main__':
    main()
