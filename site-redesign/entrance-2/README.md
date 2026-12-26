# Jinn Project Corporate Entrance Phase 2.0 — 共存構成（候補版）

2026-12-27 作成。Owner承認（2026-12-27）は**共存構成の設計・候補実装・検証まで**。本番変更、`main` へのマージ、Render再配備、既存公開ページの上書きは未承認で、行っていない。比較元は `main` の `f9f7a1e5`。

| ページ | 役割 | 候補版の場所 | 本番での想定URL |
| --- | --- | --- | --- |
| A Entrance | 企業紹介・理念・世界観 | `dist/index.html` `dist/index-ja.html` | `/` `/index-ja.html` |
| B Directory | 事業・研究・制作活動の目録 | `dist/projects/` | `/projects/` `/projects/index-ja.html` |
| C Project Map | プロジェクト間の関係を探索 | `dist/project-map/` | `/project-map/` `/project-map/index-ja.html` |

見るには、リポジトリのルートで `python3 -m http.server 8766` を実行し、`http://127.0.0.1:8766/site-redesign/entrance-2/dist/index-ja.html` を開く。候補版は `noindex` で、どこにも配備されていない。

## 文書

- `docs/IA.md` 情報構造（図は `review/ia.svg` `review/ia.png`）
- `docs/VERIFICATION.md` 検証報告書
- `docs/FILES.md` 変更ファイル一覧
- `docs/ADOPTION-ROLLBACK.md` 正式導入・復元手順
- `docs/CODEX-HANDOVER.md` ローカルCodex向け 正式統合・保全検証指示書
- `integration/` 恒久対策の具体案（未適用）：生成スクリプトへのパッチ、保護ガード、保護台帳の作成ツール、リハーサルで失敗した既存テストの一覧

## 構成

```
build.mjs               3ページを dist/ に出力（--production <outDir> で本番用。docs/ への書き込みは拒否）
src/shared.mjs          正本の読み込みと共通部品（共通ヘッダー・フッター・構造化データ）
src/{a,b,c}.mjs         Entrance / Directory / Project Map のページ構造
src/{a,b,c}.{css,js}    各ページ固有の見た目と動き        src/base.css, src/header.css  共通
data/relations-approved.json  Owner承認済みの追加関係2件（正式統合時に catalog.json へ移す）
data/points.json, genres.json ThoughtMap座標・ジャンル別録音数（tools/derive-data.mjs で導出）
tools/verify.mjs        静的検証（リンク、アンカー、正本との一致、秘密情報の混入など）
tools/interaction.mjs   ブラウザでの操作検証（キーボード、言語切替、ページ間移動、重なり）
tools/measure.mjs       読み込み・描画負荷・アクセシビリティの計測
dist/                   ビルド済み候補版        review/  画面・動画・構造図・計測結果
```

## 保全しているもの（変更なし）

- Phase 1.0 の候補 A・B・C、C改善前（`c-v1`）、C第2版の固定コピー（`c-v2`）：`site-redesign/entrance-1/`
- 既存の公開ページ・URL・検索索引・Embedding・権利証跡：`docs/` 以下に差分なし
- 掲載台帳 `site-redesign/activity/catalog.json`：変更なし（追加関係2件はこのディレクトリ内の別ファイルで重ねている）
