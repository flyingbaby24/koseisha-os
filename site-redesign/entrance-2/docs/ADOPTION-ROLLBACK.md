# 正式導入・復元手順（Phase 2.0）

**この手順は未実施。Ownerの承認が出るまで実行しない。** 実行主体はローカル環境（Codex）を想定し、詳細な検証項目は `CODEX-HANDOVER.md` にある。

## 導入前の条件

1. Ownerが候補版と検証報告書を確認し、正式導入を承認していること。
2. 追加関係2件の理由文と、新規の操作ラベルの文言が確定していること。
3. KAPH・各Manager・自動配備が、保護対象のファイルへ書き込まないことをローカルで確認済みであること。

## 導入手順

1. `main` の現在位置に保全タグを打つ：`git tag entrance-pre-phase2 <mainのHEAD>`。
2. 作業ブランチを切る。以降の変更は1つのPRにまとめる。
3. 追加関係2件を `site-redesign/activity/catalog.json` の `related` に移し、`data/relations-approved.json` の `relations` を空にする。現行の生成物（旧トップの関係図）も変わるため、この時点では `docs/` の再生成結果を確認だけして、次の手順でトップを置き換える。
4. 本番用ビルドを出力する：`node site-redesign/entrance-2/build.mjs --production /tmp/entrance-out`。
5. 出力を `docs/` に置く：`index.html` `index-ja.html` `projects/` `project-map/` `assets/entrance/`。既存ファイルは削除しない。
6. 恒久対策を入れる：
   - `integration/entrance-guard.mjs` を `docs/tools/entrance-guard.mjs` として配置。
   - `integration/generate-index-ja.patch` を適用（トップを書かない／保護対象に共通シェルを差し込まない／改変を検知したら停止）。
   - `node site-redesign/entrance-2/integration/make-manifest.mjs /tmp/entrance-out "<承認者>" > docs/entrance.manifest.json`。
7. 既存テストを更新する（`integration/rehearsal-failing-tests.txt` の21件）。トップの内容を前提にした検査は、内容が移った先（主に `/projects/`）を見るように書き換える。
8. Site CI に `node docs/tools/entrance-guard.mjs` の実行と、`site-redesign/entrance-2/**` の変更検知を加える。`CODEOWNERS` で保護対象をOwnerに割り当てる。
9. 確認：`python archive/tools/build_site.py` → `node docs/tools/generate-index-ja.mjs` → `node docs/tools/entrance-guard.mjs` → `git status --porcelain -- docs archive` が意図した差分のみ → `node --test tests/*.mjs` 全件合格 → `node site-redesign/entrance-2/tools/verify.mjs`。
10. PRを作成し、Site CIの合格とOwnerのレビュー承認を得てからマージする。GitHub Pagesが配信する。Renderの再配備は不要で、行わない。
11. 公開後の確認：3ページ×日英、8つの既存アンカー、直接アクセス先、`sitemap.xml` の4つの新URL、jinn-unified-operations の次回監視。

## 段階導入（任意）

トップを現行のままにして、`/projects/` と `/project-map/` だけを先に公開できる。この場合も手順6の恒久対策（保護対象への共通シェル差し込みの除外）は必要。共通ナビゲーションの「エントランス」は現行トップへ向く。

## 復元手順

- 導入を1つのマージにまとめておき、`git revert -m 1 <マージコミット>` をPRで出してOwner承認後にマージする。旧トップが再配信され、新しい2ディレクトリは消える。
- 履歴は書き換えない（force pushしない）。タグ `entrance-pre-phase2` と比較して、`docs/index.html` `docs/index-ja.html` `docs/tools/generate-index-ja.mjs` `tests/` が導入前と一致することを確認する。
- 台帳に移した追加関係2件も同じrevertで元に戻る。
- 個別サービス（Knowledge Archive、Music Archive、ThoughtMap、Jinn Rights、Research Access）、既存URL、検索索引、Embedding、権利証跡には触れないため、巻き戻しの対象に含めない。
- 候補版だけを捨てる場合は、ブランチ `design/entrance-phase-1` から `site-redesign/entrance-2/` を除くか、ブランチごと削除する。`main` に痕跡は残らない。

## 変更承認と回帰検証の運用（導入後）

| 何を変えるか | 手順 | 承認 |
| --- | --- | --- |
| 台帳の内容（名前・状態・説明・リンク・関係） | `catalog.json` を編集 → `build.mjs --production` → `docs/` へ反映 → 保護台帳を作り直す | Owner（保護台帳の更新を含むPR） |
| 3ページの見た目・構造 | `site-redesign/entrance-2/src/` を編集 → 同上 | Owner |
| 個別サービスの更新 | 従来どおり。保護対象は書き換えられず、書き換えようとすると生成が停止する | 従来どおり |

台帳が変わって3ページが古くなった場合、CIは「再ビルドが必要」と知らせるだけにし、自動では書き換えない。
