# 情報構造（Phase 2.0）

3ページは対等で、閲覧順序を強制しない。どのページにも同じ位置に共通ナビゲーション（エントランス／目録／プロジェクトマップ・言語・動き）があり、最初の画面から他の2ページへ移動できる。

![情報構造図](../review/ia.png)

## 各ページが載せるもの・載せないもの

| 情報 | 正本 | A Entrance | B Directory | C Project Map |
| --- | --- | --- | --- | --- |
| プロジェクト名 | `catalog.json` | 全18件（目録の該当項目へのリンク） | 全18件 | 全18件 |
| 状態・説明・主リンク・副リンク | `catalog.json` | 載せない | 全件・全文 | 選んだ1件だけ全文 |
| 関係と根拠（11本） | `catalog.json` ＋ `data/relations-approved.json` | 載せない | 図と根拠つき一覧 | 線と理由 |
| 理念・四つの視点・法人概要・連絡先 | 現行トップの文言 | 全文 | フッターからAへ | フッターからAへ |
| 音楽統計・収蔵作品・Rightsの16ガイド・開発ログ | `music-stats.json`、`catalog.json` | 載せない | 全部 | 載せない |
| 直接アクセス（8件） | `catalog.json` の destinations | 冒頭 | 冒頭 | 概要欄の初期表示 |
| 検索エンジン向け構造化データ | 現行ページの出力を再構成 | 組織・サイト・ページ | 18件の一覧（ここだけ） | ページ（一覧はBを参照） |

名前・状態・説明・リンク・関係は `src/shared.mjs` の1つのモデルから3ページへ出力する。`tools/verify.mjs` が、3ページの表示が台帳と一致することと、関係の集合がBとCで同一であることを検査する。

## ページ間の移動

| どこから | どこへ | 導線 |
| --- | --- | --- |
| 全ページ | A・B・C | 共通ナビゲーション（ヘッダー）とフッター |
| A | B | 各領域のプロジェクト名 → `projects/#p-<id>`、「目録で詳しく見る」→ `projects/#area-<id>`、冒頭の「目録を開く」 |
| A | C | 各領域の「マップで見る」→ `project-map/#area-<id>`、冒頭の「プロジェクトマップを開く」 |
| B | C | 各項目の「マップで見る」→ `project-map/#p-<id>`（その星を選んだ状態で開く） |
| C | B | 概要欄の「目録で詳しく見る」→ `projects/#p-<id>`、領域カードから `projects/#area-<id>` |
| 言語切替 | 同じページの相手言語 | アドレスの `#…` を引き継ぐ（マップの選択も維持） |

## 既存の導線の保全

- 他ページがトップへ張っている8つのアンカー（`#top #projects #research #publications #culture #node-publications #about #contact`）はAに残している。
- 既存サービスの公開先URLは台帳の値をそのまま使い、変更していない。
- `docs/projects/` と `docs/project-map/` は現在存在せず、既存ページと衝突しない。マップを `/map/` としないのは、ThoughtMap、Knowledge Archiveの概念地図（`/archive/map/`）、各アトラスと紛らわしいため。

## 関係線（11本）

台帳の9本に、Owner承認済みの2本を加えた。

| 追加した関係 | 理由 | 根拠 |
| --- | --- | --- |
| Jinn Rights ↔ 論文・研究記録 | 技術白書が研究資料として登録されている | `research/publications/#jinn-rights-white-paper` |
| Knowledge Archive ↔ Music Archive | 概念地図の各概念ページが、曲名に概念語を含む録音を一覧する | `archive/map/` |

その他の候補（ThoughtMap ↔ Music Archive、ゼロフラットインソール ↔ 研究資料、権利管理上の関係など）は、ローカル環境での追加調査まで保留。単なる相互リンクは線にしていない。
