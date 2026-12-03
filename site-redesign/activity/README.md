# Jinn Project 公式サイトの掲載台帳とリリース記録

2026年12月3日確認。比較元は `dd20992`、確認用ブランチは `redesign/activity-atlas`。公開範囲は既存の GitHub Pages の `docs/`。本番反映はレビュー後に行う。

## 変更内容

- トップを合同会社Jinn Projectの活動案内として日英で再構成した。6つの活動領域から作品と事業を選び、Jinn Rights、音楽、映像、論文、ゲーム、アプリ、ストアへ直接進める。Thought / Body / Material / System は法人の理念として紹介する。
- 相関図は掲載台帳から項目と詳細を生成する。プロジェクトを選ぶと、状態、説明、利用できるリンクと、公開資料に基づく接続理由が表示される。新しい項目は行または段を増やす。固定座標の編集は不要。
- 音楽文化アーカイブを独立して紹介し、音楽の公開目録と歌詞索引から録音数、歌詞収録曲数、基本ジャンル数、サブジャンル数を取得する。映像美術館では収蔵作品を抜粋し、作品一覧にも移動できる。
- 正式な権利事業の案内、論文と公開研究、公開アプリ、内部制作実験を掲載した。開発ログは公式サイトの掲載更新と個別の開発記事に接続する。
- 情報ページに共通の法人ナビを追加した。各作品の固有ナビと全画面アプリの操作領域は維持した。モバイルメニュー、フォーカス、言語切替、フラグメント、メタデータ、サイトマップを検証した。
- Mandalizmの日本語紹介と特定商取引法に基づく表記の英語参考訳を追加した。JinnSPの再生・携帯画面を撮り直し、欠けていたマスコットの参照とオフラインキャッシュを修正した。こどもアトラスの携帯ヘッダーとトップ用サムネイルも調整した。

## 掲載対象

| 活動領域 | 公式サイトで確認できる活動 | 公開状況 |
| --- | --- | --- |
| Research & Cognition | ThoughtMap、兵法三十六計アトラス、こどもアトラス、論文・研究記録、The Kōseisha OS | 公開デモ・アプリ・研究資料。論文はORCIDと公開記録に接続 |
| Games & Simulation | Source of Thought、Source of Thought Tactics、国創、Mandalizm | SoTとMandalizmはプレイ可能。SoTTと国創は公開アルファ |
| Art & Culture | Music Archive、Infinite Archive | 音楽図書館と映像美術館を公開 |
| Rights & Infrastructure | Jinn Rights | 事業紹介を公開。許諾基盤は研究開発・実証段階 |
| Technology & Tools | JinnSP、AIキャラクター実況実験 | プレーヤーは公開。実況の内部制作基盤は実験記録・映像を紹介 |
| Body & Material | Jinn Sole Zero Flat Insole、Grounding Sole | Zero Flatは検査時点で販売中。Grounding Soleは研究開発中で製品未公開 |

音楽の確認値は録音1,432件、歌詞収録1,008件、基本ジャンル28種、サブジャンル69種。映像側の公開ライブラリでは12作品を確認した。公開先のある作品集合を単位として数え、個々の録音や映像はコレクション側で管理する。[録音目録](https://portfolio.jinn-project.com/music/catalog.json) · [歌詞索引](https://portfolio.jinn-project.com/music/lyrics/manifest.json) · [映像ライブラリ](https://portfolio.jinn-project.com/ja/library/)

## 更新方法

1. [catalog.json](catalog.json) の `projects` に1件追加する。IDは永続的に維持する。`name`、`description`、`action`、`url`、補助リンクのラベルは日英両方を用意する。外部向けの案内先を持たない開発案件は `url: null` として掲載できる。
2. `area`、`status`、`thumbnail`、`listed` を指定する。`publishedAt` は公表を裏付けられる日、`updatedAt` は確認できた公開情報の更新日、`checkedAt` は証拠を調べた日。公表日・更新日を確認できない場合は `null` とする。`sources` には公開数値の取得元を入れる。更新ログに載せる場合は `update` に説明と出典を設定する。
3. 関係が公開資料で確認できる場合だけ、`related` に相手ID、日英の理由、根拠URLを片側から登録する。両方向の関連表示を自動生成する。主要導線と表紙に載せる項目は `destinations`、`plates` で選べる。
4. 下記を実行し、生成差分をコミットする。新規登録時の一覧、フィルター、相関図、関連項目、件数、日英HTML、JSON-LDはここで更新される。サイトマップは実際の公開HTMLとcanonical・hreflangから生成される。

```sh
node docs/tools/generate-index-ja.mjs
node --test tests/*.mjs
```

`listed: false` のレコードは公開HTMLや関連図に出力されない。このGitHubリポジトリ自体は公開されているため、台帳にも公開承認済みの文言・URLだけを記載する。個人情報、内部パス、非公開の資産・エンドポイントは登録しない。

### 数値の更新

音楽の初期表示には取得日時付きの小さな集計JSONを使用する。取得から24時間経過すると、該当セクションに近づいた時点でブラウザーが公開JSONを再集計する。ネットワーク障害時は確認日付きの前回値を保持する。配信する初期値も更新する場合は以下を実行する。

```sh
node docs/tools/refresh-music.mjs
```

Zero Flatの価格・サイズ・販売可否は公式ストアのAPIを参照する。APIがプレビューのオリジンに読み取りを許可しない場合はストアへの導線を表示する。全機能は既存の静的配信と公開データで動作し、新たな月額サービスは使用しない。

## 検証・確認事項

[検証結果と改修前後の画面](review/README.md)に、リンク検査、画面幅、既存操作、アクセシビリティと性能の測定結果を掲載した。

- Video Editor、Lyrics Motion Studio、Dance Motion Studioは公開配布・公開紹介の根拠を確認できず、今回の掲載を保留した。ローカルAIとキャラクターの紹介範囲はSoTTの公開実験記録までとした。
- ThoughtMapの「64,000+」は現行の集計日と取得元を特定できず、トップの件数表示から外した。SoTの戦闘画面は公開Web版の既存キャプチャに基づく。最新ビルドと全画面が一致することまでは確認できていない。
- こどもアトラス・JinnSPの既存アプリ内部は各アプリの言語仕様に従う。公式の案内を日英で用意した。支援決済と実際の許諾契約は実行していない。
- 外部サイトの可用性は時間とともに変わる。Zenodoでは一時的なタイムアウトも観測した。公開前の価格・在庫はストアで再確認できる。

## 公開とロールバック

本番昇格は、プレビュー確認後に専用ブランチのPRを `main` にマージして行う。マージ前に取り下げる場合はPRを閉じる。本番反映後に戻す場合は、GitHubの **Revert** でこのPRの取り消しPRを作り、差分とCIを確認してマージする。スカッシュマージの場合は、そのコミットだけを `git revert <squash-commit>` したPRでも戻せる。公開ブランチの履歴を巻き戻す操作は不要。反映後は `/`、`/index-ja.html`、旧フラグメント `#p-rights` と主要導線を確認する。
