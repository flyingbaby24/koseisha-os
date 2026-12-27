# Corporate Entrance 2.0

この作業ツリーの企業サイト改修前に `.agents/skills/entrance-protection/SKILL.md` を読む。Claude Code からも同じ手順を使う。
`site-redesign/entrance-1` と `entrance-2` は固定資料。現役の構造は `site-redesign/corporate/src` だけで管理する。
トップ、projects、project-map の日英6ページ、assets/entrance、台帳を直接編集しない。変更前後に `node docs/tools/entrance-guard.mjs` を実行する。
本番反映、直接push、配備、関係線の追加、固定ハッシュ変更、承認記録の作成を自動化しない。Owner の対象限定承認を要する。
