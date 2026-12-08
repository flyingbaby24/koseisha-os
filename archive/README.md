# Jinn Project Knowledge Archive

日英版の差分生成、原文対照、確認状態、Staging更新は[日英版の運用手順](EDITIONS.md)を参照してください。

noteのエクスポートZIPから、公式サイト内の文章・思想・研究アーカイブ（`/archive/`）を生成する仕組みです。
外部サービスに依存せず、Python標準ライブラリとNode.js（既存サイトの生成器）だけで動きます。追加の月額費用はありません。

## 公開URL

| URL | 内容 |
| --- | --- |
| `/archive/` | 入口（検索、テーマ、新着、他の収蔵への導線） |
| `/archive/articles/{note_id}/` | 記事。URLはnoteの記事ID（例 `n0cb019bfc02f`）で、題名を変えても変わりません |
| `/archive/search/` | 日本語・英語の全文検索（分割インデックス、遅延読み込み） |
| `/archive/topics/`、`/archive/topics/{id}/` | 13テーマ（複数所属可） |
| `/archive/timeline/`、`/archive/timeline/{yyyy}/` | 年表と概念の時系列変遷 |
| `/archive/map/`、`/archive/map/{concept}/` | Knowledge Atlas（概念地図） |
| `/archive/feed.xml` | RSS |
| `/archive/data/atlas.json` | 概念・記事・論文・楽曲ノードと根拠付きエッジ（ThoughtMap等への受け渡し用） |

公式サイトは GitHub Pages が `main` の `docs/` を配信しています（Cloudflare Pagesではありません）。そのため生成物は `docs/archive/` に置き、
既存の `docs/tools/generate-index-ja.mjs` が共通ナビ・OGP補完・サイトマップを付与します。

## データの置き場所

| 場所 | 内容 | Git |
| --- | --- | --- |
| `D:\JinnProject\imports\*.zip`（または `JINN_IMPORTS_DIR`、`--imports-dir`） | noteのエクスポートZIP。読むだけで変更しません | 管理外 |
| `<imports>\_archive_private\` | 展開した原本XML（`raw/`）、下書き（`drafts/`）、確認待ち（`quarantine/`）、スナップショット、実行ログ、note照会結果、`review.json` | 管理外 |
| `archive/content/` | 公開記事だけの正規化データ（サニタイズ済みHTML、日時、元URL、本文ハッシュ）と `manifest.json`、件数だけの `import-log.json` | 管理 |
| `archive/meta/` | 分類メタデータ。本文とは別ファイルで、後から修正できます | 管理 |
| `docs/archive/` | 生成物（HTML、検索インデックス、`media/` の画像）。`assets/` だけが手書き | 管理 |

下書き・パスワード付き・確認待ちの記事は、ID・題名を含めて `archive/` と `docs/` に一切書き出しません（テストで検証）。
このリポジトリは公開されているため、非公開の情報は必ず `_archive_private` 側に置かれます。

## ローカル管理画面

Python 3.12以降（Tk付き）とNode.js 22以降を用意し、公式サイトのリポジトリで次を実行します。

```sh
python archive/tools/manage_import.py
```

1. **ZIPを選ぶ**で、Git管理外に保存したnoteの完全エクスポートを開きます。既存の除外済み `imports/` も使えます。画面に原本件数、WXRの状態、記事名と差分が表示されます。
2. 無料で一般公開中で、本文・画像を転載できるとOwnerが確認した行を選び、**選択行を公開対象にする**を押します。一括確認済みなら**候補をすべて選択**を使えます。下書き・鍵付き・既知の制限付き記事は対象外です。選択は今回のZIPにだけ適用され、noteへの個別照会は発生しません。
3. **差分と公開件数を確認**で掲載・取り下げ・画像差分を確認します。選択から外した記事と完全エクスポートから消えた記事は、この取り込みで取り下げます。詳細はZIPに隣接する `_archive_private/logs/` に保存されます。
4. **インポート・生成・検証**で内容を確定します。既存のインポーターと公式サイト生成器を実行し、掲載ID、画像ハッシュ、検索・リンク、既存サイトの回帰を検証します。生成・検証失敗時はスナップショットから復元します。Staging配備と本番昇格は別操作です。

## Jinn Analytics

各ページの公開パスを公式サイト共通の `jinn-path` と `assets/jinn-events.js` で計測します。Archiveのテンプレートに独自のCloudflareビーコンは設置しません。共通トラッカーは本番ホストでのみ動作し、検索語は送信しません。

取込後、Jinn-Analyticsのリポジトリで `python scripts/content-catalog.py --archive-only <公式サイトのチェックアウト>` を実行すると、受信側の許可リストとレポート用パスが更新されます。Owner承認後に受信側カタログを反映してから公式サイトを昇格します。

## 更新手順（新しいZIPを置くだけ）

1. noteのエクスポートZIPを `D:\JinnProject\imports\` に置く（ファイル名は任意。最も新しいZIPを使います）。
2. プレビュー（Dry Run。公開データは何も変わりません）:

   ```sh
   python archive/tools/note_import.py preview
   ```

   新規・更新（本文ハッシュの変化）・変更なし・エクスポートから消えた記事・公開状態が変わった記事・画像の差分・問題点を報告します。
   詳細ログは `_archive_private/logs/` に残ります。
3. 反映:

   ```sh
   python archive/tools/note_import.py apply
   node docs/tools/generate-index-ja.mjs
   node --test tests/*.mjs
   ```

   `apply` は直前の状態をスナップショットに保存し、公開データと画像を差分更新して、ページ・検索インデックス・分類を再生成します。
4. 差分を確認してブランチにコミットし、PRで `main` に入れると本番に反映されます。

### 公開してよいかの確認（有料・限定記事）

WXRには `status`（publish / draft）しかなく、有料・メンバーシップ限定かどうかは分かりません。そのため `status=publish` の記事も、
次のいずれかで確認できたものだけを公開します。確認できない記事は `quarantine/` に隔離され、公開されません。

- **noteへの照会（既定）**: `https://note.com/api/v3/notes/{id}` を1記事ずつ（0.4秒間隔）確認し、公開中・無料・限定なしのものを `verified_on_note` とします。
  結果は `_archive_private/note_access.json` に保存され、同じZIPのpreviewとapplyでは確認済みの結果を再利用します。別のZIPでは公開状態を確認し直します。応答の形が想定と違う場合は公開せず隔離します。
- **オーナーの判断**: `python archive/tools/note_import.py review approve <id>...`（公開する）／`review hold <id>...`（公開しない）／`review clear <id>...`。
- **一括で公開扱い**: `--assume-public`。有料記事がないと分かっている場合だけ使ってください。`manifest.json` に `assumed_public` と記録されます。

`--no-verify` を付けるとnoteへ照会しません。

### 判断が必要な差分

- **エクスポートから消えた記事**: 自動では削除しません。報告だけ行い、公開を続けます。削除する場合は `--on-missing remove`。
- **公開→下書き・限定などに変わった記事**: `apply` は何も変更せず終了コード2で止まります。`--on-unpublished withdraw`（取り下げる）を指定して再実行します。

### ロールバック

```sh
python archive/tools/note_import.py rollback            # 直前の apply の前に戻す
python archive/tools/note_import.py rollback --snapshot 20261208T020107Z
```

本番に出した後に戻す場合は、既存サイトと同じく該当PRを GitHub の Revert で取り消します。

## 分類とKnowledge Atlasの直し方

- `archive/meta/taxonomy.json` — 13テーマのキーワードと、概念（日本語名・英語名・照合語・所属テーマ）。編集して `python archive/tools/build_site.py` を実行すると全記事を再分類します。
- `archive/meta/overrides.json` — 記事単位の修正（テーマ・概念の追加と除外、関連する論文・楽曲と、その根拠）。
- `archive/meta/classification.json` — 生成結果（確認用。直接は編集しません）。
- `archive/meta/songs.json` — Music Archiveの曲名一覧のスナップショット。

関連はすべて根拠とともに表示します: 本文中のリンク、共有する概念、本文に現れる曲名、論文の題名・キーワードに含まれる概念語、著者による指定。
分類は語の一致に基づく機械的なもので、意味ベクトルは使っていません（外部API・追加費用なし）。ThoughtMapのローカルEmbedding環境で
`data/atlas.json` を取り込めば、意味的な近さを追加できます。

## 設定（`archive/config.json`）

- `canonical`: `"archive"`（既定。このアーカイブを正とする）または `"note"`（note側を正とし、記事ページのcanonicalをnoteのURLに向け、サイトマップから除外）。
- `robots`: 記事を検索エンジンに載せない場合は `"noindex,follow"`。
- `feed_items`、`search.shards`。

## 記事本文の扱い

本文は要約・校正・翻訳・書き換えをしません。許可リスト方式のサニタイズで、スクリプト・イベント属性・`style`・埋め込みを取り除き、
`/assets/...` の画像参照を `/archive/media/...` に変換するだけです。サニタイズ前後で可視テキストが一致することをインポート時に全記事で検証します。
埋め込み（iframe等）は埋め込み元へのリンクに置き換え、件数を報告します。

## テスト

```sh
python -m unittest discover -s archive/tools/tests   # インポーター（合成データ）
node --test tests/*.mjs                              # 生成物の整合性と既存サイトの回帰
```
