# Knowledge Archive 日英版運用

## 日英版の管理

Windowsデスクトップの「Jinn Knowledge Archive 管理」を開き、「原文整理・英訳管理」を選ぶ。通常のZIP取り込みと同じ公開マニフェストを参照する。元ZIPの保管先は `D:\JinnProject\imports\_archive_private\originals\<SHA-256>.zip`。このファイルにはnoteが出力したXML、画像、非公開項目も含まれるためローカルに保管する。派生版の入力は公開マニフェストにある本文に限る。

1. 新しいZIPは既存GUIで公開対象と差分を確認して取り込む。削除・非公開化・原文変更で無効になった派生版は公開生成から外れる。GUIの「原本変更」または「未生成」を確認する。
2. 「初期記事を選択」または対象の行を選び、「差分生成・再開」を押す。生成済みで原文ハッシュが一致した記事はスキップする。「選択を再生成」は明示した記事の編集・確認状態を更新する。中断後は通常の差分生成で検証済みの区間を再利用する。
3. 「機械検証」で区間・数値・用語およびThought MapのEmbeddingによる近傍区間との取り違えを調べる。ログの区間は0から数え、0はタイトル。「原文と比較・個別修正」の位置表示は1から数える。「指摘区間を再翻訳」で別のローカルモデルを試せる。再翻訳にも原文の否定・留保・固有名詞・発話者・引用境界を照合する。
4. 「要旨・論点・訳注」には根拠区間と確認事項を保存できる。事実の疑義は `queries`、訳者の補足は `notes` に記録する。「用語候補・辞典」では本文の定義箇所と対応訳を確認して、Ownerが日英表記・定義・区分を登録できる。共通辞典は次回生成から参照する。
5. 原文との全文比較を終えたら「品質確認済み」、著者が確認した場合に「Owner承認」を記録する。歌詞の日本語整理版は原文の行を保持する。英語行は原文と横並びで確認する。
6. 比較する記事を複数選択し「関係解析」を実行する。Thought Mapに同梱された多言語エンコーダーで候補を抽出し、本文の箇所を根拠として保持する。思想の影響や先後を類似度だけで確定しない。
7. 「静的サイト生成」で日本語原文・整理版・英訳・索引・RSS・Sitemapを生成する。機械検証の指摘は著者の意図に照らして確認する。Gitでは公開用データ、生成コードおよび `docs` の差分を確認する。作業ログ・生成途中のキャッシュは `_archive_private/edition-work` にある。

既存Windows環境では、GUIが `127.0.0.1:11462` のOllamaを使用し、必要時に共有ランタイムを起動する。実行環境を移す場合の設定は `JINN_OLLAMA_EXE`、`JINN_OLLAMA_PORT`、`OLLAMA_MODELS`、`JINN_EMBED_PYTHON`、`JINN_ENCODER`。モデルと共通指示は `archive/content/edition-policy.json`、採用済み用語は `archive/content/edition-glossary.json`、固有名詞の照合は `archive/meta/edition-names.json` に保存する。生成時に利用するモデルはローカルのモデルストアに置く。

### Stagingと本番

検証先は既存Renderサービス `jinn-archive-staging`。公開ディレクトリは `docs`、監視ブランチは `claude/confident-ritchie-ehd1cd`。専用ブランチ上で回帰テストを行い、コミットを監視ブランチへ通常のfast-forward pushで反映する。デプロイがliveになってから三つの版の移動、英語全文検索、比較表示、画像とnoindexヘッダーを確認する。

本番用Analyticsの受信カタログは、Analyticsリポジトリのルートで `python scripts/content-catalog.py --archive-only D:/JinnProject/koseisha-os` を実行して準備する。計測パスは原文が `/archive/articles/{id}/`、整理版が `/archive/articles/{id}/edited/`、英訳が `/archive/en/articles/{id}/`。集計ではこの3パターンから言語・版を識別する。Stagingホストは既存トラッカーの送信対象外。本番昇格の際はOwnerの承認対象とするコミットを固定し、Analyticsの受信カタログを先に更新してから公式サイトの `main`・GitHub Pagesを更新する。
