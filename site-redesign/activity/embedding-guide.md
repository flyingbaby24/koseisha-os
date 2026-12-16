# Embedding Interactive Guide

[日本語](https://www.jinn-project.com/research/embedding/index-ja.html) ・ [English](https://www.jinn-project.com/research/embedding/)

公式サイトの技術解説。日英の HTML は言語ごとの共有・検索用 URL を持ち、章番号はフラグメントで引き継ぐ。第5章の作品探索と文章・思想の地図は別タブで開く。文章・思想の地図は Three.js の SearchScreen が案内リンクを描画し、CollectionBridge が親ページから受け取った表示言語を反映する。検索内容や作品 ID を URL に加えない。

## データと再生成

- 第2章では [paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/tree/e8f8c211226b894fcb81acc59f3b34ba3efd5f42) による日英各40件の事前計算値を用いる。類似度は元の384次元、座標は言語別の PCA。
- 第5章の書籍2,999件は [ThoughtMap](https://github.com/flyingbaby24/koseisha-os/tree/3c9a73d9817758bd727fc8603403f4ca5b5d1e9f/10_ThoughtMap) の公開書誌と公式 UMAP 座標に基づく。書名と作者は Gutendex および Project Gutenberg に由来する。本文、利用履歴、モデルの重みは含まない。
- 変更後はリポジトリ直下で `node docs/tools/generate-index-ja.mjs` を実行する。日英のトップ、各ページの共通要素、サイトマップ、Guide 専用のキャッシュ識別子が更新される。新しい必須ファイルは `docs/tools/embedding-worker.mjs` に追加する。
- `node --test tests/*.mjs` で自動生成物、リンク、データ、およびオフライン用の依存ファイルを確認する。配信には HTTPS または localhost を使う。保存完了後は日英の章とデモをオフライン利用できる。外部サイトへの移動には通信が必要。

## 計測

日英を同じプロジェクトに集計する。各章はページ表示中に画面中央で650ミリ秒継続して見えたときに一度記録する。デモは操作単位で記録する。ThoughtMap 本体へのクリックは作品探索と文章・思想に分け、通常の外部リンククリックを重ねて送信しない。検索語、選択項目、操作座標は送信しない。DNT と GPC を尊重する。
