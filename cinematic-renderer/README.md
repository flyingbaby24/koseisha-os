# ThoughtMap Cinematic Renderer

ThoughtMapの公開版データから、映像作品「The Geography of Thought — 思考の地形」を描く独立レンダラーです。ThoughtMap本体とは別に動き、本番環境へは読み取り（GET）しか行いません。

## 使い方（Windows、RTX 5060 Ti想定）

前提は Python 3.11以上、PATHの通った `ffmpeg` と `curl` です。

このフォルダは `10_ThoughtMap` と同じ階層（`koseisha-os` の直下）に置いてください。遠景に使う研究地図をそこから読みます。

1. `setup.bat` を1回実行します。最後に表示される `Device:` がRTX、`encoder:` が `h264_nvenc` ならGPUで動いています。
2. `render.bat` を実行します。英語版と日本語版の90秒が `output` にできます。

| コマンド | 内容 |
|---|---|
| `render.bat` | 90秒の完成候補（英題・邦題）と検証 |
| `render.bat refresh` | ThoughtMapの最新の公開版を読み直し、空間から作り直す |
| `render.bat proto` | 3方向の試作と比較映像 |
| `render.bat still 30` | 30秒地点を静止画で確認 |
| `render.bat thumbs` | サムネイル候補を出力 |

表現の方向は環境変数 `LOOK` で変わります。`suminagashi`（墨流し、完成候補で採用）、`tide`（潮汐）、`liquid`（液体光）の3つです。

## 構成

| 場所 | 役割 |
|---|---|
| `config/film.json` | 楽曲、配置、地形、経路の起点と終点、引用文、題名 |
| `config/timeline.json` | カメラパス、潮位、光、関係線、作品の出現など、時間に関わる演出のすべて |
| `geo/fetch.py` | 公開版の取得。SHA-256が一致しない配布物は使わない |
| `geo/space.py` | 実データを1つの空間へ配置。関係線、地形、経路を計算 |
| `geo/sound.py` | 楽曲を60分の1秒ごとの制御曲線、打点、構造境界に変換 |
| `geo/film.py` | ある時刻の状態（カメラ、潮位、波紋、光）を決める |
| `geo/gfx.py`、`geo/glsl/` | OpenGL 3.3の描画。3方向はシェーダーの `LOOK` で分岐 |
| `geo/render.py` | 静止画、動画、分割レンダリング、符号化 |
| `geo/compare.py`、`geo/verify.py`、`geo/report.py` | 比較映像、検証、データ記録 |

`data`（取得物）、`build`（中間物）、`output`（成果物）はGitの管理外です。

## データが更新されたら

`render.bat refresh` だけで作り直せます。作品の座標は設定ファイルに書いていません。カメラは「起点の作品」「音楽の島の重心」「2つの島の間」など、データから求めた場所を基準に動きます。起点と終点の2作品と引用文だけは `config/film.json` で指定しています。引用文が原文にない場合は停止します。

遠景は `10_ThoughtMap` の研究地図を使います。場所が違うときは `config/film.json` の `research_projection` を直してください。見つからない場合、遠景なしで描きます。

## 途中で止めたとき

動画は5秒ずつの部品で保存します。同じコマンドをもう一度実行すると続きから再開します。設定、データ、シェーダーを変えると、部品は自動で作り直されます。
