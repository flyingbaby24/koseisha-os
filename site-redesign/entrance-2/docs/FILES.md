# 変更ファイル一覧（Phase 2.0）

比較元：ブランチ `design/entrance-phase-1` の直前のコミット（`9263f29`）および `main`（`f9f7a1e5`）。

- **既存ファイルの変更：なし。** 追加はすべて `site-redesign/entrance-2/` の中。
- `docs/`（公開サイト）、`archive/`、`tests/`、`.github/`、`site-redesign/activity/`（掲載台帳）、`site-redesign/entrance-1/`（Phase 1.0 の候補）に差分はない。
- 追加ファイル数：82

## ルート

- `README.md`
- `build.mjs`

## src/（ページのソース）

- `src/a.css`
- `src/a.js`
- `src/a.mjs`
- `src/b.css`
- `src/b.js`
- `src/b.mjs`
- `src/base.css`
- `src/c.css`
- `src/c.js`
- `src/c.mjs`
- `src/header.css`
- `src/shared.mjs`

## data/（データ）

- `data/genres.json`
- `data/points.json`
- `data/relations-approved.json`

## tools/（生成・検証ツール）

- `tools/derive-data.mjs`
- `tools/interaction.mjs`
- `tools/measure.mjs`
- `tools/verify.mjs`

## integration/（恒久対策の具体案。未適用）

- `integration/entrance-guard.mjs`
- `integration/generate-index-ja.patch`
- `integration/make-manifest.mjs`
- `integration/rehearsal-failing-tests.txt`

## docs/（文書）

- `docs/ADOPTION-ROLLBACK.md`
- `docs/CODEX-HANDOVER.md`
- `docs/FILES.md`
- `docs/IA.md`
- `docs/VERIFICATION.md`

## dist/（ビルド済み候補版）

- `dist/assets/entrance/a.css`
- `dist/assets/entrance/a.js`
- `dist/assets/entrance/b.css`
- `dist/assets/entrance/b.js`
- `dist/assets/entrance/c.css`
- `dist/assets/entrance/c.js`
- `dist/assets/entrance/genres.json`
- `dist/assets/entrance/points.json`
- `dist/index-ja.html`
- `dist/index.html`
- `dist/project-map/index-ja.html`
- `dist/project-map/index.html`
- `dist/projects/index-ja.html`
- `dist/projects/index.html`

## review/（画面・動画・構造図・計測結果）

- `review/ia.png`
- `review/ia.svg`
- `review/interaction.json`
- `review/metrics.json`
- `review/phase2.fixed.json`
- `review/shots/first-pc-directory-en.jpg`
- `review/shots/first-pc-directory.jpg`
- `review/shots/first-pc-entrance-en.jpg`
- `review/shots/first-pc-entrance.jpg`
- `review/shots/first-pc-map-en.jpg`
- `review/shots/first-pc-map.jpg`
- `review/shots/first-sp-directory-en.jpg`
- `review/shots/first-sp-directory.jpg`
- `review/shots/first-sp-entrance-en.jpg`
- `review/shots/first-sp-entrance.jpg`
- `review/shots/first-sp-map-en.jpg`
- `review/shots/first-sp-map.jpg`
- `review/shots/first-tab-directory.jpg`
- `review/shots/first-tab-entrance.jpg`
- `review/shots/first-tab-map.jpg`
- `review/shots/full-pc-directory.jpg`
- `review/shots/full-pc-entrance.jpg`
- `review/shots/full-pc-map.jpg`
- `review/shots/full-sp-directory.jpg`
- `review/shots/full-sp-entrance.jpg`
- `review/shots/full-sp-map.jpg`
- `review/shots/full-tab-directory.jpg`
- `review/shots/full-tab-entrance.jpg`
- `review/shots/full-tab-map.jpg`
- `review/verify.json`
- `review/video/journey-pc.mp4`
- `review/video/journey-sp.mp4`
- `review/video/scroll-directory-pc.mp4`
- `review/video/scroll-directory-sp.mp4`
- `review/video/scroll-entrance-pc.mp4`
- `review/video/scroll-entrance-sp.mp4`
- `review/video/scroll-map-pc.mp4`
- `review/video/scroll-map-sp.mp4`

## 正式統合時に変更が必要になる既存ファイル（今回は未変更）

| ファイル | 変更内容 |
| --- | --- |
| `docs/index.html` `docs/index-ja.html` | Entranceの本番用ビルドに置き換え |
| `docs/projects/` `docs/project-map/` `docs/assets/entrance/` | 新規追加 |
| `docs/tools/generate-index-ja.mjs` | `integration/generate-index-ja.patch` を適用 |
| `docs/tools/entrance-guard.mjs` `docs/entrance.manifest.json` | 新規追加（保護ガードと保護台帳） |
| `docs/sitemap.xml` | 生成により4つのURLが追加される |
| `site-redesign/activity/catalog.json` | 承認済みの追加関係2件を移す |
| `tests/*.mjs` | リハーサルで失敗した21件を書き換え |
| `.github/workflows/site-ci.yml`、`CODEOWNERS` | 保護ガードの実行とOwner承認の設定 |
