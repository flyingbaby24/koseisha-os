// Builds the two top pages from one source.
//
//   node docs/tools/generate-index-ja.mjs
//
// docs/index.html is the hand-edited English source. This script
//   1. writes the shared SEO block (canonical, hreflang, Open Graph, JSON-LD)
//      into index.html between the <!-- seo --> markers, and
//   2. derives index-ja.html by exact string replacement.
// Every replacement must match at least once, so editing the English page
// without updating this table fails loudly instead of leaving English text
// on the Japanese page.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const docs = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const enFile = path.join(docs, "index.html");
const jaFile = path.join(docs, "index-ja.html");
const base = "https://www.jinn-project.com/";

const pages = {
  en: {
    file: "index.html",
    url: base,
    locale: "en_US",
    title: "Jinn Project — Research, OSS & Game Development",
    description: "Jinn Project is an independent research and development project that makes hidden structure visible: ThoughtMap, Source of Thought, the Infinite Archive, Stratagems Atlas, Kunizukuri and Mandalizm.",
    imageAlt: "Jinn Project — Making hidden structure visible.",
  },
  ja: {
    file: "index-ja.html",
    url: base + "index-ja.html",
    locale: "ja_JP",
    title: "Jinn Project — 研究・OSS・ゲーム開発",
    description: "Jinn Projectは、見えない構造を見えるかたちにする独立研究開発プロジェクトです。ThoughtMap、Source of Thought、空間型美術館Infinite Archive、Stratagems Atlas、国創、Mandalizm、JinnSPを公開しています。",
    imageAlt: "Jinn Project — 見えない構造を、見えるかたちに。",
  },
};

// English → Japanese, applied in insertion order. Keys include surrounding markup
// where a bare word would be ambiguous.
const tr = {
  // Header & navigation
  "Skip to content":"本文へ移動",
  "aria-label=\"Jinn Project — back to top\"":"aria-label=\"Jinn Project — ページの先頭へ\"",
  "aria-label=\"Main\"":"aria-label=\"メイン\"",
  ">Work</a>":">作品</a>",
  ">Research</a>":">研究</a>",
  ">About</a>":">概要</a>",
  ">Log</a>":">開発ログ</a>",
  ">Contact</a>":">連絡先</a>",
  ">Store</a>":">ストア</a>",
  ">Portfolio<span class=\"ext\"":">ポートフォリオ<span class=\"ext\"",
  "aria-label=\"Language\"":"aria-label=\"言語\"",
  "<a href=\"index.html\" hreflang=\"en\" lang=\"en\" aria-current=\"page\">EN</a>":"<a href=\"index.html\" hreflang=\"en\" lang=\"en\">EN</a>",
  "<a href=\"index-ja.html\" hreflang=\"ja\" lang=\"ja\">日本語</a>\n        </nav>":"<a href=\"index-ja.html\" hreflang=\"ja\" lang=\"ja\" aria-current=\"page\">日本語</a>\n        </nav>",
  "<span class=\"sr-only\">Menu</span>":"<span class=\"sr-only\">メニュー</span>",

  // Hero
  "Independent research &amp; development":"独立研究開発プロジェクト",
  "Making hidden <em>structure</em> visible.":"見えない<em>構造</em>を、見えるかたちに。",
  "Jinn Project turns meaning, cognition and culture into open research tools, playable systems and public apps, and publishes how they work.":"Jinn Projectは、意味・認知・文化を、オープンな研究ツール、遊べるシステム、公開アプリへと変換し、その仕組みまで公開しています。",
  "Explore the work":"作品を見る",
  "Enter Source of Thought":"Source of Thoughtへ",
  "aria-hidden=\"true\">Thought</span>":"aria-hidden=\"true\">思考</span>",
  "aria-hidden=\"true\">System</span>":"aria-hidden=\"true\">システム</span>",
  "aria-hidden=\"true\">Body</span>":"aria-hidden=\"true\">身体</span>",
  "aria-hidden=\"true\">Material</span>":"aria-hidden=\"true\">素材</span>",
  "<small>Research platform</small>":"<small>研究基盤</small>",
  "<small>Research</small>":"<small>研究</small>",
  "<small>App</small>":"<small>アプリ</small>",
  "<small>Game</small>":"<small>ゲーム</small>",
  "<small>Product</small>":"<small>プロダクト</small>",
  "Selected connections across four domains: Thought, Body, Material and System. Lines show where projects share data, mechanics or material.":"思考・身体・素材・システムの4つの領域にまたがるプロジェクトのつながり。線は、データ・仕組み・素材を共有している関係を示します。",
  "aria-label=\"Available now\"":"aria-label=\"公開中のプロジェクト\"",
  "<p class=\"now-label\">Now</p>":"<p class=\"now-label\">公開中</p>",
  "<span class=\"status status-live\">Playable</span>":"<span class=\"status status-live\">プレイ可能</span>",
  "<span class=\"status status-alpha\">Public alpha</span>":"<span class=\"status status-alpha\">公開アルファ</span>",
  "<span class=\"status status-live\">Live</span>":"<span class=\"status status-live\">公開中</span>",
  "<span class=\"status status-dev\">In development</span>":"<span class=\"status status-dev\">開発中</span>",
  " Source of Thought, public web build</a>":" Source of Thought Web版</a>",
  " Kunizukuri — Daidarabotchi<span":" 国創 — Daidarabotchi<span",
  " ThoughtMap, 64,000+ works<span":" ThoughtMap — 64,000件以上の作品<span",
  "<span class=\"status status-live\">Open</span>":"<span class=\"status status-live\">公開中</span>",
  " Infinite Archive, a spatial museum of music videos<span":" Infinite Archive — ミュージックビデオの空間美術館<span",
  "<small>Exhibition</small>":"<small>展示</small>",
  "<span class=\"sr-only\"> (opens in a new tab)</span>":"<span class=\"sr-only\">（新しいタブで開きます）</span>",

  // Flagship
  "Flagship · Playable now":"代表作 · プレイ可能",
  "Thought becomes <em>playable strategy.</em>":"思想が、<em>遊べる戦略になる。</em>",
  "In Source of Thought, works of literature, philosophy, science and history become cards. ThoughtMap profiles their meaning; the game turns affinity and resonance into a 5×5 battlefield.":"Source of Thoughtでは、文学・哲学・科学・歴史の作品がCardになります。ThoughtMapが作品の意味をプロファイル化し、ゲームはその相性とResonanceを5×5の戦場へと変換します。",
  "Source of Thought battle: card units on the Cyber Shrine field, linked by family-based interference lines.":"Source of Thoughtの戦闘画面。Cyber Shrineの戦場に並ぶCardユニットと、Familyごとの干渉を示す線。",
  "Public web build · actual gameplay capture":"公開Web版 · 実際のプレイ画面",
  "<dt>Deck</dt><dd>10 cards</dd>":"<dt>デッキ</dt><dd>10枚</dd>",
  "<dt>Battle members</dt>":"<dt>出撃メンバー</dt>",
  "<dt>Formation</dt>":"<dt>陣形</dt>",
  "<dt>Platform</dt>":"<dt>プラットフォーム</dt>",
  "Enter the game site":"ゲーム公式サイトへ",
  ">Gameplay gallery<":">プレイ画面ギャラリー<",
  ">Roadmap<":">ロードマップ<",
  ">Development blog<":">開発ブログ<",

  // Infinite Archive
  "<span class=\"index\">02</span>Infinite Archive · Open now":"<span class=\"index\">02</span>Infinite Archive · 公開中",
  "Every work, kept in an <em>endless corridor.</em>":"すべての作品を、<em>果てのない回廊に。</em>",
  "Infinite Archive is Jinn Project's spatial digital museum. Music videos drift in a corridor of warm darkness and surface from the fog as you move. Choose one and it comes to you, playing inside the space. No view counts, no rankings, no ads: only the works and how they were made.":"Infinite Archiveは、Jinn Projectの空間型デジタル美術館です。ミュージックビデオは暖かい闇の回廊を漂い、進むにつれて霧の中から現れます。作品を選ぶと、作品のほうがこちらへ近づき、その空間の中で再生されます。再生数もランキングも広告もなく、あるのは作品と、その制作背景だけです。",
  "The Infinite Archive: music video panels floating along a dark corridor, their titles lettered into the depth and threads of light running toward a distant glow.":"Infinite Archiveの回廊。暗い回廊に沿ってミュージックビデオの面が漂い、題名が奥へ向かって記され、光の糸が遠くの光へと伸びている。",
  "<span class=\"archive-enter\" aria-hidden=\"true\">Enter the corridor</span>":"<span class=\"archive-enter\" aria-hidden=\"true\">回廊へ入る</span>",
  "Actual capture · the corridor, rendered live in the browser with WebGL":"実際の画面 · ブラウザ上でWebGLにより描画される回廊",
  "Guardians of the Original playing in the Infinite Archive: the work has come forward and its colours spill into the dark around it.":"Infinite Archiveで再生中の「Guardians of the Original」。作品が手前へ近づき、その色彩が周囲の闇へにじんでいる。",
  "A work being viewed · its light spills into the space":"鑑賞中の作品 · 映像の光が空間へにじむ",
  "<span>From the collection</span><span>Music videos · Jinn Project</span>":"<span>収蔵作品から</span><span>ミュージックビデオ · Jinn Project</span>",
  "<dt>Form</dt><dd>Spatial museum</dd>":"<dt>形式</dt><dd>空間型美術館</dd>",
  "<dt>Collection</dt><dd>Music videos</dd>":"<dt>収蔵</dt><dd>MV作品</dd>",
  "<dt>Rendering</dt><dd>WebGL, live</dd>":"<dt>リアルタイム描画</dt><dd>WebGL</dd>",
  "<dt>Languages</dt><dd>EN · JA</dd>":"<dt>言語</dt><dd>日本語 · 英語</dd>",
  "Enter Infinite Archive<span":"Infinite Archiveへ入る<span",
  "Browse the library<span":"作品一覧を見る<span",

  // Work
  "<span class=\"index\">03</span>Work":"<span class=\"index\">03</span>作品",
  "Twelve entry points.":"12の入口。",
  "Music collection":"楽曲展示",
  "Listen to original Jinn Project recordings. Choose a jacket, or follow a genre, instrument or cultural tradition to discover another work.":"Jinn Projectの楽曲をジャケットから選んで聴ける音楽図書館。ジャンル、文化、楽器を手がかりに、次の一曲を探せます。",
  "Listen to the archive <span":"聴きに行く <span",
  "R&amp;D and pilot testing":"研究開発・実証段階",
  "Rights &amp; social infrastructure":"権利・社会基盤",
  "A copyright and licensing infrastructure designed to facilitate direct licensing between rights holders and prospective users, covering licensing terms, applications, approvals, final confirmation, and agreement record verification.":"著作権者と利用希望者が直接利用許諾を行うための基盤。利用条件の提示、申請、承認、最終確認、契約記録の照合までを一貫して扱う仕組みを研究・開発しています。",
  "The project also promotes copyright and licensing literacy.":"著作権および利用許諾に関する啓発活動にも取り組んでいます。",
  "Visit the Jinn Rights project site":"Jinn Rightsの事業紹介サイトへ",
  "A network tactics game where works become units and fight for a 50-node board.":"作品がユニットになり、50ノードの盤面を奪い合うネットワーク戦術ゲーム。",
  "See the work in progress":"開発中の作品を見る",
  "Research / Public Data Visualization":"研究 / 公開データの可視化",
  "An interactive map of fertility rates and child population across Japan, visualized by municipality.":"全国の出生率と子どもの人口分布を、市区町村単位で可視化するインタラクティブマップ",
  "Open Kodomo Atlas":"こどもアトラスを開く",
  ">Art &amp; media</button>":">アート・映像</button>",
  "<span>Exhibition · Web</span>":"<span>展示 · Web</span>",
  "A spatial digital museum where music videos drift in an endless corridor.":"ミュージックビデオが果てのない回廊を漂う、空間型デジタル美術館。",
  "Enter the archive <span":"アーカイブへ入る <span",
  "Games, research platforms, public apps and physical products: independent projects built around the same question.":"ゲーム、研究基盤、公開アプリ、そしてプロダクト。同じ問いから生まれた、独立したプロジェクトです。",
  "aria-label=\"Filter projects\"":"aria-label=\"プロジェクトを絞り込む\"",
  "data-status-template=\"Showing {n} of {total} projects\"":"data-status-template=\"{total}件中{n}件を表示\"",
  ">All</button>":">すべて</button>",
  ">Games</button>":">ゲーム</button>",
  ">Research</button>":">研究</button>",
  ">Apps &amp; products</button>":">アプリ・プロダクト</button>",
  "<span>Game · Web</span>":"<span>ゲーム · Web</span>",
  "<span>Research platform · OSS</span>":"<span>研究基盤 · OSS</span>",
  "<span>Interactive publication</span>":"<span>インタラクティブ出版物</span>",
  "<span>Game · Browser</span>":"<span>ゲーム · ブラウザ</span>",
  "<span>App · Installable PWA</span>":"<span>アプリ · インストール可能なPWA</span>",
  "<span>Product</span>":"<span>プロダクト</span>",
  "A strategy card game where ideas compete by meaning, affinity and resonance.":"思想が意味・相性・Resonanceで競い合う戦略カードゲーム。",
  "Search and compare 64,000+ works by meaning rather than keywords.":"64,000件以上の作品を、キーワードではなく意味で検索・比較。",
  "Launch ThoughtMap":"ThoughtMapを開く",
  "The Thirty-Six Stratagems read through cognitive bias and behavioural economics.":"兵法三十六計を、認知バイアスと行動経済学から読み解く。",
  "Open the Atlas":"Atlasを開く",
  "Watch one Daidarabotchi and ten thousand years of land in a sumi-ink world simulation.":"一匹のダイダラボッチと、一万年の国土を眺める水墨世界シミュレーション。",
  "A rhythm game whose performance paints a real-time generative artwork.":"演奏がリアルタイムのジェネラティブアートを描く、ブラウザのリズムゲーム。",
  "Official game site":"ゲーム公式サイト",
  "A personal music library and playlist player for desktop, Android and iOS.":"デスクトップ、Android、iOSで使える個人用の音楽ライブラリ兼プレイリストプレーヤー。",
  "Launch JinnSP":"JinnSPを起動",
  "An experimental product exploring the relationship between the body, the ground and movement.":"身体・地面・動きの関係を探る実験的なプロダクト。",
  "Not yet public":"未公開",
  // Jinn Project Store product (price, sizes and status are filled in live by site.js)
  "data-label-onsale=\"On sale\" data-label-soon=\"Sales not yet open\" data-label-soldout=\"Sold out\" data-label-tax=\"tax incl.\" data-label-tba=\"Announced when sales open\" data-label-buy=\"Buy now\" data-label-view=\"View the product\"":"data-label-onsale=\"販売中\" data-label-soon=\"販売準備中\" data-label-soldout=\"受付終了\" data-label-tax=\"（税込）\" data-label-tba=\"販売開始時に公開\" data-label-buy=\"購入する\" data-label-view=\"商品ページを見る\"",
  "<span class=\"status\" data-store-status>Store</span>":"<span class=\"status\" data-store-status>ストア</span>",
  "<span>Product · Jinn Project Store</span>":"<span>プロダクト · Jinn Project 公式ストア</span>",
  "id=\"zero-flat-title\">Jinn Sole Zero Flat Insole</h3>":"id=\"zero-flat-title\">Jinn Sole Zero Flat Insole<span class=\"store-product-ja\">ゼロフラットインソール</span></h3>",
  "A thin and flexible 1.0 mm insole with a flat profile and no raised contours, made of carbon-filled conductive TPU (Shore A 80). Sold as a left and right pair.":"カーボン配合導電TPU（ショアA 80）でつくられた、凹凸のない厚さ1.0mmの薄く柔軟な平板構造のインソールです。左右1組でお届けします。",
  "<dt>Price</dt>":"<dt>価格</dt>",
  "<dd data-store-price>Shown in the store</dd>":"<dd data-store-price>ストアに表示</dd>",
  "<dt>Sizes</dt>":"<dt>サイズ</dt>",
  "View the product <span":"商品ページを見る <span",
  "Research and test data <span":"研究・試験データ <span",
  "Products still in development, such as Grounding Sole, are not for sale.":"Grounding Soleなど開発中の製品は販売していません。",
  ">Jinn Project Store</a>":">Jinn Project 公式ストア</a>",
  "New to JinnSP? ":"JinnSPを初めて使う方へ：",
  "Read the JinnSP guide →":"JinnSPガイドを読む →",

  // Research
  "<span class=\"index\">04</span>Research":"<span class=\"index\">04</span>研究",
  "One research loop, <em>many expressions.</em>":"ひとつの研究ループ、<em>いくつもの表現。</em>",
  "ThoughtMap is the shared semantic layer. The same profiles that power search and comparison also shape game mechanics and applied studies.":"ThoughtMapは共通の意味レイヤーです。検索や比較を支えるプロファイルが、そのままゲームの仕組みや応用研究のかたちを決めています。",
  "<p class=\"loop-step\">Corpus</p>":"<p class=\"loop-step\">コーパス</p>",
  "<h3>Research database</h3>":"<h3>研究データベース</h3>",
  "Literature, philosophy, science and history, stored with semantic embeddings.":"文学・哲学・科学・歴史の作品を、意味ベクトル（embedding）とともに蓄積。",
  "<strong>64,000+</strong> works":"<strong>64,000+</strong> 作品",
  "<p class=\"loop-step\">Semantic layer</p>":"<p class=\"loop-step\">意味レイヤー</p>",
  "Search by meaning, compare how works are composed, and navigate the corpus as a landscape.":"意味で検索し、作品の思想構成を比較し、コーパス全体を地形のように探索する。",
  "Explore ThoughtMap →":"ThoughtMapについて →",
  "<p class=\"loop-step\">Expressions</p>":"<p class=\"loop-step\">表現</p>",
  "<h3>Games &amp; studies</h3>":"<h3>ゲームと研究</h3>",
  "Profiles become cards, skills and formations in Source of Thought, units on a network in Source of Thought Tactics, and patterns of judgement in the Stratagems Atlas.":"プロファイルは、Source of ThoughtではCard・Skill・Formationに、Source of Thought Tacticsではネットワーク上のユニットに、Stratagems Atlasでは判断のパターンになります。",
  "Research should remain <em>inspectable.</em>":"研究は、<em>検証できるかたちで。</em>",
  "<span>Research record</span>":"<span>研究業績</span>",
  "<span>Source code and documentation</span>":"<span>ソースコードとドキュメント</span>",
  "<span>How the semantic layer works</span>":"<span>意味レイヤーの仕組み</span>",
  "About ThoughtMap":"ThoughtMapについて",

  // About
  "<span class=\"index\">05</span>About":"<span class=\"index\">05</span>概要",
  "Four domains, <em>one question.</em>":"4つの領域、<em>ひとつの問い。</em>",
  "How do the hidden structures in ideas, bodies, materials and systems become something people can see, play and use? Every Jinn Project work is an attempt at an answer.":"思想・身体・素材・システムに潜む見えない構造は、どうすれば人が見て、遊び、使えるものになるのか。Jinn Projectのすべての作品は、その問いへのひとつの答えです。",
  "<h3>Thought</h3><p>Semantics, cognition and philosophy.</p>":"<h3>思考</h3><p>意味論・認知・哲学。</p>",
  "<h3>Body</h3><p>Rhythm, movement and perception.</p>":"<h3>身体</h3><p>リズム・動き・知覚。</p>",
  "<h3>Material</h3><p>Land, objects and physical design.</p>":"<h3>素材</h3><p>土地・モノ・フィジカルデザイン。</p>",
  "<h3>System</h3><p>Open software and public tools.</p>":"<h3>システム</h3><p>オープンソフトウェアと公開ツール。</p>",
  "Kunizukuri · Grounding Sole":"国創 · Grounding Sole",
  "<h3 class=\"sr-only\">Principles</h3>":"<h3 class=\"sr-only\">原則</h3>",
  "<dt>Inspectable</dt><dd>Research records and source code are public, so results can be checked rather than trusted.</dd>":"<dt>検証できる</dt><dd>研究記録とソースコードを公開し、結果を「信じる」のではなく「確かめられる」ようにします。</dd>",
  "<dt>Human-directed</dt><dd>AI accelerates analysis and implementation. Direction and judgement stay human.</dd>":"<dt>人が方向を決める</dt><dd>AIは分析と実装を加速します。方向性と判断は人が担います。</dd>",
  "<dt>Playable</dt><dd>Games and interactive tools are a way to understand ideas, not only to present them.</dd>":"<dt>遊べる</dt><dd>ゲームやインタラクティブなツールは、思想を見せるためだけでなく、理解するための方法です。</dd>",
  "aria-label=\"Project figures\"":"aria-label=\"プロジェクトの数字\"",
  "<span>works mapped in ThoughtMap</span>":"<span>ThoughtMapに収録された作品</span>",
  "<span>stratagems in the Atlas</span>":"<span>Atlasに収録された計略</span>",
  "<span>projects across four domains</span>":"<span>4つの領域にまたがるプロジェクト</span>",
  "<span>languages: English and Japanese</span>":"<span>言語（英語・日本語）</span>",

  // Log
  "<span class=\"index\">06</span>Development log":"<span class=\"index\">06</span>開発ログ",
  "From the build log.":"開発の記録から。",
  "All development articles →":"すべての開発記事 →",
  "Skill Generation Without Losing the Source Work":"作品の意味を失わないSkill Generation",
  "Hate System: Turning Formation into Target Priority":"Hate System：配置をターゲット優先度へ変える",
  "Resonance: Making Adjacent Ideas Matter":"Resonance：隣接する思想に意味を持たせる",
  "Why Build a Game from Thought?":"なぜ思想からゲームを作るのか",

  // Contact
  "<span class=\"index\">07</span>Contact":"<span class=\"index\">07</span>連絡先",
  "Follow, support <em>or collaborate.</em>":"フォロー、支援、<em>そして協働。</em>",
  "Every channel, from news and social accounts to direct contact, is collected on one page.":"お知らせ、SNS、直接のご連絡まで、すべての窓口を1ページにまとめています。",
  "<b>All links</b><span>News, social accounts and contact</span>":"<b>すべてのリンク</b><span>お知らせ・SNS・連絡先</span>",
  "<span>Support independent development</span>":"<span>独立開発を支援する</span>",
  "<b>Leave a tip</b>":"<b>チップで応援</b>",
  "<span>Source, issues and documentation</span>":"<span>ソース・Issue・ドキュメント</span>",

  // Footer
  "Independent research, open systems and games built to make hidden structures visible.":"見えない構造を見えるかたちにする、独立研究・オープンシステム・ゲーム。",
  "aria-label=\"Footer\"":"aria-label=\"フッター\"",
  "<h2>Work</h2>":"<h2>作品</h2>",
  "<h2>Research</h2>":"<h2>研究</h2>",
  "<h2>Connect</h2>":"<h2>つながる</h2>",
  ">Kunizukuri — Daidarabotchi</a>":">国創 — Daidarabotchi</a>",
  "All links ↗":"すべてのリンク ↗",
  ">Leave a tip</a>":">チップで応援</a>",
  ">Specified Commercial Transactions Act disclosure</a>":">特定商取引法に基づく表記</a>",
  "<li><a href=\"index-ja.html\" hreflang=\"ja\" lang=\"ja\">日本語</a></li>":"<li><a href=\"index.html\" hreflang=\"en\" lang=\"en\">English</a></li>",
  "Back to top ↑":"ページの先頭へ ↑",
};

// Local routes that have a Japanese counterpart.
const routes = [
  ['href="https://rights.jinn-project.com/en/"', 'href="https://rights.jinn-project.com/"'],
  ['href="research/source-of-thought/"', 'href="research/source-of-thought/index-ja.html"'],
  ['href="research/source-of-thought/gallery.html"', 'href="research/source-of-thought/gallery-ja.html"'],
  ['href="research/source-of-thought/roadmap.html"', 'href="research/source-of-thought/roadmap-ja.html"'],
  ['href="research/source-of-thought/devblog/"', 'href="research/source-of-thought/devblog/index-ja.html"'],
  ['devblog/articles/skill-generation-pipeline.html"', 'devblog/articles/skill-generation-pipeline-ja.html"'],
  ['devblog/articles/hate-targeting-system.html"', 'devblog/articles/hate-targeting-system-ja.html"'],
  ['devblog/articles/resonance-system.html"', 'devblog/articles/resonance-system-ja.html"'],
  ['devblog/articles/why-build-a-game-from-thought.html"', 'devblog/articles/why-build-a-game-from-thought-ja.html"'],
  ['href="research/thoughtmap/"', 'href="research/thoughtmap/index-ja.html"'],
  ['href="sott/"', 'href="sott/index-ja.html"'],
  ['href="support/"', 'href="support/index-ja.html"'],
  ['href="research/stratagems/?lang=en"', 'href="research/stratagems/?lang=ja"'],
  ['href="kunizukuri/index-en.html"', 'href="kunizukuri/"'],
  ['href="jinnsp/"', 'href="jinnsp/index-ja.html"'],
  ['href="https://store.jinn-project.com/?lang=en&amp;', 'href="https://store.jinn-project.com/?lang=ja&amp;'],
  ['href="https://store.jinn-project.com/products/insole?lang=en&amp;', 'href="https://store.jinn-project.com/products/insole?lang=ja&amp;'],
  ['href="https://portfolio.jinn-project.com/"', 'href="https://portfolio.jinn-project.com/ja/"'],
  ['href="https://portfolio.jinn-project.com/#', 'href="https://portfolio.jinn-project.com/ja/#'],
  ['href="https://portfolio.jinn-project.com/library/"', 'href="https://portfolio.jinn-project.com/ja/library/"'],
  ['href="https://portfolio.jinn-project.com/music/?lang=en"', 'href="https://portfolio.jinn-project.com/music/?lang=ja"'],
];

// The portfolio (Infinite Archive) is a separate site of the same organisation.
const portfolio = "https://portfolio.jinn-project.com/";

const escapeAttr = (s) => s.replace(/&/g, "&amp;").replace(/"/g, "&quot;");

function seoBlock(lang) {
  const page = pages[lang];
  const image = base + "assets/img/og-jinn-project.jpg";
  const jsonLd = {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "Organization",
        "@id": base + "#organization",
        name: "Jinn Project",
        url: base,
        logo: base + "assets/img/icon-512.png",
        sameAs: [
          "https://github.com/flyingbaby24/koseisha-os",
          "https://linktr.ee/Jinn_project",
          "https://www.patreon.com/cw/JinnProject",
        ],
      },
      {
        "@type": "WebSite",
        "@id": base + "#website",
        url: base,
        name: "Jinn Project",
        inLanguage: ["en", "ja"],
        publisher: { "@id": base + "#organization" },
      },
      {
        "@type": "WebPage",
        "@id": page.url + "#webpage",
        url: page.url,
        name: page.title,
        description: page.description,
        inLanguage: lang,
        isPartOf: { "@id": base + "#website" },
        primaryImageOfPage: image,
        mentions: { "@id": portfolio + "#website" },
      },
      {
        "@type": "WebSite",
        "@id": portfolio + "#website",
        url: lang === "ja" ? portfolio + "ja/" : portfolio,
        name: "Jinn Project Portfolio",
        alternateName: "Infinite Archive",
        description: lang === "ja"
          ? "Jinn Projectのミュージックビデオを展示する空間型デジタル美術館。"
          : "A spatial digital museum of Jinn Project's music videos.",
        inLanguage: ["en", "ja"],
        publisher: { "@id": base + "#organization" },
      },
    ],
  };
  const other = lang === "en" ? "ja" : "en";
  return [
    "<!-- seo:start (generated by tools/generate-index-ja.mjs) -->",
    `<link rel="canonical" href="${page.url}">`,
    `<link rel="alternate" hreflang="en" href="${pages.en.url}">`,
    `<link rel="alternate" hreflang="ja" href="${pages.ja.url}">`,
    `<link rel="alternate" hreflang="x-default" href="${pages.en.url}">`,
    `<meta property="og:type" content="website">`,
    `<meta property="og:site_name" content="Jinn Project">`,
    `<meta property="og:locale" content="${page.locale}">`,
    `<meta property="og:locale:alternate" content="${pages[other].locale}">`,
    `<meta property="og:title" content="${escapeAttr(page.title)}">`,
    `<meta property="og:description" content="${escapeAttr(page.description)}">`,
    `<meta property="og:url" content="${page.url}">`,
    `<meta property="og:image" content="${image}">`,
    `<meta property="og:image:width" content="1200">`,
    `<meta property="og:image:height" content="630">`,
    `<meta property="og:image:alt" content="${escapeAttr(page.imageAlt)}">`,
    `<meta name="twitter:card" content="summary_large_image">`,
    `<meta name="twitter:title" content="${escapeAttr(page.title)}">`,
    `<meta name="twitter:description" content="${escapeAttr(page.description)}">`,
    `<meta name="twitter:image" content="${image}">`,
    `<script type="application/ld+json">${JSON.stringify(jsonLd)}</script>`,
    "<!-- seo:end -->",
  ].map((line) => "  " + line).join("\n");
}

const seoPattern = /\n {2}<!-- seo:start[\s\S]*?<!-- seo:end -->/;

function withHead(html, lang) {
  const page = pages[lang];
  const replaceOnce = (h, pattern, value, label) => {
    if (!pattern.test(h)) throw new Error(`index.html: ${label} not found`);
    return h.replace(pattern, value);
  };
  let h = html.replace(seoPattern, "");
  h = replaceOnce(h, /<html lang="[^"]+">/, `<html lang="${lang}">`, "<html lang>");
  h = replaceOnce(h, /<title>[^<]*<\/title>/, `<title>${page.title.replace(/&/g, "&amp;")}</title>`, "<title>");
  h = replaceOnce(h, /<meta name="description" content="[^"]*">/, `<meta name="description" content="${escapeAttr(page.description)}">`, "meta description");
  return replaceOnce(h, /(\n {2}<link rel="apple-touch-icon"[^>]*>)/, `$1\n${seoBlock(lang)}`, "apple-touch-icon anchor");
}

function translate(html) {
  let out = html;
  const missing = [];
  for (const [from, to] of [...Object.entries(tr), ...routes]) {
    if (!out.includes(from)) { missing.push(from); continue; }
    out = out.split(from).join(to);
  }
  if (missing.length) {
    throw new Error("These strings no longer exist in docs/index.html; update tools/generate-index-ja.mjs:\n  " + missing.join("\n  "));
  }
  return out;
}

const source = fs.readFileSync(enFile, "utf8").replace(/\r\n/g, "\n").replace(seoPattern, "");
fs.writeFileSync(enFile, withHead(source, "en"));
fs.writeFileSync(jaFile, withHead(translate(source), "ja"));
console.log("Generated docs/index.html and docs/index-ja.html");
