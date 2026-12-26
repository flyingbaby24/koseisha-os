# Jinn Project — Corporate Entrance Design Phase 1.0

2026-12-26 作成。比較元は `main` の `f9f7a1e5`。このディレクトリは未公開の候補版で、`docs/`（本番）には何も書き込んでいない。**採用・公開にはOwner承認が必要。**

- 候補版の入口: `dist/index.html`（リポジトリのルートを静的サーバで配信して開く。例: `python3 -m http.server 8765` → `http://127.0.0.1:8765/site-redesign/entrance-1/dist/`）
- 比較画面: `review/compare-pc-ja.jpg` `compare-pc-en.jpg` `compare-sp-ja.jpg` `compare-pc-fullpage.jpg` `compare-sp-fullpage.jpg`
- スクロール動画: `review/scroll-{a,b,c}-pc.mp4` `scroll-{a,c}-sp.mp4`
- 実測値: `review/metrics.json`（再計測は `tools/measure.mjs`）

## 1. 事前調査の結果

| 項目 | 確認できたこと |
| --- | --- |
| 現行トップ | `docs/index.html`（英語）と `docs/index-ja.html`（日本語）。GitHub Pages（`main` の `/docs`、`docs/CNAME` = `www.jinn-project.com`） |
| 生成方法 | 手書きではなく生成物。`docs/tools/generate-index-ja.mjs` が掲載台帳 `site-redesign/activity/catalog.json` を `site-redesign/activity/render.mjs` に通し、**毎回 `index.html` と `index-ja.html` を書き直す**。同じスクリプトが `sitemap.xml`、研究資料一覧、各ページの共通ナビも更新する |
| 上書きの経路 | Knowledge Archive の更新手順（`archive/tools/build_site.py` の冒頭コメント）が上記スクリプトの実行を含む。Site CI も再生成して `git diff --exit-code -- docs archive` を要求する。つまり**トップを手で差し替えると、次の個別サービス更新で元に戻り、CIも落ちる**。これが「個別更新でトップが上書きされる」構造の正体 |
| 過去のトップ | 取得した履歴（548コミット、`index.html` は2026-06-23まで）で全面改稿は2回。`25d22a67`（2026-10-02、Ink & Signal への再設計。旧版は5枚の自動カルーセル）と `7786baf9`（2026-12-03、活動案内＋相関図＋掲載台帳）。`index.html` 自体を削除したコミットは見つからなかった。10月の監査は `site-redesign/AUDIT.md`、12月の記録は `site-redesign/activity/README.md` |
| 掲載内容 | 台帳に18件・6領域・関係9本。直接アクセス先は Jinn Rights、Music Archive、Infinite Archive、論文・研究記録、ゲーム、公開アプリ、公式ストア、ThoughtMap |
| 他ページからの導線 | `docs/` 内の他ページがトップへ張るアンカーは `#top #projects #research #about #contact #publications #culture #node-publications`。3案とも全て保持 |
| 資産 | `docs/assets/img/`（印、各作品の画面、MVサムネイル6点、インソール）、自前ホストの書体3種、`docs/assets/music-stats.json`、Embedding体験ガイドの `works.json`（2,999作品のThoughtMap座標）、公開音楽目録（1,611曲・28ジャンル） |
| 端末別表示 | 現行ページを同条件で実測（下表の「現行」）。スマートフォンで19.5画面分の長さ |

### 未確認事項

- **KAPH・各Manager**: GitHub上の3リポジトリ（koseisha-os、Jinn-Portfolio、jinn-unified-operations）に記述なし。ローカル環境側での確認が必要（Owner指示により後日）。
- **Render**: `koseisha-os.onrender.com` と `sot-web.onrender.com` への参照はあるが、`render.yaml` 等の配備定義はリポジトリにない。トップページ自体はGitHub Pages配信で、Render配備とファイルを共有している形跡は見つからなかった。Render側の設定は未確認。
- **アクセス解析**: `docs/assets/jinn-events.js`（Jinn Analytics）の存在と送信条件は確認したが、集計データと閲覧導線の実績は見ていない。導線の優先順位は現行ページの「直接アクセス」を踏襲した。
- **実機・支援技術**: 計測はヘッドレスChromiumのみ。実機スマートフォン、Safari/Firefox、スクリーンリーダーでは未検証。
- **音源・映像本体・3Dモデル**: 候補版では使っていない（R2上の本体はこのブランチから参照していない）。使った実素材は画像、公開目録の集計、ThoughtMap座標。

## 2. 3案の設計意図と情報設計

事業内容の文言・状態・リンク・関係の根拠は、すべて掲載台帳と現行ページから機械的に取り込んでいる（`src/shared.mjs`）。新しく書いたのは操作ラベルと場面の説明文だけ。構造化データ・title・descriptionは現行ページの出力をそのまま再利用。

### A案 Immersive Art（`dist/a/`）

- **意図**: 墨の粒子ひとつの場が、スクロールに合わせてJinn Projectの実物へ組み替わる。印（天使の印）→ ThoughtMapの2,999作品の座標 →「国創」の水墨風景 → 音楽目録のジャンル別録音数（放射状）→ 16のユースケースを刻んだ印 → JinnSP画面の輪郭 → インソールの輪郭。
- **情報設計**: 6領域＝6場面。各場面の左に、その領域のプロジェクト全件（状態・説明・リンク）。ヘッダーの「索引」を開くと全18件へ2操作で到達。右端に場面ナビ。
- **素材の使い方**: 粒子の位置は実画像の画素、目録の件数、座標データから決めている。汎用の装飾粒子ではない。

### B案 Digital Research Institute（`dist/b/`）

- **意図**: 紙の目録。明るい紙色、明朝系の見出し、罫線、朱の一色。動きは関係線の描画だけ。
- **情報設計**: 冒頭に実数6つ（18件／6領域／関係9本／63,891件／1,611録音／16ユースケース）と直接アクセス。01 関係図（縦の円弧図＋根拠つきの関係一覧）、02 目録（領域で絞り込み、通し番号つき）、03 音と映像（統計・ジャンル別件数・収蔵作品・Rightsの16ガイド）、04 法人、05 記録、06 連絡先。

### C案 Living Knowledge Universe（`dist/c/`）

- **意図**: ThoughtMapの座標（2,999作品）を背景の星屑にし、その上に18件を6領域の星座として置く。公開資料で確認できる関係だけを明るい線で結ぶ。
- **情報設計**: 最初の画面で完結。左に索引（全件ボタン）、中央に星図、右に選んだ項目の概要・リンク・つながりの根拠。下に通常の一覧・統計・法人・記録・連絡先。スマートフォンでは星図→概要→一覧の縦並びで、領域名をタップするとその星に名前が出る。

### 共通

日英（`index.html` / `index-ja.html`）、PC・スマートフォン、外部ライブラリなし・外部サービスなし、音声要素なし、書体は既存の自前ホスト。ヘッダーに「動きあり／なし」の切替（端末の「視差効果を減らす」設定を初期値に採用、選択はブラウザに保存）。スクリプトが動かなくても本文とリンクは全て読める。

## 3. 比較

### 実測（`review/metrics.json`）

条件: ヘッドレスChromium、CPU描画・2コアの検証環境。読み込み系は回線を1.6Mbps・往復150msに制限。スマートフォンは390×844・DPR2・CPU4倍低速化。**絶対値は実機と異なるので、案どうしの相対比較として読むこと。** 描画負荷は実行ごとに数ポイント揺れる（A・Cのスマートフォンで29〜42%の幅を観測）。

| PC 1440×900 | 現行 | A | B | C |
| --- | --- | --- | --- | --- |
| 初回描画 FCP / LCP (ms) | 1184 / 1184 | 744 / 744 | 820 / 820 | 764 / 764 |
| load (ms) | 1558 | 1939 | 1147 | 1948 |
| リクエスト数 / 転送量 (kB、gzip換算) | 13 / 252 (162) | 16 / 333 (257) | 9 / 181 (126) | 15 / 342 (260) |
| レイアウトのずれ CLS | 0.002 | 0.045 | 0.002 | 0.002 |
| ページの長さ（画面数） | 12.5 | 9.5 | 8.3 | 4.1 |
| 静止時のメインスレッド使用率 | 1.2% | 15.1% | 1.0% | 11.6% |
| スクロール中の使用率 / 33ms超フレーム | 3.0% / 0 | 15.4% / 0 | 2.4% / 0 | 11.7% / 0 |
| 動きなし設定での使用率 | 0% | 0% | 0% | 0% |
| 主リンクが最初の画面にある件数（18件中） | 6 | 5 | 5 | 5 |
| 主リンクまでの距離 中央値 / 最大（画面数） | 3.2 / 6.6 | 2.3 / 7.3 | 2.5 / 5.2 | 1.4 / 2.0 |

| スマートフォン 390×844 | 現行 | A | B | C |
| --- | --- | --- | --- | --- |
| FCP / LCP (ms) | 1320 / 1464 | 824 / 824 | 932 / 932 | 808 / 808 |
| load (ms) | 1693 | 2021 | 1256 | 1178 |
| ページの長さ（画面数） | 19.5 | 12.8 | 13.6 | 6.0 |
| 静止時のメインスレッド使用率 | 3.4% | 29.3% | 2.8% | 31.5% |
| スクロール中の使用率 / 33ms超フレーム | 9.4% / 0 | 31.5% / 0 | 9.1% / 0 | 32.1% / 0 |
| 主リンクが最初の画面にある件数 | 1 | 0 | 4 | 4 |
| 主リンクまでの距離 中央値 / 最大（画面数） | 5.5 / 10.2 | 3.0 / 9.7 | 4.6 / 8.5 | 1.8 / 2.9 |

操作数（任意のプロジェクトの公開先まで）: A＝「索引」を開いて選ぶ2操作（スクロール不要）。B＝直接アクセスの8件は1操作、それ以外はスクロールして1操作。C（PC）＝索引か星を選び、概要のボタンを押す2操作（スクロール不要）。C（スマートフォン）＝星をタップして概要のボタン、または下の一覧まで最大2.9画面。

可読性・アクセシビリティの自動点検（自作の点検で、axe/Lighthouseではない。3案・両端末とも同じ結果）: h1は1つ、見出しの飛びなし、alt欠落0、名前のない操作要素0、24px未満のタップ対象0（現行は6）、コントラスト基準未満の文字0（最小比 A 7.0 / B 5.9 / C 7.7、現行 7.0）、最小文字 12px（現行 12.6px）、横スクロールなし、audio/video要素0、外部オリジンへの通信0、コンソールエラー0。点検は背景をCSSの色で判定しており、**Aのスマートフォンで本文の背後を通る粒子は判定に入っていない**（本文が重なる間は粒子を16%まで薄くする処理を入れてある）。

既存サイトへの影響（実施済み）:

- 変更は `site-redesign/entrance-1/` の追加だけ。`docs/` `archive/` に差分なし。
- `node docs/tools/generate-index-ja.mjs` を実行しても `docs` `archive` に差分なし。
- 既存の回帰テスト `node --test tests/*.mjs` は73件すべて合格。
- `build.mjs --production` は出力先が `docs/` 配下だと停止する。

保守性: 依存パッケージ0。ソースは1,344行（3案分のテンプレート・CSS・JS・ビルド・計測）。台帳を更新して `node site-redesign/entrance-1/build.mjs` を実行すれば3案とも追従する。スクリプトはA 約130行、C 約180行、B 約40行。

### 主観評価（制作者の見立て。実測ではない）

| 観点 | A | B | C |
| --- | --- | --- | --- |
| 視覚的独自性 | 最も強い。実素材が形になる瞬間が見せ場 | 控えめ。品位と信頼感で勝負 | 強い。ThoughtMapの思想がそのまま入口になる |
| 事業内容の理解しやすさ | 場面を追えば分かるが、全体像は索引頼み | 最も分かりやすい。数字と目録で一望できる | 全体像は一目で分かる。個々の説明は選択が必要 |
| 可読性 | PCは良好。スマートフォンは粒子と本文が近い | 最も良い | 良好。星図上の名前は重なる瞬間がある |
| 保守性 | 場面と素材の対応を人が決める必要がある | 最も楽 | 項目が増えると星図の配置調整が要る |

総合すると、軽さと分かりやすさはB、短さと探索性はC、作品性はA。スクロール量の要件（過剰なスクロールを強制しない）に最も合うのはC、描画負荷の要件に最も合うのはB。Aは最長・最重で、採るなら場面数を減らす調整を勧める。

## 4. 正式導入手順（Owner承認後に実施。現時点では未実施）

1. 採用案を決める（以下 `X` = `a` / `b` / `c`）。`main` に保全タグを打つ: `git tag entrance-pre-adoption <mainの現HEAD>`。
2. 作業ブランチで本番用を出力: `node site-redesign/entrance-1/build.mjs --production X /tmp/entrance-out`。出力は `index.html` `index-ja.html` `X.css` `X.js` とデータJSON。canonical・hreflang・OGP・Jinn Analyticsタグ入り、`noindex` なし。
3. **トップの生成元を切り替える**（これをしないと次の更新で上書きされる）: `docs/tools/generate-index-ja.mjs` の冒頭で `render(catalog, locale)` を `docs/index.html` `docs/index-ja.html` に書いている3行を外す。サイトマップ、研究資料一覧、共通ナビの処理は残す。
4. 出力を `docs/` に置く。既存ファイルは削除しない（`docs/assets/site.css` `site.js` は残す）。
5. `tests/jinn-top-site.test.mjs` の「生成物と一致」「スタイルシートは1つ」などトップ固有の検査を、新しい生成元（このディレクトリのビルド結果との一致）に合わせて更新する。アンカー検査・リンク検査・構造化データ検査はそのまま通ることを確認する。
6. `python archive/tools/build_site.py` → `node docs/tools/generate-index-ja.mjs` → `git status --porcelain -- docs archive` が空、`node --test tests/*.mjs` が全件合格であること。
7. PRを作成し、Site CIの合格とOwnerのレビュー承認を得てから `main` にマージ（GitHub Pagesが配信）。Renderの再配備は不要で、行わない。
8. 公開後、`https://www.jinn-project.com/` と `/index-ja.html`、8つのアンカー、直接アクセス先、`sitemap.xml` を確認。jinn-unified-operations の次回監視が `ok` であること。

## 5. 復元手順

- 導入はトップ関連ファイルだけの1つのマージにまとめる。戻すときは `git revert -m 1 <マージコミット>` をPRで出し、Owner承認後にマージ。Pagesが旧トップを再配信する。
- 履歴を書き換えない（force pushしない）。タグ `entrance-pre-adoption` から `docs/index.html` `docs/index-ja.html` `docs/tools/generate-index-ja.mjs` `tests/jinn-top-site.test.mjs` を取り出して比較・復元もできる。
- 個別サービス（Knowledge Archive、Music Archive、ThoughtMap、Jinn Rights、Research Access）、URL、検索索引、Embedding、権利証跡には触れないため、巻き戻し対象に含めない。
- この候補版自体を捨てる場合は、ブランチ `design/entrance-phase-1` を削除するだけでよい（`main` に痕跡は残らない）。

## 6. 今後の改修でトップページを保護する運用仕様（案）

1. **独立した管理対象にする**: トップの生成元をこのディレクトリのビルドに一本化し、他の生成スクリプトは `docs/index.html` `docs/index-ja.html` とその専用CSS/JS/データを書かない。
2. **台帳で固定する**: 保護対象ファイルの一覧とSHA-256を `docs/entrance.manifest.json` に記録する。
3. **CIで検知する**: Site CIに「全生成スクリプト実行後も台帳のハッシュが変わらない」検査と、「保護対象を変更するPRは台帳の更新と承認記録を含む」検査を加える。個別サービスの更新がトップを書き換えたら、その場で失敗する。
4. **Owner承認を必須にする**: `CODEOWNERS` で保護対象のパスをOwnerに割り当て、`main` のブランチ保護で「コードオーナーのレビュー必須」を有効にする（リポジトリ設定の変更はOwnerが行う）。
5. **掲載内容の追従は自動上書きにしない**: `catalog.json` が変わってトップの内容が古くなった場合、CIは「再ビルドが必要」と知らせるだけにし、再ビルドと反映はOwner承認つきのPRで行う。即時反映より保護を優先する取り決め。
6. **監視に加える**: jinn-unified-operations の公開監視に、トップ2ファイルの期待ハッシュを検知専用で追加する（自動修復はしない）。
7. **ローカルツール（KAPH・各Manager・自動配備）**: 保護対象パスを読み取り専用として扱う。実際に書き込み経路があるかは未確認で、ローカル環境での検証項目として残す。

## 7. 構成

```
build.mjs            3案を dist/ に出力（--production で1案を本番用に出力）
src/shared.mjs       台帳の読み込みと共通部品        src/base.css  共通の土台
src/{a,b,c}.mjs      各案のページ構造               src/{a,b,c}.{css,js}
data/points.json     ThoughtMap座標（works.json から導出）  data/genres.json  ジャンル別録音数
tools/derive-data.mjs  上記データの導出              tools/measure.mjs  計測
dist/                ビルド済みの候補版（noindex）    review/  比較画面・動画・実測値
```
