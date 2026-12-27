---
name: entrance-protection
description: 企業サイトの3ページ、掲載台帳、共通ナビ、更新・配備処理を変更または検証するときに使用する。
---

1. 変更前の確認には git status と node docs/tools/entrance-guard.mjs を使う。別処理の差分、リンク、不足、ロック、競合があれば公開処理を止める。共有元や固定候補で作業しない。
2. 内容は site-redesign/activity/catalog.json と publications.json、描画用データは site-redesign/corporate/data を使う。候補限定の2関係は entrance-2/data/relations-approved.json を参照する。出典・両言語・公開範囲を確認する。曲数はMAMが docs/assets/music-stats.json に投影する。記事・翻訳はKAPHの検証済み経路に限定する。
3. 構造変更は site-redesign/corporate/src と build.mjs の独立差分で提示する。旧トップ生成、ナビや計測の一括注入、旧同期ツールの転用は禁止。データ変更にテンプレート変更を混在させない。
4. 保護対象を変える場合は node site-redesign/corporate/build.mjs <新規の外部ステージ> で作り、node docs/tools/entrance-guard.mjs --proposal でハッシュ案を別途出す。自動採用しない。基準と差分、日英6ページ、3画面、復元結果を照合し、隔離PRでのみ出力14点と台帳を一緒に更新する。
5. 生成前後の検査、node --test tests/*.mjs、固定候補の照合とCIを通し、KAPH の固定値変更と同期基準は別の承認で再検査する。Owner承認を記事・楽曲の承認から流用しない。判定はPRの正確なコミットと配備先に結び付ける。以前の承認は変化時に失効させる。
6. 中断時は自動上書きせず、前回承認済みGitの独立作業ツリーから再生成・全件照合する。公開後は前の履歴を残すrevert PRで戻す。後続の個別更新は保持する。
7. RC2の直接10リンクと12本の関係を日英で照合する。紹介映像の使用曲は公開クレジットに限定し、権利証跡や登録数を掲載しない。KAPHの親と固定値、Analyticsの公開台帳、必須レビューを別々に照合する。新規ページは公開前に受付試験を行う。自動更新からmainへ直送しない。
