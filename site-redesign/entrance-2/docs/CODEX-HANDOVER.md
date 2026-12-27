# ローカルCodex向け指示書：Phase 2.0 の保全検証と正式統合の準備

この文書は、ローカル開発環境（Windows）で作業するCodexへの引き継ぎです。クラウド側の作業では、KAPH・各Manager・Renderの設定を参照できませんでした。ここに書かれた未確認事項をローカルで調べ、結果をOwnerに報告してください。

## 0. 守ること

- **Ownerの明示的な承認があるまで、次を行わない**：本番変更、`main` へのマージ、Render再配備、既存公開ページ（`docs/` 以下）の上書き・削除、外部契約・課金。
- 現時点で承認されているのは、共存構成の設計・候補実装・検証まで。この文書の「作業A」「作業B」は調査と検証のみで、公開物を変更しない。「作業C」はOwnerの承認が出てから行う。
- このリポジトリは公開されている。**認証情報、トークン、APIキー、ローカルのフルパス、非公開リポジトリのソース、未公開の素材をコミットしない。** 調査結果に内部情報が含まれる場合は、リポジトリではなくOwnerへ直接報告する。
- 既存の Knowledge Archive、Music Archive、ThoughtMap、Jinn Rights、Research Access、既存URL、検索索引、Embedding、権利証跡を変更しない。
- 事業内容・実績・関係を推測で補わない。根拠のないものは「未確認」と書く。

## 1. 現在の状態

- ブランチ：`design/entrance-phase-1`（`main` は `f9f7a1e5` のまま。マージしていない）
- Phase 2.0 候補：`site-redesign/entrance-2/`（説明は `README.md`、検証結果は `docs/VERIFICATION.md`）
- Phase 1.0 の候補（保全）：`site-redesign/entrance-1/`。C案第2版の固定コピーは `dist/c-v2/` `src/c-v2/`、ハッシュは `review/c-v2.fixed.json`
- Phase 2.0 候補のビルド済みファイルのハッシュ：`site-redesign/entrance-2/review/phase2.fixed.json`

## 2. 作業A：保全検証（公開物を変更しない）

リポジトリのルートで実行し、結果をそのまま報告する。

```
git fetch origin
git status --porcelain                      # 空であること
git diff --stat origin/main...origin/design/entrance-phase-1 -- docs archive   # 空であること（既存公開物に差分なし）
node --test tests/*.mjs                     # 73件合格
node docs/tools/generate-index-ja.mjs && git status --porcelain -- docs archive   # 空であること
node site-redesign/entrance-2/build.mjs     # dist/ を再生成
git status --porcelain -- site-redesign/entrance-2/dist   # 空であること（再現性）
node site-redesign/entrance-2/tools/verify.mjs            # 45項目合格
```

固定コピーの照合（C案第2版と Phase 2.0 候補）：

```
node -e "const fs=require('fs'),c=require('crypto');for(const [m,root] of [['site-redesign/entrance-1/review/c-v2.fixed.json','site-redesign/entrance-1/'],['site-redesign/entrance-2/review/phase2.fixed.json','site-redesign/entrance-2/']]){const j=JSON.parse(fs.readFileSync(m));let bad=0;for(const [f,h] of Object.entries(j.sha256))if(c.createHash('sha256').update(fs.readFileSync(root+f)).digest('hex')!==h){bad++;console.log('DIFF',f)}console.log(m,bad?bad+' differ':'all match')}"
```

Windowsで改行コードが変換されるとハッシュが一致しない。`git config core.autocrlf` が `false` または `input` であることを先に確認する。

ブラウザを使う検証（Playwrightが入っている場合）：

```
python -m http.server 8766        # リポジトリのルートで、別の端末で起動しておく
node site-redesign/entrance-2/tools/interaction.mjs http://127.0.0.1:8766
node site-redesign/entrance-2/tools/measure.mjs http://127.0.0.1:8766
```

実機での確認（クラウド側では未実施）：実機のスマートフォン・タブレット、Safari・Firefox、スクリーンリーダー（NVDAなど）で、3ページの表示、共通ナビゲーション、Mapのキーボード操作と読み上げ、Entranceのスクロール時の滑らかさを確認する。

## 3. 作業B：ローカルでしか分からないことの調査（公開物を変更しない）

次の問いに、根拠（設定ファイル名や処理名。内部パスや秘密情報は書かない）とともに答える。

### KAPH・各Manager

1. KAPHと各Managerのうち、`docs/` 以下にファイルを書き込む・削除する・同期するものはどれか。対象のパスの範囲は何か。
2. それらは `docs/index.html` `docs/index-ja.html` を書き換えることがあるか。`docs/projects/` `docs/project-map/` `docs/assets/entrance/` という新しいパスを「未知のファイル」として削除・上書きする処理があるか。
3. `docs/tools/generate-index-ja.mjs` を呼び出す処理はどれか。クラウド側で確認できた呼び出し元は、`archive/tools/manage_import.py`（Knowledge Archiveの取り込み）、`archive/tools/build_site.py` の手順、Site CI の3つ。これ以外にあるか。
4. 自動コミット・自動push・自動マージを行う処理があるか。`main` へ直接pushするものはどれか。
5. `site-redesign/activity/catalog.json` を書き換える処理があるか。

### 自動配備・Render

6. `www.jinn-project.com` の配信元は GitHub Pages（`main` の `/docs`）で合っているか。Render が `docs/` の内容を配信・複製している箇所はあるか。
7. Render上のサービス（`koseisha-os.onrender.com`、`sot-web.onrender.com` など）は、このリポジトリのどのパスの変更で再配備されるか。`docs/` や `site-redesign/` の変更で再配備が起きるか。
8. 配備時にトップページへリダイレクトやリライトをかけている設定はあるか。

### 関係線（保留中の候補）

9. ThoughtMap は音楽・映像をデータとして収録しているか、紹介しているだけか。
10. Jinn Rights と、Music Archive・Infinite Archive・Knowledge Archive の各作品の間に、権利証跡や登録の対応があるか。あるなら、公開してよい根拠（公開ページ）はどこか。
11. 研究資料「Fatigue Failure Characteristics of Monolithic Carbon TPU Insoles…」は、ゼロフラットインソールと同じ製品についての資料か。

### アクセス解析

12. 現行トップの閲覧導線の実績（直接アクセス先の利用割合、端末別の割合）。共存構成の優先順位の裏づけに使う。

報告は「確認できたこと／確認できなかったこと／Ownerの判断が必要なこと」に分ける。

## 4. 作業C：正式統合（Ownerの承認が出てから）

手順は `ADOPTION-ROLLBACK.md`。クラウド側では、`main` の隔離コピーで一度リハーサルを行い、次を確認している（反映はしていない）。

- `integration/generate-index-ja.patch` と `integration/entrance-guard.mjs` を入れると、`generate-index-ja.mjs` と `archive/tools/build_site.py` を実行しても保護対象は変化しない。改変があれば生成は開始前に停止する。
- `generate-index-ja.mjs` は、下位ディレクトリの全ページに共通ナビ（`company-links`）と解析タグを差し込む。保護対象の `/projects/` と `/project-map/` は、パッチでこの処理から除外している。除外しても、サイトマップには4つの新URLが入る。
- 既存テスト73件のうち21件が失敗する。一覧は `integration/rehearsal-failing-tests.txt`。

21件の書き換え方針：

| 種類 | 例 | 対応 |
| --- | --- | --- |
| トップが生成物と一致することの検査 | `the bilingual landing pages match their generated output` | 比較対象を `site-redesign/entrance-2/build.mjs --production` の出力に替える |
| トップに特定の内容があることの検査 | Rightsの16ガイド、開発ログ、各プロジェクトの説明とリンク | 内容が移った `/projects/` を見るように替える。トップには直接アクセスと領域別のプロジェクト名が残る |
| トップの構造の検査 | `class="skip-link"`、ランドマーク、スタイルシートの数 | 新しい構造（`class="skip"`、ページごとの専用CSS）に合わせる |
| トップからの導線の検査 | `docs/index.html links to the archive` など | 目録経由になったものは `/projects/` で検査する。トップから直接張るべきリンクがあれば、Ownerの判断を得て直接アクセスに加える（台帳の `destinations`） |

書き換え後は、検査の意図（既存URLと導線が保たれていること）が弱まっていないことを、1件ずつ説明できるようにする。

パッチは `main` の `f9f7a1e5` に対して作成した。`main` が進んでいる場合は、`git apply --check` で確認し、当たらなければ意図（トップを書かない・保護対象を共通シェルから除外する・改変を検知して停止する）に沿って手で反映する。

## 5. 判断をOwnerに戻す場面

- 作業Bで、保護対象に書き込む処理が見つかった場合（どちらを直すかはOwnerが決める）。
- 既存テストの書き換えで、検査の意図を保てないものがある場合。
- 追加関係の候補に、公開できる根拠が見つかった場合（台帳への追加はOwner承認の対象）。
- 実機検証で、表示崩れや操作不能が見つかった場合。
