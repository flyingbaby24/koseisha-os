#!/usr/bin/env python3
"""Generate docs/archive/ from archive/content (public articles) and archive/meta.

    python archive/tools/build_site.py
    node docs/tools/generate-index-ja.mjs     # shared navigation + sitemap, as for every page

Output is deterministic: running it twice changes nothing. Article text is
emitted exactly as stored; only derived metadata is added around it.
"""
from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from functools import lru_cache
import zlib
import html
import json
import math
import pathlib
import random
import re
import sys
import unicodedata
from email.utils import format_datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import edition_pages
import edition_tracks
import common  # noqa: E402
from analyze import analyze, norm  # noqa: E402
from sanitize import MEDIA_SCHEME, html_to_text  # noqa: E402

E = lambda value: html.escape(str(value), quote=True)
WRITTEN: set[pathlib.Path] = set()
CFG: dict = {}


def T(ja: str, en: str) -> str:
    """Both interface languages; CSS shows one. Article text never goes through this."""
    return f'<span class="ja">{ja}</span><span class="en" lang="en">{en}</span>'


def emit(rel: str, text: str) -> None:
    path = common.OUT / rel
    common.write_text(path, text)
    WRITTEN.add(path)


def emit_json(rel: str, data) -> None:
    emit(rel, json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")


def base_url() -> str:
    return CFG["site_base"] + CFG["archive_path"]


def jsonld(data: dict) -> str:
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c") + "</script>"


EPISODE_NAV: dict[str, str] = {}


def episode_navigation(shelf: pathlib.Path, episodes: list[str]) -> dict[str, str]:
    """Resolve only released episode IDs. Never execute the reader or infer membership from an ID prefix."""
    if not episodes:
        return {}
    raw = (shelf / "library.js").read_text(encoding="utf-8-sig")
    catalog, _ = json.JSONDecoder().raw_decode(raw.partition(";window.LIB=")[2])
    routes = {}
    seen = set()
    for code, book in catalog["books"].items():
        if not re.fullmatch(r"N[0-9]{4}[A-Z]{1,2}", code) or code != book["id"]:
            raise ValueError("Invalid Fiction work ID")
        for number, episode in enumerate(book["episodes"], 1):
            nid = episode["id"]
            if nid in seen or episode["number"] != number:
                raise ValueError("Invalid Fiction episode order")
            seen.add(nid)
            for lang, index, paths in (
                ("ja", "index-ja.html", (f"articles/{nid}/", f"articles/{nid}/formatted/")),
                ("en", "index.html", (f"en/articles/{nid}/", f"en/summaries/{nid}/")),
            ):
                parent = f"works/{code}/"
                child = f"{parent}{number}/"
                for folder, route in ((parent, f"book/{code}"), (child, f"read/{nid}")):
                    if f'data-route="{lang}/{route}"' not in (shelf / folder / index).read_text(encoding="utf-8"):
                        raise ValueError("Fiction route does not match published episode")
                filename = index if lang == "ja" else ""
                label = E(book["title"] if lang == "ja" else book["en"])
                contents = "作品目次" if lang == "ja" else "Contents"
                read = f"第{number}話を読む" if lang == "ja" else f"Read episode {number}"
                for path in paths:
                    routes[path + "index.html"] = (
                        f'<nav class="ka-chips" aria-label="Fiction Archive" lang="{lang}">'
                        f'<a class="ka-chip" href="/fiction/{parent}{filename}">{label} · {contents}</a>'
                        f'<a class="ka-chip" href="/fiction/{child}{filename}">{read}</a></nav>'
                    )
    if seen != set(episodes):
        raise ValueError("Fiction episode inventory mismatch")
    return routes


def page(rel: str, title: str, description: str, body: str, *, ld: dict, og_type: str = "website", canonical: str | None = None,
         image: str | None = None, head: str = "", scripts: tuple[str, ...] = (), body_class: str = "", lang: str = "ja") -> None:
    if rel in EPISODE_NAV:
        body = EPISODE_NAV[rel] + "\n" + body
    depth = rel.count("/")
    a = "../" * depth          # archive root
    root = "../" * (depth + 1)  # site root
    url = base_url() + rel.removesuffix("index.html")
    image = image or CFG["site_base"] + "assets/img/og-jinn-project.jpg"
    nav_routes = {"search/": "en/search/", "topics/": "en/guide/", "map/": "en/map/", "timeline/": "timeline/?lang=en"} if lang == "en" else {}
    feed = "en/feed.xml" if lang == "en" else "feed.xml"

    def destination(ja: str, en: str) -> str:
        # Match static links to the edition and follow the archive UI language switch.
        default = en if lang == "en" else ja
        return f'href="{root}{default}" data-home-en="{root}{en}" data-home-ja="{root}{ja}"'

    nav = "".join(f'<a href="{a}{nav_routes.get(href, href)}"{" aria-current=\"page\"" if rel.startswith(href) and href else ""}>{label}</a>' for href, label in (
        ("search/", T("検索", "Search")), ("topics/", T("テーマ", "Topics")), ("timeline/", T("年表", "Timeline")), ("map/", T("概念地図", "Atlas"))))
    tags = "".join(f'<script src="{a}assets/{name}" defer></script>\n' for name in ("archive.js",) + scripts)
    crosslinks = ""
    if lang == "en":
        crosslinks = (f'<nav aria-label="Related projects"><a href="https://portfolio.jinn-project.com/music/?lang=en">Music Archive</a> · '
                      f'<a href="{root}research/thoughtmap/">Thought Map</a> · <a href="{root}research/publications/">Research publications</a> · '
                      '<a href="https://rights.jinn-project.com/en/">Jinn Rights</a></nav>')
    emit(rel, f"""<!doctype html>
<html lang="{lang}"{' data-ui="en"' if lang == "en" else ""}><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(description)}">
<meta name="robots" content="{E(CFG['robots'])}">
<link rel="canonical" href="{E(canonical or url)}">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(description)}"><meta property="og:type" content="{og_type}"><meta property="og:url" content="{E(url)}"><meta property="og:site_name" content="Jinn Project LLC"><meta property="og:image" content="{E(image)}"><meta property="og:locale" content="{'en_US' if lang == 'en' else 'ja_JP'}">
<meta name="twitter:card" content="summary_large_image">
<link rel="alternate" type="application/rss+xml" title="Jinn Project Knowledge Archive" href="{a}{feed}">
<link rel="icon" href="{root}favicon.ico"><link rel="stylesheet" href="{root}assets/site.css"><link rel="stylesheet" href="{a}assets/archive.css">
<script>try{{var l=new URLSearchParams(location.search).get('lang')||localStorage.getItem('ka-ui');if(l==='en')document.documentElement.dataset.ui='en'}}catch(e){{}}</script>
{head}{jsonld(ld)}
</head>
<body class="corporate archive {body_class}"><a class="skip-link" href="#main">{T("本文へ移動", "Skip to content")}</a>
<header class="site-header"><div class="header-inner"><a class="brand" {destination("index-ja.html", "index.html")}>Jinn Project</a>
<a class="ka-home" href="{a}{'en/' if lang == 'en' else ''}">Knowledge Archive</a>
<nav class="ka-nav" aria-label="Archive">{nav}</nav>
<div class="lang-switch" role="group" aria-label="Language"><button type="button" data-ui-lang="en" lang="en">EN</button><span aria-hidden="true">/</span><button type="button" data-ui-lang="ja">日本語</button></div></div></header>
<main id="main" class="wrap ka-main">
{body}
</main>
<footer><div class="wrap ka-footer"><p>{T("Jinn Project Knowledge Archive — 文章・思想・研究の保存と公開。", "Jinn Project Knowledge Archive — writing, thought and research, preserved and open.")}</p>
<p><a class="text-link" href="{a}{'en/' if lang == 'en' else ''}">{T("アーカイブ入口", "Archive home")}</a> · <a class="text-link" href="{a}{feed}">RSS</a> · <a class="text-link" {destination("research/publications/index-ja.html", "research/publications/")}>{T("研究資料一覧", "Research records")}</a> · <a class="text-link" {destination("legal/", "legal/index-en.html")}>{T("法的表示", "Legal")}</a> · <a class="text-link" {destination("support/index-ja.html", "support/")}>{T("任意の支援（Tips）", "Support / Tips")}</a></p>{crosslinks}</div></footer>
{tags}</body></html>
""")


# ------------------------------------------------------------------ helpers

def local_date(article: dict) -> str:
    return article["published_local"][:10]


def stamp(iso_local: str) -> str:
    return f"{iso_local[:10]} {iso_local[11:16]} JST"


def excerpt(text: str, limit: int = 120) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[:limit].rstrip() + "…"


def article_item(article: dict, a: str, extra: str = "") -> str:
    return (f'<li><a href="{a}articles/{article["id"]}/">{E(article["title"])}</a>'
            f'<span class="ka-meta"><time datetime="{local_date(article)}">{local_date(article)}</time>{extra}</span></li>')


def chips(items, a: str, kind: str) -> str:
    return "".join(f'<a class="ka-chip" href="{a}{kind}/{E(i["id"])}/">{T(E(i["ja"]), E(i["en"]))}</a>' for i in items)


# ------------------------------------------------------------------ search index

def is_cjk(ch: str) -> bool:
    code = ord(ch)
    return 0x3040 <= code <= 0x30FF or 0x3400 <= code <= 0x9FFF or code in (0x3005, 0xFF70) or 0xF900 <= code <= 0xFAFF


def terms_of(text: str) -> set[str]:
    """Latin/digit words and CJK character bigrams. Mirrored by assets/search.js."""
    out: set[str] = set()
    word, run = [], []

    def flush():
        if len(word) >= 2:
            out.add("".join(word)[:30])
        for i in range(len(run) - 1):
            out.add(run[i] + run[i + 1])
        word.clear()
        run.clear()

    for ch in norm(text):
        if ch.isascii() and ch.isalnum():
            if run:
                flush()
            word.append(ch)
        elif is_cjk(ch):
            if word:
                flush()
            run.append(ch)
        else:
            flush()
    flush()
    return out


def shard_of(term: str, shards: int) -> int:
    value = 0x811C9DC5
    for ch in term[:2]:
        value = ((value ^ ord(ch)) * 0x01000193) & 0xFFFFFFFF
    return value % shards


class EditionStore(Mapping):
    """Keep a bounded window of decoded parallel texts. Use the normal quality gates."""
    def __init__(self, records):
        self.packed = {}
        for start in range(0, len(records), 32):
            batch = edition_pages.load(records[start:start+32])
            for key, item in batch.items():
                raw = json.dumps(item, ensure_ascii=False, separators=(",", ":")).encode()
                self.packed[key] = zlib.compress(raw, 1)
            del batch
        self.fetch = lru_cache(maxsize=8)(self._fetch)

    def _fetch(self, name):
        return json.loads(zlib.decompress(self.packed[name]))

    def __getitem__(self, name):
        return self.fetch(name)

    def __contains__(self, name):
        return name in self.packed

    def __iter__(self):
        return iter(self.packed)

    def __len__(self):
        return len(self.packed)


def build_search(articles, analysis, taxonomy, prefix="") -> dict:
    shards = CFG["search"]["shards"]
    topic_index = {t["id"]: i for i, t in enumerate(taxonomy["topics"])}
    concept_index = {c["id"]: i for i, c in enumerate(taxonomy["concepts"])}
    topics = {t["id"]: t for t in taxonomy["topics"]}
    concepts = {c["id"]: c for c in taxonomy["concepts"]}
    buckets: list[dict[str, list[int]]] = [{} for _ in range(shards)]
    docs = []
    for number, article in enumerate(articles):
        t_ids = [t["id"] for t in analysis["topics"][article["id"]]]
        c_ids = [c["id"] for c in analysis["concepts"][article["id"]]]
        labels = " ".join(f'{topics[t]["ja"]} {topics[t]["en"]}' for t in t_ids) + " " + " ".join(
            f'{concepts[c]["ja"]} {concepts[c]["en"]} {" ".join(concepts[c]["aliases"])}' for c in c_ids)
        for term in terms_of(article["title"] + "\n" + article["text"] + "\n" + labels + "\n" + local_date(article)[:4]):
            buckets[shard_of(term, shards)].setdefault(term, []).append(number)
        docs.append([article["id"], article["title"], int(local_date(article).replace("-", "")),
                     [topic_index[t] for t in t_ids], [concept_index[c] for c in c_ids]])
    sizes = []
    count = sum(len(bucket) for bucket in buckets)
    for index, bucket in enumerate(buckets):
        for numbers in bucket.values():
            for i in range(len(numbers)-1, 0, -1):
                numbers[i] -= numbers[i-1]
        text = json.dumps(bucket, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
        bucket.clear()
        emit(f"{prefix}data/search/idx/{index:03d}.json", text)
        sizes.append(len(text.encode("utf-8")))
    emit_json(prefix + "data/search/docs.json", {
        "version": 1, "shards": shards,
        "topics": [[t["id"], t["ja"], t["en"]] for t in taxonomy["topics"]],
        "concepts": [[c["id"], c["ja"], c["en"], c["aliases"]] for c in taxonomy["concepts"]],
        "docs": docs,
    })
    return {"terms": count, "shards": shards, "index_bytes": sum(sizes), "largest_shard_bytes": max(sizes, default=0)}


# ------------------------------------------------------------------ atlas layout

def layout(nodes: list[str], edges: list[dict], width=1000, height=640) -> dict[str, tuple[float, float]]:
    """Small deterministic force layout (fixed seed) so the generated SVG is stable."""
    rng = random.Random(7)
    pos = {n: [rng.uniform(0.2, 0.8) * width, rng.uniform(0.2, 0.8) * height] for n in nodes}
    if len(nodes) < 2:
        return {n: (width / 2, height / 2) for n in nodes}
    k = math.sqrt(width * height / len(nodes)) * 0.5
    for step in range(260):
        temp = 60 * (1 - step / 260) + 1
        disp = {n: [0.0, 0.0] for n in nodes}
        for i, left in enumerate(nodes):
            for right in nodes[i + 1:]:
                dx, dy = pos[left][0] - pos[right][0], (pos[left][1] - pos[right][1]) * 1.5
                dist = math.hypot(dx, dy) or 0.01
                force = k * k / dist
                disp[left][0] += dx / dist * force; disp[left][1] += dy / dist * force
                disp[right][0] -= dx / dist * force; disp[right][1] -= dy / dist * force
        for edge in edges:
            dx, dy = pos[edge["a"]][0] - pos[edge["b"]][0], pos[edge["a"]][1] - pos[edge["b"]][1]
            dist = math.hypot(dx, dy) or 0.01
            force = dist * dist / k * (0.5 + edge["jaccard"])
            disp[edge["a"]][0] -= dx / dist * force; disp[edge["a"]][1] -= dy / dist * force
            disp[edge["b"]][0] += dx / dist * force; disp[edge["b"]][1] += dy / dist * force
        for n in nodes:
            dx, dy = disp[n][0] + (width / 2 - pos[n][0]) * 0.45, disp[n][1] + (height / 2 - pos[n][1]) * 0.7
            dist = math.hypot(dx, dy) or 0.01
            pos[n][0] = min(width - 70, max(70, pos[n][0] + dx / dist * min(dist, temp)))
            pos[n][1] = min(height - 30, max(30, pos[n][1] + dy / dist * min(dist, temp)))
    return {n: (round(p[0], 1), round(p[1], 1)) for n, p in pos.items()}


# ------------------------------------------------------------------ main build

def main(argv: list[str] | None = None) -> int:
    global CFG
    CFG = common.config()
    WRITTEN.clear()
    taxonomy = common.read_json(common.META / "taxonomy.json")
    overrides = common.read_json(common.META / "overrides.json", {"articles": {}})
    songs = common.read_json(common.META / "songs.json", {"tracks": []})
    papers = common.read_json(common.REPO / "site-redesign/activity/publications.json", [])
    for paper in papers:  # most records are identified by DOI only
        paper.setdefault("id", "doi-" + "".join(ch if ch.isalnum() else "-" for ch in (paper.get("doi") or paper.get("url") or paper["title"]).lower()))
    manifest = common.read_json(common.CONTENT / "manifest.json", {"articles": {}})

    if manifest.get("private_only") or any(v.get("access_basis") == "private_candidate" for v in manifest["articles"].values()):
        raise SystemExit("A private candidate manifest cannot be published")
    articles = []
    for note_id in manifest.get("articles", {}):
        record = common.read_json(common.ARTICLES / f"{note_id}.json")
        if record is None:
            raise SystemExit(f"manifest lists {note_id} but its article file is missing")
        approved = manifest["articles"][note_id]
        if record["id"] != note_id or any(record.get(k) != approved.get(k) for k in ("source_hash","access_basis")):
            raise SystemExit(f"public manifest mismatch for {note_id}")
        record["text"] = html_to_text(record["html"])
        articles.append(record)
    articles.sort(key=lambda r: (r["published"], r["id"]))
    extra = {p.stem for p in common.ARTICLES.glob("*.json")} - set(manifest.get("articles", {})) if common.ARTICLES.exists() else set()
    if extra:
        raise SystemExit(f"article files not in the manifest: {sorted(extra)[:5]}")

    previous = common.read_json(common.META / "classification.json", {}).get("articles", {})
    def fingerprint(r):
        return edition_pages.editions.digest([r["source_hash"], taxonomy, overrides.get("articles", {}).get(r["id"])])
    signatures = {r["id"]:fingerprint(r) for r in articles}
    retained = {key:entry for key,entry in previous.items() if key in signatures and entry.get("fingerprint") == signatures[key]}
    analysis = analyze(articles, taxonomy, overrides, papers, songs, retained)
    by_id = {r["id"]: r for r in articles}
    topics = {t["id"]: t for t in taxonomy["topics"]}
    concepts = {c["id"]: c for c in taxonomy["concepts"]}
    paper_by_id = {p["id"]: p for p in papers}
    site = CFG["site_base"]
    org = {"@type": "Organization", "@id": site + "#organization", "name": "Jinn Project LLC", "url": site}
    # Route ordinary listings only. Canonical pages, search and graph retain every public record.
    fiction_ids = set(common.read_json(pathlib.Path(__file__).with_name("fiction_ids.json")))
    # Only IDs in the same published manifest can affect the normal listings.
    episodes = common.read_json(common.CONTENT / "fiction-episodes.json", [])
    if (not isinstance(episodes, list) or len(episodes) != len(set(episodes))
            or not set(episodes) <= {r["id"] for r in articles} - fiction_ids):
        raise ValueError("invalid Fiction membership")
    EPISODE_NAV.clear()
    EPISODE_NAV.update(episode_navigation(common.OUT.parent / "fiction", episodes))
    fiction_ids.update(episodes)
    regular = [r for r in articles if r["id"] not in fiction_ids]
    newest = list(reversed(regular))

    # derived metadata, kept apart from the source text and editable via taxonomy/overrides
    common.write_json(common.META / "classification.json", {
        "note": "build_site.py が生成する派生メタデータ。直接編集せず taxonomy.json / overrides.json を修正してください。",
        "articles": {r["id"]: {
            "fingerprint": signatures[r["id"]],
            "topics": [{"id": t["id"], "basis": t["basis"], "keywords": t["keywords"]} for t in analysis["topics"][r["id"]]],
            "concepts": [{"id": c["id"], "count": c["count"], "in_title": c["in_title"]} for c in analysis["concepts"][r["id"]]],
        } for r in articles}}, compact=False)

    selected_editions = EditionStore(articles)
    policy = common.read_json(edition_pages.editions.POLICY, {"literary":[]})
    extracts = common.read_json(edition_tracks.SELECTION, {})
    progress = {}
    pending_english = common.read_json(common.META / "edition-english-state.json", {})

    # ---------- articles
    for position, r in enumerate(articles):
        a = "../../"
        nid = r["id"]
        permalink = base_url() + f"articles/{nid}/"
        canonical = r["source_url"] if CFG["canonical"] == "note" else permalink
        body_html = r["html"].replace(f'src="{MEDIA_SCHEME}', f'src="{a}media/').replace('href="archive-media:', f'href="{a}media/')
        t_list = [topics[t["id"]] for t in analysis["topics"][nid]]
        c_list = [concepts[c["id"]] for c in analysis["concepts"][nid]]
        toc_items = [h for h in r["headings"] if h["level"] in (1, 2, 3)]
        toc = ""
        if len(toc_items) >= 2:
            toc = (f'<nav class="ka-toc" aria-labelledby="toc-h"><h2 id="toc-h">{T("目次", "Contents")}</h2><ol>' +
                   "".join(f'<li class="l{h["level"]}"><a href="#{E(h["id"])}">{E(h["text"])}</a></li>' for h in toc_items) + "</ol></nav>")
        updated = ""
        if r["modified_local"][:16] != r["published_local"][:16]:
            updated = f' · {T("更新", "Updated")} <time datetime="{E(r["modified_local"])}">{stamp(r["modified_local"])}</time>'
        cite = f'{CFG["author"]["name"]}「{r["title"]}」Jinn Project Knowledge Archive, {local_date(r)}. {permalink} （初出: {r["source_url"]}）'

        rel_items = []
        for rel in analysis["related"][nid]:
            other = by_id[rel["id"]]
            why = []
            if rel["links_to"]:
                why.append(T("本文からリンク", "linked from this text"))
            if rel["linked_from"]:
                why.append(T("この記事を参照", "links to this article"))
            if rel["concepts"]:
                names = "、".join(E(concepts[c]["ja"]) for c in rel["concepts"])
                names_en = ", ".join(E(concepts[c]["en"]) for c in rel["concepts"])
                why.append(T(f"共有概念: {names}", f"shared concepts: {names_en}"))
            rel_items.append(article_item(other, a, f' · <span class="ka-why">{" / ".join(why)}</span>'))
        related = f'<section aria-labelledby="rel-h"><h2 id="rel-h">{T("関連記事", "Related articles")}</h2><p class="ka-note">{T("関連は本文中のリンクと共有概念から機械的に算出し、根拠を併記しています。", "Relations are computed from links in the text and shared concepts; the basis is shown.")}</p><ul class="ka-list">{"".join(rel_items)}</ul></section>' if rel_items else ""

        paper_items = []
        for link in analysis["papers"][nid]:
            p = paper_by_id[link["id"]]
            if link["basis"] == "cited":
                why = T("本文で言及", "cited in the text")
            elif link["basis"] == "manual":
                why = E(link.get("reason") or "") or T("著者による関連付け", "linked by the author")
            else:
                why = T("概念の一致による候補: " + "、".join(E(concepts[c]["ja"]) for c in link["concepts"]),
                        "candidate by shared concepts: " + ", ".join(E(concepts[c]["en"]) for c in link["concepts"]))
            url = "https://doi.org/" + p["doi"] if p.get("doi") else p.get("url", "")
            paper_items.append(f'<li><a href="{E(url)}" rel="noopener noreferrer" target="_blank" lang="en">{E(p["title"])}</a><span class="ka-meta">{E(p.get("date", ""))} · <span class="ka-why">{why}</span></span></li>')
        song_items = []
        for link in analysis["songs"][nid]:
            why = T("本文に曲名の記載", "title appears in the text") if link["basis"] == "title_in_text" else (E(link.get("reason") or "") or T("著者による関連付け", "linked by the author"))
            song_items.append(f'<li><a href="{E(songs.get("listen", ""))}" rel="noopener noreferrer" target="_blank">{E(link["title"])}</a><span class="ka-meta">Music Archive · <span class="ka-why">{why}</span></span></li>')
        works = ""
        if paper_items or song_items:
            works = f'<section aria-labelledby="works-h"><h2 id="works-h">{T("関連する論文・楽曲", "Related papers and songs")}</h2><ul class="ka-list">{"".join(paper_items + song_items)}</ul></section>'

        prev_next = '<nav class="ka-prevnext" aria-label="Chronological">'
        if position > 0:
            prev_next += f'<a rel="prev" href="{a}articles/{articles[position - 1]["id"]}/"><span>{T("前の記事", "Earlier")}</span>{E(articles[position - 1]["title"])}</a>'
        if position + 1 < len(articles):
            prev_next += f'<a rel="next" href="{a}articles/{articles[position + 1]["id"]}/"><span>{T("次の記事", "Later")}</span>{E(articles[position + 1]["title"])}</a>'
        prev_next += "</nav>"

        image = site + CFG["archive_path"] + "media/" + r["images"][0] if r["images"] else None
        ld = {"@context": "https://schema.org", "@type": "Article", "@id": permalink, "mainEntityOfPage": permalink, "url": permalink,
              "headline": r["title"], "datePublished": r["published_local"], "dateModified": r["modified_local"], "inLanguage": "ja",
              "author": {"@type": "Person", "name": CFG["author"]["name"], "url": CFG["author"]["url"]},
              "publisher": org, "isPartOf": {"@type": "CollectionPage", "@id": base_url(), "name": "Jinn Project Knowledge Archive"},
              "sameAs": r["source_url"], "keywords": [t["ja"] for t in t_list] + [c["ja"] for c in c_list]}
        first = f'<a href="{E(r["source_url"])}" rel="noopener noreferrer" target="_blank">{T("noteの元記事", "Original on note")} ↗</a>'
        if r.get("managed"):
            first = "Jinn Project Knowledge Archive"
            ld.pop("sameAs", None)
            cite = cite.split(" （初出: ")[0]
        if image:
            ld["image"] = image
        body = f"""<nav class="ka-crumbs" aria-label="Breadcrumb"><a href="{a}">Knowledge Archive</a> / <a href="{a}timeline/{local_date(r)[:4]}/#m{local_date(r)[5:7]}">{local_date(r)[:7]}</a></nav>
<article class="ka-article">
<header><h1>{E(r["title"])}</h1>
<p class="ka-meta">{T("公開", "Published")} <time datetime="{E(r["published_local"])}">{stamp(r["published_local"])}</time>{updated} · {E(CFG["author"]["name"])}</p>
<p class="ka-chips">{chips(t_list, a, "topics")}</p></header>
{toc}
<div class="ka-body" id="article-body">{body_html}</div>
</article>
<aside class="ka-after">
<section class="ka-record" aria-labelledby="rec-h"><h2 id="rec-h">{T("この記事の記録", "Record")}</h2>
<dl><dt>{T("永続URL", "Permanent URL")}</dt><dd><a href="{E(permalink)}">{E(permalink)}</a></dd>
<dt>{T("初出", "First published")}</dt><dd>{first}</dd>
<dt>{T("記事ID", "Article ID")}</dt><dd><code>{nid}</code></dd>
<dt>{T("引用", "Cite")}</dt><dd><span id="cite-text">{E(cite)}</span> <button type="button" class="ka-btn" data-copy="#cite-text" data-done-ja="コピーしました" data-done-en="Copied">{T("引用情報をコピー", "Copy citation")}</button></dd></dl>
<p class="ka-note">{T("本文は原文のまま収録しています。テーマと概念は後から付与した分類で、原文の一部ではありません。", "The text is preserved as written. Topics and concepts are classification added afterwards, not part of the text.")}</p>
{f'<p class="ka-chips"><span class="ka-label">{T("概念", "Concepts")}</span>{chips(c_list, a, "map")}</p>' if c_list else ""}</section>
{related}{works}{prev_next}</aside>"""
        extra_head = ""
        prior = pending_english.get(nid, {})
        english = selected_editions[nid]["review"] if nid in selected_editions else (
            prior["status"] if prior.get("hash") == r["source_hash"] else "pending")
        progress[nid], track_links, extract = edition_tracks.render_article(
            sys.modules[__name__], r, analysis, taxonomy, english, policy, extracts, nid in selected_editions)
        body = body.replace("</header>", track_links + "</header>", 1)
        body = body.replace('<aside class="ka-after">', '<aside class="ka-after">' + extract, 1)
        if nid in selected_editions:
            body = body.replace("</header>", edition_pages.versions(nid, a, False) + "</header>", 1)
            extra_head = edition_pages.alternates(nid, base_url())
            ld["workTranslation"] = {"@type": "Article", "@id": base_url() + f"en/articles/{nid}/", "inLanguage": "en"}
        page(f"articles/{nid}/index.html", f'{r["title"]} · Jinn Project Knowledge Archive', excerpt(r["text"]) or r["title"], body,
             ld=ld, og_type="article", canonical=canonical, image=image, body_class="ka-article-page",
             head=extra_head + f'<meta property="article:published_time" content="{E(r["published_local"])}"><meta property="article:modified_time" content="{E(r["modified_local"])}">\n')

    # ---------- topics
    emit_json("data/edition-progress.json", progress)
    topic_members = {tid: [r for r in newest if any(t["id"] == tid for t in analysis["topics"][r["id"]])] for tid in topics}
    unclassified = [r for r in newest if not analysis["topics"][r["id"]]]
    cards = "".join(f'<li><a href="{t["id"]}/"><strong>{T(E(t["ja"]), E(t["en"]))}</strong><span class="ka-meta">{len(topic_members[t["id"]])} {T("記事", "articles")}</span></a></li>' for t in taxonomy["topics"])
    if unclassified:
        cards += f'<li><a href="unclassified/"><strong>{T("未分類", "Unclassified")}</strong><span class="ka-meta">{len(unclassified)} {T("記事", "articles")}</span></a></li>'
    intro = T("テーマは原文とは別に付与した分類です。1つの記事が複数のテーマに属します。件数順や人気順の序列はありません。", "Topics are classification added separately from the text. An article can belong to several. Nothing is ranked by popularity.")
    page("topics/index.html", "テーマ · Jinn Project Knowledge Archive", "Jinn Project Knowledge Archiveの記事をテーマ別に探す。", f'<h1>{T("テーマ", "Topics")}</h1><p class="ka-lead">{intro}</p><ul class="ka-cards">{cards}</ul>',
         ld={"@context": "https://schema.org", "@type": "CollectionPage", "url": base_url() + "topics/", "name": "テーマ", "inLanguage": "ja", "isPartOf": {"@id": site + "#website"}})
    for tid, members in list(topic_members.items()) + ([("unclassified", unclassified)] if unclassified else []):
        t = topics.get(tid, {"ja": "未分類", "en": "Unclassified", "id": "unclassified"})
        near = [c for c in taxonomy["concepts"] if tid in c["topics"] and analysis["concept_members"][c["id"]]]
        body = (f'<nav class="ka-crumbs"><a href="../../">Knowledge Archive</a> / <a href="../">{T("テーマ", "Topics")}</a></nav><h1>{T(E(t["ja"]), E(t["en"]))}</h1>'
                f'<p class="ka-lead">{len(members)} {T("記事（新しい順）", "articles, newest first")}</p>'
                + (f'<p class="ka-chips"><span class="ka-label">{T("関連概念", "Related concepts")}</span>{chips(near, "../../", "map")}</p>' if near else "")
                + f'<ul class="ka-list">{"".join(article_item(r, "../../") for r in members)}</ul>')
        page(f"topics/{tid}/index.html", f'{t["ja"]} · Jinn Project Knowledge Archive', f'テーマ「{t["ja"]}」に分類された記事 {len(members)} 件。', body,
             ld={"@context": "https://schema.org", "@type": "CollectionPage", "url": base_url() + f"topics/{tid}/", "name": t["ja"], "alternateName": t["en"], "inLanguage": "ja", "isPartOf": {"@id": site + "#website"}})

    # ---------- timeline
    years: dict[str, dict[str, list]] = {}
    for r in regular:
        years.setdefault(local_date(r)[:4], {}).setdefault(local_date(r)[5:7], []).append(r)
    months = sorted({local_date(r)[:7] for r in articles})
    peak = max((len(group) for year in years.values() for group in year.values()), default=1)
    rows = ""
    for year in sorted(years):
        bars = "".join(f'<a class="ka-bar" href="{year}/#m{m}" style="--h:{len(years[year][m]) / peak:.3f}" title="{year}-{m}: {len(years[year][m])}"><span>{int(m)}</span></a>' if m in years[year] else f'<span class="ka-bar ka-empty"><span>{int(m)}</span></span>' for m in (f"{i:02d}" for i in range(1, 13)))
        rows += f'<section class="ka-year"><h2><a href="{year}/">{year}</a> <span class="ka-meta">{sum(len(g) for g in years[year].values())} {T("記事", "articles")}</span></h2><div class="ka-bars" role="img" aria-label="{year}">{bars}</div></section>'
    ranked = sorted((c for c in taxonomy["concepts"] if analysis["concept_members"][c["id"]]), key=lambda c: (-len(analysis["concept_members"][c["id"]]), c["id"]))[:18]
    heat = ""
    if ranked and months:
        head = "".join(f'<th scope="col">{m[2:]}</th>' for m in months)
        for c in ranked:
            line = analysis["concept_timeline"][c["id"]]
            top = max(line.values())
            cells = "".join(f'<td style="--v:{line.get(m, 0) / top:.2f}" title="{m}: {line.get(m, 0)}">{line.get(m, "") or ""}</td>' for m in months)
            heat += f'<tr><th scope="row"><a href="../map/{c["id"]}/">{T(E(c["ja"]), E(c["en"]))}</a></th>{cells}</tr>'
        heat = f'<section aria-labelledby="heat-h"><h2 id="heat-h">{T("概念の時系列変遷", "Concepts over time")}</h2><p class="ka-note">{T("各月にその概念を扱った記事数。濃さは概念ごとの最大月に対する比です。", "Articles per month that work with each concept. Shade is relative to that concept’s busiest month.")}</p><div class="ka-scroll"><table class="ka-heat"><thead><tr><td></td>{head}</tr></thead><tbody>{heat}</tbody></table></div></section>'
    page("timeline/index.html", "年表 · Jinn Project Knowledge Archive", "Jinn Project Knowledge Archiveの記事を公開年月でたどる年表。", f'<h1>{T("年表", "Timeline")}</h1><p class="ka-lead">{T("公開日順の記録。年を選ぶと月ごとの記事一覧を開きます。", "The record in order of publication. Choose a year to list its articles by month.")}</p>{rows}{heat}',
         ld={"@context": "https://schema.org", "@type": "CollectionPage", "url": base_url() + "timeline/", "name": "年表", "inLanguage": "ja", "isPartOf": {"@id": site + "#website"}})
    for year, by_month in years.items():
        sections = "".join(f'<section id="m{m}"><h2>{year}-{m} <span class="ka-meta">{len(by_month[m])}</span></h2><ul class="ka-list">{"".join(article_item(r, "../../") for r in by_month[m])}</ul></section>' for m in sorted(by_month))
        jump = " ".join(f'<a class="ka-chip" href="../{y}/">{y}</a>' for y in sorted(years))
        page(f"timeline/{year}/index.html", f"{year}年 · Jinn Project Knowledge Archive", f"{year}年に公開された記事の一覧。", f'<nav class="ka-crumbs"><a href="../../">Knowledge Archive</a> / <a href="../">{T("年表", "Timeline")}</a></nav><h1>{year}</h1><p class="ka-chips">{jump}</p>{sections}',
             ld={"@context": "https://schema.org", "@type": "CollectionPage", "url": base_url() + f"timeline/{year}/", "name": f"{year}年", "inLanguage": "ja", "isPartOf": {"@id": site + "#website"}})

    # ---------- atlas (concept map)
    active = [c for c in taxonomy["concepts"] if analysis["concept_members"][c["id"]]]
    neighbours: dict[str, list[dict]] = {c["id"]: [] for c in active}
    for edge in analysis["concept_edges"]:
        neighbours[edge["a"]].append({"id": edge["b"], **edge})
        neighbours[edge["b"]].append({"id": edge["a"], **edge})
    for group in neighbours.values():
        group.sort(key=lambda e: (-e["jaccard"], e["id"]))
    drawn = {tuple(sorted((cid, e["id"]))): e for cid, group in neighbours.items() for e in group[:3]}
    drawn_edges = [{"a": pair[0], "b": pair[1], "jaccard": e["jaccard"], "articles": e["articles"]} for pair, e in sorted(drawn.items())]
    pos = layout([c["id"] for c in active], drawn_edges)
    biggest = max((len(analysis["concept_members"][c["id"]]) for c in active), default=1)
    svg_edges = "".join(f'<line x1="{pos[e["a"]][0]}" y1="{pos[e["a"]][1]}" x2="{pos[e["b"]][0]}" y2="{pos[e["b"]][1]}" stroke-width="{0.6 + e["jaccard"] * 4:.1f}"><title>{E(concepts[e["a"]]["ja"])} — {E(concepts[e["b"]]["ja"])}: {e["articles"]}</title></line>' for e in drawn_edges)
    svg_nodes = ""
    for c in active:
        count = len(analysis["concept_members"][c["id"]])
        radius = 5 + 15 * math.sqrt(count / biggest)
        x, y = pos[c["id"]]
        svg_nodes += (f'<a href="{c["id"]}/" class="t-{c["topics"][0]}"><circle cx="{x}" cy="{y}" r="{radius:.1f}"/>'
                      f'<text x="{x}" y="{y + radius + 13:.1f}" class="ja">{E(c["ja"])}</text><text x="{x}" y="{y + radius + 13:.1f}" class="en" lang="en">{E(c["en"].split(" (")[0])}</text><title>{E(c["ja"])} / {E(c["en"])}: {count}</title></a>')
    legend = "".join(f'<li class="t-{t["id"]}"><a href="../topics/{t["id"]}/">{T(E(t["ja"]), E(t["en"]))}</a></li>' for t in taxonomy["topics"] if any(c["topics"][0] == t["id"] for c in active))
    index_list = "".join(f'<li><a href="{c["id"]}/">{T(E(c["ja"]), E(c["en"]))}</a><span class="ka-meta">{len(analysis["concept_members"][c["id"]])}</span></li>' for c in sorted(active, key=lambda c: c["id"]))
    atlas_body = f"""<h1>{T("概念地図", "Knowledge Atlas")}</h1>
<p class="ka-lead">{T("記事を時系列の一覧ではなく、概念と概念の接続として読むための地図です。円は概念、線は同じ記事で併せて扱われた概念どうしの結びつき。円を選ぶと、その概念を扱う記事・論文・楽曲と時系列の変遷を開きます。", "A map for reading the archive as connections between concepts rather than a list of posts. Circles are concepts; lines join concepts worked through in the same articles. Choose a circle for its articles, papers, songs and change over time.")}</p>
<div class="ka-scroll"><svg class="ka-atlas" viewBox="0 0 1000 640" role="group" aria-label="Concept map"><g class="edges">{svg_edges}</g><g class="nodes">{svg_nodes}</g></svg></div>
<ul class="ka-legend">{legend}</ul>
<p class="ka-note">{T("接続は記事本文に現れる語から機械的に求めたもので、線の太さは共有記事の割合（Jaccard係数）です。語彙は archive/meta/taxonomy.json で管理し、修正できます。意味ベクトルによる探索は", "Connections are computed from terms in the article text; line weight is the share of articles in common (Jaccard). The vocabulary lives in archive/meta/taxonomy.json and can be corrected. For exploration by semantic vectors, see")} <a class="text-link" href="../../research/thoughtmap/index-ja.html">ThoughtMap</a>{T(" を参照してください。", ".")} <a class="text-link" href="../data/atlas.json">atlas.json</a></p>
<section aria-labelledby="ci-h"><h2 id="ci-h">{T("概念一覧", "All concepts")}</h2><ul class="ka-cols">{index_list}</ul></section>"""
    if selected_editions:
        atlas_body += '<p><a href="../en/glossary/">日英概念辞典 / Concept dictionary</a> · <a href="../en/guide/">思想系列・テーマ別読書ガイド / Reading guide</a></p>'
    page("map/index.html", "概念地図（Knowledge Atlas） · Jinn Project Knowledge Archive", "記事を概念と概念の接続として探索するJinn Project Knowledge Archiveの概念地図。", atlas_body,
         ld={"@context": "https://schema.org", "@type": "CollectionPage", "url": base_url() + "map/", "name": "概念地図", "alternateName": "Knowledge Atlas", "inLanguage": "ja", "isPartOf": {"@id": site + "#website"}}, body_class="ka-wide")

    if selected_editions:
        english_atlas = atlas_body.replace('../en/', '../').replace('../data/atlas.json', '../../data/atlas.json').replace(
            '../../research/thoughtmap/index-ja.html', '../../../research/thoughtmap/')
        for topic in taxonomy["topics"]:
            english_atlas = english_atlas.replace(f'../topics/{topic["id"]}/', f'../guide/#{topic["id"]}')
        page("en/map/index.html", "Knowledge Atlas · Jinn Project", "Explore concepts, connected articles, research and music.",
             english_atlas, lang="en", body_class="ka-wide", ld={"@context": "https://schema.org", "@type": "CollectionPage",
             "name": "Knowledge Atlas", "inLanguage": "en", "url": base_url() + "en/map/"})
    atlas_nodes, atlas_edges = [], []
    for c in active:
        cid = c["id"]
        members = analysis["concept_members"][cid]
        entry = {e_aid: next(e for e in analysis["concepts"][e_aid] if e["id"] == cid) for e_aid in members}
        line = analysis["concept_timeline"][cid]
        top = max(line.values())
        bars = "".join(f'<span class="ka-bar{"" if m in line else " ka-empty"}" style="--h:{line.get(m, 0) / top:.3f}" title="{m}: {line.get(m, 0)}"><span>{m[2:]}</span></span>' for m in months)
        items = "".join(article_item(by_id[aid], "../../", f' · <span class="ka-why">{T("本文", "in text")} {entry[aid]["count"]}{T("回", "×")}{" · " + T("題名に含む", "in title") if entry[aid]["in_title"] else ""}{" · " + T("著者指定", "set by the author") if entry[aid].get("manual") else ""}</span>') for aid in reversed(members))
        near = "".join(f'<li><a href="../{e["id"]}/">{T(E(concepts[e["id"]]["ja"]), E(concepts[e["id"]]["en"]))}</a><span class="ka-meta">{T("共有記事", "shared articles")} {e["articles"]}</span></li>' for e in neighbours[cid][:10])
        c_papers = [p for p in papers if cid in analysis["paper_concepts"][p["id"]]]
        paper_html = "".join(f'<li><a href="{E("https://doi.org/" + p["doi"] if p.get("doi") else p.get("url", ""))}" rel="noopener noreferrer" target="_blank" lang="en">{E(p["title"])}</a><span class="ka-meta">{E(p.get("date", ""))} · <span class="ka-why">{T("題名・キーワードに概念語", "concept term in title or keywords")}</span></span></li>' for p in c_papers)
        c_songs = analysis["concept_songs"][cid]
        song_html = "".join(f"<li>{E(s['title'])}</li>" for s in c_songs[:40])
        body = f"""<nav class="ka-crumbs"><a href="../../">Knowledge Archive</a> / <a href="../">{T("概念地図", "Atlas")}</a></nav>
<h1>{T(E(c["ja"]), E(c["en"]))}</h1>
<p class="ka-lead">{len(members)} {T("記事", "articles")} · {T("照合語", "matched terms")}: {E("、".join(c["aliases"]))}</p>
<p class="ka-chips"><span class="ka-label">{T("テーマ", "Topics")}</span>{chips([topics[t] for t in c["topics"]], "../../", "topics")}</p>
<section aria-labelledby="tl-h"><h2 id="tl-h">{T("時系列の変遷", "Over time")}</h2><div class="ka-bars ka-months" role="img" aria-label="timeline">{bars}</div></section>
{f'<section aria-labelledby="nc-h"><h2 id="nc-h">{T("接続する概念", "Connected concepts")}</h2><ul class="ka-cols">{near}</ul></section>' if near else ""}
<section aria-labelledby="ar-h"><h2 id="ar-h">{T("記事", "Articles")}</h2><ul class="ka-list">{items}</ul></section>
{f'<section aria-labelledby="pp-h"><h2 id="pp-h">{T("研究論文", "Research papers")}</h2><ul class="ka-list">{paper_html}</ul></section>' if paper_html else ""}
{f'<section aria-labelledby="sg-h"><h2 id="sg-h">{T("楽曲", "Songs")}</h2><p class="ka-note">{T("曲名に概念語を含む録音（", "Recordings whose title contains a concept term (")}<a class="text-link" href="{E(songs.get("listen", ""))}" rel="noopener noreferrer" target="_blank">Music Archive</a>{T("）。", ").")} {len(c_songs)}</p><ul class="ka-cols">{song_html}</ul></section>' if song_html else ""}"""
        page(f"map/{cid}/index.html", f'{c["ja"]} · 概念地図 · Jinn Project Knowledge Archive', f'概念「{c["ja"]}」を扱う記事 {len(members)} 件と、接続する概念・論文・楽曲。', body,
             ld={"@context": "https://schema.org", "@type": "DefinedTerm", "@id": base_url() + f"map/{cid}/", "url": base_url() + f"map/{cid}/", "name": c["ja"], "alternateName": c["en"], "inDefinedTermSet": base_url() + "map/"})
        if selected_editions:
            english_items = "".join(article_item(dict(by_id[aid], title=selected_editions[aid]["en"][0]), "../../")
                if aid in selected_editions else article_item(by_id[aid], "../../../") for aid in reversed(members))
            english_body = body.replace(items, english_items).replace("?lang=ja", "?lang=en")
            for topic in c["topics"]:
                english_body = english_body.replace(f'../../topics/{topic}/', f'../../guide/#{topic}')
            page(f"en/map/{cid}/index.html", c["en"] + " · Knowledge Atlas", "Articles and related works about " + c["en"],
                 english_body, lang="en", ld={"@context": "https://schema.org", "@type": "DefinedTerm", "name": c["en"],
                 "alternateName": c["ja"], "inDefinedTermSet": base_url() + "en/map/"})
        atlas_nodes.append({"id": "concept:" + cid, "type": "concept", "ja": c["ja"], "en": c["en"], "topics": c["topics"], "x": pos[cid][0], "y": pos[cid][1], "timeline": line})
        atlas_edges += [{"source": "article:" + aid, "target": "concept:" + cid, "type": "discusses", "evidence": {"count": entry[aid]["count"], "in_title": entry[aid]["in_title"], "terms": entry[aid]["terms"]}} for aid in members]
        atlas_edges += [{"source": "paper:" + p["id"], "target": "concept:" + cid, "type": "paper_term", "evidence": "concept term in title or keywords"} for p in c_papers]
        atlas_edges += [{"source": "song:" + s["id"], "target": "concept:" + cid, "type": "song_title_term", "evidence": "concept term in song title"} for s in c_songs]
    atlas_nodes += [{"id": "article:" + r["id"], "type": "article", "title": r["title"], "date": local_date(r), "url": base_url() + f"articles/{r['id']}/", "topics": [t["id"] for t in analysis["topics"][r["id"]]]} for r in articles]
    used_papers = {e["source"] for e in atlas_edges if e["source"].startswith("paper:")} | {"paper:" + l["id"] for r in articles for l in analysis["papers"][r["id"]]}
    atlas_nodes += [{"id": "paper:" + p["id"], "type": "paper", "title": p["title"], "date": p.get("date"), "doi": p.get("doi")} for p in papers if "paper:" + p["id"] in used_papers]
    used_songs = {e["source"] for e in atlas_edges if e["source"].startswith("song:")} | {"song:" + l["id"] for r in articles for l in analysis["songs"][r["id"]]}
    atlas_nodes += [{"id": "song:" + s["id"], "type": "song", "title": s["title"]} for s in songs.get("tracks", []) if "song:" + s["id"] in used_songs]
    atlas_edges += [{"source": "concept:" + e["a"], "target": "concept:" + e["b"], "type": "co_occurs", "evidence": {"articles": e["articles"], "jaccard": e["jaccard"]}} for e in analysis["concept_edges"]]
    for r in articles:
        atlas_edges += [{"source": "article:" + r["id"], "target": "article:" + o, "type": "links_to", "evidence": "link in the text"} for o in analysis["links_out"][r["id"]]]
        atlas_edges += [{"source": "article:" + r["id"], "target": "paper:" + l["id"], "type": "paper_" + l["basis"], "evidence": l.get("reason") or l.get("concepts")} for l in analysis["papers"][r["id"]]]
        atlas_edges += [{"source": "article:" + r["id"], "target": "song:" + l["id"], "type": "song_" + l["basis"], "evidence": l.get("reason") or l["title"]} for l in analysis["songs"][r["id"]]]
    emit_json("data/atlas.json", {"version": 1, "generator": "archive/tools/build_site.py", "topics": [{"id": t["id"], "ja": t["ja"], "en": t["en"]} for t in taxonomy["topics"]], "nodes": atlas_nodes, "edges": atlas_edges})
    # Consumers compare these publication keys locally. No private submission metadata.
    changes = [
        {"article_id": r["id"], "updated_at": r["modified"], "source_hash": r["source_hash"],
         "url": base_url() + "articles/" + r["id"] + "/"}
        for r in articles if r.get("managed") == "markdown"
    ]
    if changes:
        emit_json("data/thoughtmap-updates.json", {"version": 1, "articles": changes})
    relation_edges = edition_pages.publish_relations(sys.modules[__name__], articles)

    # ---------- search
    stats = build_search(articles, analysis, taxonomy)
    topic_options = "".join(f'<option value="{i}" data-ja="{E(t["ja"])}" data-en="{E(t["en"])}">{E(t["ja"])}</option>' for i, t in enumerate(taxonomy["topics"]))
    year_options = "".join(f'<option value="{y}">{y}</option>' for y in sorted(years, reverse=True))
    search_body = f"""<h1>{T("検索", "Search")}</h1>
<form class="ka-search" role="search" action="./" method="get"><label class="sr-only" for="q">{T("検索語", "Search terms")}</label>
<input id="q" name="q" type="search" autocomplete="off" placeholder="構成者　capitalism　資本主義 AI" required>
<button class="ka-btn" type="submit">{T("検索", "Search")}</button>
<label>{T("記事版", "Edition")} <select id="f-edition" name="edition"><option value="original" data-ja="日本語原文" data-en="Japanese original">日本語原文</option><option value="formatted" data-ja="日本語体裁整理版" data-en="Japanese formatted text">日本語体裁整理版</option><option value="edited" data-ja="日本語推敲版" data-en="Japanese edited text">日本語推敲版</option><option value="english" data-ja="英語全文" data-en="Full English translation">英語全文</option><option value="abstract" data-ja="英語要旨" data-en="English abstract">英語要旨</option></select></label>
<label>{T("テーマ", "Topic")} <select id="f-topic" name="topic"><option value="" data-ja="すべて" data-en="All">すべて</option>{topic_options}</select></label>
<label>{T("年", "Year")} <select id="f-year" name="year"><option value="" data-ja="すべて" data-en="All">すべて</option>{year_options}</select></label></form>
<p class="ka-note">{T("題名・本文・テーマ・概念を日本語と英語で全文検索します。空白で区切ると AND 検索。結果は公開日の新しい順で、人気による並べ替えはありません。", "Full-text search over titles, text, topics and concepts in Japanese and English. Separate words with spaces for AND. Results are newest first; nothing is ordered by popularity.")}</p>
<p id="search-status" role="status" aria-live="polite"></p><ol id="search-results" class="ka-list ka-results"></ol>
<button id="search-more" class="ka-btn" type="button" hidden>{T("さらに表示", "Show more")}</button>
<noscript><p>{T("検索にはJavaScriptが必要です。テーマ・年表からも記事を探せます。", "Search needs JavaScript. You can also browse by topic or timeline.")}</p></noscript>"""
    page("search/index.html", "検索 · Jinn Project Knowledge Archive", "Jinn Project Knowledge Archiveの全文検索。題名・本文・テーマ・概念を日本語と英語で検索できます。", search_body, scripts=("search.js",),
         ld={"@context": "https://schema.org", "@type": "SearchResultsPage", "url": base_url() + "search/", "name": "検索", "inLanguage": "ja", "isPartOf": {"@id": site + "#website"}})

    # ---------- home
    first, last = (local_date(regular[0]), local_date(regular[-1])) if regular else ("", "")
    home = f"""<section class="ka-hero"><p class="kicker"><i aria-hidden="true"></i>Jinn Project</p><h1>Knowledge Archive</h1>
<p class="ka-lead">{T("Jinn Projectの文章・思想・研究を収蔵する公開アーカイブです。記事の原文と承認済みの英訳を収録し、テーマ、年表、概念地図、全文検索からたどれます。広告、ランキング、ログインはありません。", "The open archive of Jinn Project’s writing, thought and research. Originals and approved translations can be reached by topic, timeline, concept map and full-text search. No ads, no rankings, no login.")}</p>
<form class="ka-search" role="search" action="search/" method="get"><label class="sr-only" for="q">{T("検索語", "Search terms")}</label><input id="q" name="q" type="search" placeholder="構成者　capitalism　資本主義 AI"><button class="ka-btn" type="submit">{T("検索", "Search")}</button></form>
<dl class="ka-figures"><div><dt>{T("収蔵記事", "Articles")}</dt><dd>{len(regular)}</dd></div><div><dt>{T("収録期間", "Period")}</dt><dd>{first} — {last}</dd></div><div><dt>{T("テーマ", "Topics")}</dt><dd>{sum(1 for m in topic_members.values() if m)}</dd></div><div><dt>{T("概念", "Concepts")}</dt><dd>{len(active)}</dd></div></dl></section>
<section aria-labelledby="doors-h"><h2 id="doors-h">{T("たどり方", "Ways in")}</h2><ul class="ka-cards">
<li><a href="topics/"><strong>{T("テーマ", "Topics")}</strong><span class="ka-meta">{T("13の領域から読む", "Read by field")}</span></a></li>
<li><a href="timeline/"><strong>{T("年表", "Timeline")}</strong><span class="ka-meta">{T("公開順と概念の変遷", "In order, with concepts over time")}</span></a></li>
<li><a href="map/"><strong>{T("概念地図", "Knowledge Atlas")}</strong><span class="ka-meta">{T("概念と概念の接続", "Connections between concepts")}</span></a></li>
<li><a href="search/"><strong>{T("全文検索", "Full-text search")}</strong><span class="ka-meta">{T("日本語・英語", "Japanese and English")}</span></a></li></ul></section>
<section aria-labelledby="topics-h"><h2 id="topics-h">{T("テーマ", "Topics")}</h2><p class="ka-chips">{"".join(f'<a class="ka-chip" href="topics/{t["id"]}/">{T(E(t["ja"]), E(t["en"]))} <small>{len(topic_members[t["id"]])}</small></a>' for t in taxonomy["topics"])}</p></section>
<section aria-labelledby="new-h"><h2 id="new-h">{T("新しく収蔵した記事", "Recently added")}</h2><ul class="ka-list">{"".join(article_item(r, "") for r in newest[:10])}</ul><p><a class="text-link" href="timeline/">{T("すべての記事を年表で見る", "See every article in the timeline")}</a></p></section>
<section aria-labelledby="links-h"><h2 id="links-h">{T("Jinn Projectの他の収蔵", "Other Jinn Project collections")}</h2><ul class="ka-cards">
<li><a href="../research/publications/index-ja.html"><strong>{T("研究資料一覧", "Research records")}</strong><span class="ka-meta">{T("論文・データセット（DOI）", "Papers and datasets (DOI)")}</span></a></li>
<li><a href="https://portfolio.jinn-project.com/music/?lang=ja" rel="noopener noreferrer"><strong>Music Archive</strong><span class="ka-meta">{T("録音と歌詞", "Recordings and lyrics")}</span></a></li>
<li><a href="../research/thoughtmap/index-ja.html"><strong>ThoughtMap</strong><span class="ka-meta">{T("意味から探す思考地図", "A map searched by meaning")}</span></a></li>
<li><a href="https://rights.jinn-project.com/" rel="noopener noreferrer"><strong>Jinn Rights</strong><span class="ka-meta">{T("権利と許諾の基盤", "Rights and licensing")}</span></a></li></ul></section>"""
    if selected_editions:
        home = home.replace("</h1>", '</h1><p><a class="ka-chip" href="en/">日本語整理版・英訳 / English editions</a></p>', 1)
        edition_pages.render(sys.modules[__name__], articles, selected_editions, taxonomy, analysis, search_body, org, relation_edges, progress, fiction_ids=fiction_ids)
    page("index.html", "Knowledge Archive — 文章・思想・研究のアーカイブ · Jinn Project", "Jinn Projectの文章・思想・研究を原文のまま収蔵する公開アーカイブ。テーマ、年表、概念地図、日本語・英語の全文検索に対応。", home,
         ld={"@context": "https://schema.org", "@type": "CollectionPage", "@id": base_url(), "url": base_url(), "name": "Jinn Project Knowledge Archive", "description": "Jinn Projectの文章・思想・研究を原文のまま収蔵する公開アーカイブ。", "inLanguage": "ja", "publisher": org, "isPartOf": {"@id": site + "#website"}})

    # ---------- RSS
    feed_items = ""
    for r in newest[: CFG["feed_items"]]:
        link = base_url() + f"articles/{r['id']}/"
        when = format_datetime(dt.datetime.fromisoformat(r["published_local"]))
        feed_items += f"<item><title>{E(r['title'])}</title><link>{link}</link><guid isPermaLink=\"true\">{link}</guid><pubDate>{when}</pubDate><description>{E(excerpt(r['text'], 200))}</description></item>\n"
    built = format_datetime(dt.datetime.fromisoformat(newest[0]["modified_local"])) if newest else ""
    emit("feed.xml", f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>
<title>Jinn Project Knowledge Archive</title><link>{base_url()}</link><description>Jinn Projectの文章・思想・研究のアーカイブ。</description><language>ja</language>
<atom:link href="{base_url()}feed.xml" rel="self" type="application/rss+xml"/>{f"<lastBuildDate>{built}</lastBuildDate>" if built else ""}
{feed_items}</channel></rss>
""")

    # ---------- remove stale generated files (never touches assets/ or media/)
    keep_dirs = {common.OUT / "assets", common.MEDIA}
    removed = 0
    for path in sorted(common.OUT.rglob("*"), reverse=True):
        if any(k == path or k in path.parents for k in keep_dirs):
            continue
        if path.is_file() and path not in WRITTEN:
            path.unlink(); removed += 1
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    out_bytes = sum(p.stat().st_size for p in common.OUT.rglob("*") if p.is_file())
    report = {"articles": len(articles), "pages": sum(1 for p in WRITTEN if p.suffix == ".html"), "stale_removed": removed,
              "unclassified": len(unclassified), "concepts_active": len(active), "search": stats, "output_bytes": out_bytes,
              "media_files": sum(1 for p in common.MEDIA.glob("*") if p.is_file()) if common.MEDIA.exists() else 0}
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
