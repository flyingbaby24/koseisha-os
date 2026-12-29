"""Render derived editions from local records; the public server does no inference."""

import datetime as dt
import html
import logging
from email.utils import format_datetime
from urllib.parse import quote
import common
import editions
import edition_tracks as tracks
import edition_direct as direct
from edition_certify import publishable

E = lambda s: html.escape(str(s), quote=True)
REVIEW = {
    "machine": ("機械検証・著者未確認", "Machine checked · author review pending"),
    "quality": ("品質確認済み・著者未確認", "Quality checked · author review pending"),
    "owner": ("Owner確認済み", "Owner approved"),
}


def translation_note(item):
    cells = []
    for table in item.get("tables", []):
        head = "".join(f'<th scope="col">{E(h)}</th>' for h in table["headers"])
        rows = "".join(
            "<tr>" + "".join(f"<td>{E(value)}</td>" for value in row) + "</tr>"
            for row in table["rows"]
        )
        cells.append(f'<table><caption>{E(table["caption"])}</caption>'
                     f'<thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>')
    tables = '<div class="ka-body">' + "".join(cells) + "</div>" if cells else ""
    return f'<li><a href="#{E(item["id"])}">Parallel passage</a> · {E(item["text"])}{tables}</li>'


def load(records):
    selected = legacy_editions(records)
    for record in records:
        nid = record["id"]
        edition = direct.publication(record, selected.get(nid))
        if edition:
            selected[nid] = edition
    return selected


def legacy_editions(records):
    selected = {}
    receipts = common.read_json(common.META / "edition-english-receipts.json", {})
    for r in records:
        try:
            candidate = direct.published(r)
            if candidate:
                selected[r["id"]] = {
                    "direct": candidate,
                    "en": [candidate["title"]]
                    + [x["en"] for x in candidate["segments"][1:]],
                    "metadata": {"summary_en": ""},
                    "review": candidate["state"],
                }
                continue
            d = common.read_json(editions.EDITIONS / (r["id"] + ".json"))
            if (
                d
                and d.get("source_hash") == r["source_hash"]
                and receipts.get(r["id"]) == english_digest(d)
            ):
                selected[r["id"]] = d
            elif publishable(r, d) and not editions.checks(r, d):
                selected[r["id"]] = d
        except (ValueError, KeyError, TypeError, IndexError):
            logging.warning("Skipping invalid derived edition %s", r["id"])
    return selected


def english_digest(d):
    # The published English body, attribution, approval and parallel source are bound independently.
    return editions.digest(
        [
            d["id"],
            d["source_hash"],
            d["en"],
            d["model"],
            d["review"],
            d["literary"],
            d["notes"],
            d["glossary"],
            d["metadata"]["summary_en"],
            {
                k: d["metadata"][k]
                for k in ("topic", "question", "points", "conclusion")
            },
            [(s["id"], s["source"], s["en"]) for s in d["segments"]],
            d["quality_gate"]["independent"],
            d["quality_gate"].get("editorial_reviewer"),
        ]
    )


def versions(nid, root, polished=True):
    edit = (
        f'<a class="ka-chip" lang="ja" href="{root}articles/{nid}/edited/">日本語整理版</a>'
        if polished
        else ""
    )
    return (
        f'<nav class="ka-chips ka-versions" aria-label="Article editions">'
        f'<a class="ka-chip" lang="ja" href="{root}articles/{nid}/">日本語原文</a>'
        f"{edit}"
        f'<a class="ka-chip" lang="en" href="{root}en/articles/{nid}/">English Translation</a>'
        f'<a class="ka-chip" href="{root}en/articles/{nid}/#parallel">日英対照 / Parallel text</a></nav>'
    )


def alternates(nid, base):
    return "".join(
        f'<link rel="alternate" hreflang="{lang}" href="{url}">'
        for lang, url in (
            ("ja", base + f"articles/{nid}/"),
            ("en", base + f"en/articles/{nid}/"),
            ("x-default", base + f"articles/{nid}/"),
        )
    )


def publish_relations(b, records):
    by_id = {r["id"]: r for r in records}
    graph = common.read_json(common.CONTENT / "edition-relations.json", {"edges": []})
    edges = [
        e
        for e in graph["edges"]
        if all(
            by_id.get(e[k], {}).get("source_hash") == e[k + "_hash"]
            for k in ("source", "target")
        )
    ]
    atlas = common.read_json(common.OUT / "data" / "atlas.json")
    for e in edges:
        evidence = {
            "source_slot": e["source_slot"],
            "target_slot": e["target_slot"],
            "reason": e["reason"],
            "review": e["review"],
            "model": graph.get("model"),
        }
        atlas["edges"].append(
            {
                "source": "article:" + e["source"],
                "target": "article:" + e["target"],
                "type": e["type"],
                "evidence": evidence,
            }
        )
    b.emit_json("data/atlas.json", atlas)
    b.emit_json("data/edition-relations.json", dict(graph, edges=edges))
    return edges


def render(b, records, selected, taxonomy, analysis, search_body, org, edges, progress, *, fiction_ids=()):
    import edition_abstracts as abstracts

    base = b.base_url()
    by_id = {r["id"]: r for r in records}
    english = []
    newest = [r for r in reversed(records) if r["id"] in selected]

    def links(rows, prefix):
        return (
            '<ul class="ka-list">'
            + "".join(
                f'<li><a href="{prefix}articles/{r["id"]}/">{E(selected[r["id"]]["en"][0])}</a> <time>{r["published"][:10]}</time></li>'
                for r in rows
            )
            + "</ul>"
        )

    for r in newest:
        nid = r["id"]
        d = selected[nid]
        meta = d["metadata"]
        url = base + f"articles/{nid}/"
        english.append(dict(r, title=d["en"][0], text="\n".join(d["en"][1:])))
        if "direct" in d:
            entry = d["direct"]
            paired = "".join(
                f'<div id="{E(s["id"])}">' + "".join(f'<span id="{E(a)}"></span>' for a in s.get("aliases", []))
                + f'<p lang="ja">{E(s["source"])}</p><p lang="en">{E(s["en"])}</p></div>'
                for s in entry["segments"]
            )
            body = entry["markup"].replace(
                'src="archive-media:', 'src="../../../media/'
            )
            body = body.replace('href="archive-media:', 'href="../../../media/')
            description = meta.get("summary_en") or entry["title"]
            abstract = ""
            if d.get("excerpts"):
                abstract = '<section><h2>Abstract</h2>' + "".join(
                    f"<blockquote>{E(excerpt)}</blockquote>" for excerpt in d["excerpts"]
                ) + "</section>"
            annotations = ""
            if entry.get("notes"):
                annotations = '<aside><h2>Translation notes</h2><ul>' + "".join(
                    translation_note(item)
                    for item in entry["notes"]
                ) + '</ul></aside>'
            note = (
                "Source compared by AI editor · author review pending"
                if d["review"] == "quality"
                else REVIEW[d["review"]][1]
            )
            _, polished = tracks.checked_polish(r)
            b.page(
                f"en/articles/{nid}/index.html",
                entry["title"],
                description,
                f'<article class="ka-article"><header><h1>{E(entry["title"])}</h1><p>AI-assisted English translation · {E(note)}</p></header>{versions(nid, "../../../", polished is not None)}{abstract}<div class="ka-body" id="article-body">{body}</div>{annotations}<details id="parallel"><summary>日英対照 / Parallel text</summary><div class="ka-parallel">{paired}</div></details></article>',
                lang="en",
                og_type="article",
                head=alternates(nid, base),
                ld={
                    "@context": "https://schema.org",
                    "@type": "Article",
                    "headline": entry["title"],
                    "description": description,
                    "author": {"@type": "Person", "name": b.CFG["author"]["name"]},
                    "datePublished": r["published"],
                    "dateModified": r["modified"],
                    "mainEntityOfPage": base + f"en/articles/{nid}/",
                    "inLanguage": "en",
                    "translationOfWork": {"@id": url},
                },
            )
            if not d.get("prior_edition"):
                continue
            d = d["prior_edition"]
            meta = d["metadata"]
        for lang, rel in (
            ("en", f"en/articles/{nid}/"),
            ("ja", f"articles/{nid}/edited/"),
        ):
            is_en = lang == "en"
            if is_en and "direct" in selected[nid]:
                continue
            ja_review, ja = tracks.checked_polish(r)
            if not is_en and (
                ja is None or ja != d.get("ja") or ja_review != d["review"]
            ):
                continue
            title = d[lang][0]
            desc = meta["summary_" + lang]
            intro = (
                "AI-assisted English translation"
                if is_en
                else "AI支援による日本語整理版"
            )
            noted = REVIEW[d["review"]][int(is_en)]
            if (
                d["review"] == "quality"
                and d["quality_gate"].get("editorial_reviewer") == "Codex"
            ):
                noted = (
                    "AIによる原文対照済み・著者未確認",
                    "Source compared by AI editor · author review pending",
                )[int(is_en)]
            outline = ""
            for k, labels in (
                ("topic", ("主題", "Subject")),
                ("question", ("問題提起", "Questions")),
                ("points", ("主要論点", "Key passages")),
                ("conclusion", ("結論", "Conclusion")),
            ):
                if meta[k]:
                    outline += (
                        f"<h3>{labels[int(is_en)]}</h3><ul>"
                        + "".join(f"<li>{E(d[lang][i])}</li>" for i in meta[k])
                        + "</ul>"
                    )
            compare = (
                '<details id="parallel"><summary>日英対照 / Parallel text</summary><div class="ka-parallel">'
                + "".join(
                    f'<div id="{E(x["id"])}"><p lang="ja">{E(x["source"])}</p><p lang="en">{E(x["en"])}</p></div>'
                    for x in d["segments"]
                )
                + "</div></details>"
            )
            notes = "".join(
                f"<p>{E(n)}</p>" for n in d.get("notes", []) if isinstance(n, str)
            )
            if notes:
                notes = (
                    "<aside><h2>翻訳注 / Translator’s notes</h2>" + notes + "</aside>"
                )
            terms = " · ".join(E(v if is_en else k) for k, v in d["glossary"].items())
            public = f'''<article class="ka-article"><header><p class="ka-meta">{intro} · {noted}</p><h1>{E(title)}</h1>
<p>{E(b.CFG["author"]["name"])} · <time datetime="{E(r["published"])}">{r["published"][:10]}</time></p></header>
{versions(nid, "../../../", ja is not None)}<section><h2>{"Abstract" if is_en else "要旨"}</h2><p>{E(desc)}</p></section>
<div id="article-body" class="ka-body" lang="{lang}">{editions.body(r, d[lang], "../../../", lang, literary=d["literary"])}</div>{notes}
<details><summary>{"Reading notes" if is_en else "論旨を読む"}</summary>{outline}<p>{terms}</p></details>{compare}
<p><a href="../../../en/glossary/">概念辞典 / Concept dictionary</a> · <a href="../../../en/guide/">思想系列 / Reading guide</a> · <a href="{E(r["source_url"])}">{"Archive" if r.get("managed") else "note"}</a></p></article>'''
            ld = {
                "@context": "https://schema.org",
                "@type": "Article",
                "headline": title,
                "url": base + rel,
                "description": desc,
                "author": {"@type": "Person", "name": b.CFG["author"]["name"]},
                "publisher": org,
                "inLanguage": lang,
                "datePublished": r["published"],
                "isBasedOn": {"@id": url},
                "mainEntityOfPage": base + rel,
            }
            if is_en:
                ld["translationOfWork"] = {
                    "@type": "Article",
                    "@id": url,
                    "inLanguage": "ja",
                }
            b.page(
                rel + "index.html",
                title + " · Jinn Knowledge Archive",
                desc,
                public,
                ld=ld,
                lang=lang,
                head=alternates(nid, base) if is_en else "",
                og_type="article",
            )

    def collection(rel, title, body):
        b.page(
            "en/" + rel + "index.html",
            title + " · Knowledge Archive",
            title,
            body,
            lang="en",
            ld={
                "@context": "https://schema.org",
                "@type": "CollectionPage",
                "name": title,
                "inLanguage": "en",
                "url": base + "en/" + rel,
            },
        )

    summaries = []
    edited = []
    summary_links = []
    for r in reversed(records):
        nid = r["id"]
        _, polish = tracks.checked_polish(r)
        if polish:
            edited.append(dict(r, title=polish[0], text="\n".join(polish[1:])))
        direct_record = selected.get(nid, {})
        receipt = abstracts.published(r, progress, direct_record)
        if not receipt:
            continue
        en = receipt["candidate"]
        original = base + f"articles/{nid}/"
        rel = f"summaries/{nid}/"
        summaries.append(dict(r, title=en["title"], text="\n".join(en["passages"])))
        label = (
            "English abstract"
            if nid in selected
            else "English abstract only · Full text in Japanese"
        )
        if nid not in fiction_ids:
            summary_links.append(
                f'<li><a href="{rel}">{E(en["title"])}</a><span class="ka-meta">{label}</span></li>'
            )
        excerpts = "".join(
            f'<blockquote>{E(line)}</blockquote><a href="../../../articles/{nid}/#extract-{E(anchor)}">Japanese source excerpt</a>'
            for line, anchor in zip(
                en["passages"], abstracts.inputs(r, progress)["anchors"]
            )
        )
        note = (
            "Author reviewed"
            if receipt["review"] == "owner"
            else "Source compared by AI editor · author review pending"
        )
        full = (
            f' · <a href="../../articles/{nid}/">Full English translation</a>'
            if nid in selected
            else ""
        )
        b.page(
            "en/" + rel + "index.html",
            en["title"],
            en["passages"][0],
            f'<article><header><p>{label}</p><h1>{E(en["title"])}</h1><p>AI-assisted translation of selected excerpts · {note}</p></header><div id="article-body">{excerpts}</div><p><a href="../../../articles/{nid}/">Japanese original</a>{full}</p></article>',
            lang="en",
            og_type="article",
            ld={
                "@context": "https://schema.org",
                "@type": "CreativeWork",
                "inLanguage": "en",
                "isBasedOn": {"@id": original},
                "name": en["title"],
            },
        )
    b.build_search(edited, analysis, taxonomy, prefix="edited-index/")
    b.build_search(summaries, analysis, taxonomy, prefix="en/abstract-index/")
    listed = [r for r in newest if r["id"] not in fiction_ids]
    menu = '<nav class="ka-chips"><a class="ka-chip" href="search/">Full-text search</a><a class="ka-chip" href="guide/">Themes and reading guide</a><a class="ka-chip" href="map/">Knowledge Atlas</a><a class="ka-chip" href="glossary/">Concept dictionary</a><a class="ka-chip" href="feed.xml">English RSS</a></nav>'
    collection(
        "",
        "English translations",
        f"<h1>English translations</h1><p>{len(listed)} translated works · AI-assisted editions. Review status appears on each article.</p>{menu}"
        + links(listed, "")
        + (
            f'<h2>English abstracts</h2><ul class="ka-list">{"".join(summary_links)}</ul>'
            if summary_links
            else ""
        ),
    )
    b.build_search(english, analysis, taxonomy, prefix="en/")
    b.page(
        "en/search/index.html",
        "Full-text search · English editions",
        "Search the full English translations.",
        search_body,
        lang="en",
        scripts=("search.js",),
        ld={
            "@context": "https://schema.org",
            "@type": "SearchResultsPage",
            "inLanguage": "en",
        },
    )
    guide = "<h1>Reading guide</h1><p>AI-assisted editorial groupings. Within each field, read in order of original publication.</p>"
    for t in taxonomy["topics"]:
        group = [
            r
            for r in reversed(listed)
            if any(x["id"] == t["id"] for x in analysis["topics"][r["id"]])
        ]
        if group:
            guide += (
                f'<section id="{E(t["id"])}"><h2>{E(t["en"])}</h2>' + links(group, "../") + "</section>"
            )
    guide += "<h2>Connections between passages</h2>"
    for e in edges:
        guide += f'<section><h3>{E(e["type"].replace("_", " "))}</h3><p lang="ja">{E(e["reason"])}</p>'
        for side in ("source", "target"):
            nid = e[side]
            slot = e[side + "_slot"]
            passage = editions.segments(by_id[nid])[2][slot]
            guide += f'<blockquote lang="ja">{E(passage)}</blockquote><a href="../../articles/{nid}/#:~:text={quote(passage[:65], safe="")}">原文箇所</a>'
            if nid in selected:
                guide += (
                    f' · <a href="../articles/{nid}/">{E(selected[nid]["en"][0])}</a>'
                )
        guide += "</section>"
    collection("guide/", "Reading guide", guide)
    policy = common.read_json(common.CONTENT / "edition-glossary.json", {})
    dictionary = "<h1>Concept dictionary</h1><p>English terminology follows the Knowledge Atlas. First appearance means the earliest indexed article in this archive. Dates document usage. Author confirmation is shown separately.</p>"
    terms = []
    original_ids = {c["id"] for c in taxonomy["concepts"]}
    terms_to_show = [
        *taxonomy["concepts"],
        *(
            dict(item, id=key)
            for key, item in policy.items()
            if key not in original_ids
        ),
    ]
    for c in terms_to_show:
        cid = c["id"]
        members = (
            analysis["concept_members"].get(cid, [])
            if cid in original_ids
            else [
                r["id"]
                for r in records
                if any(
                    alias in r["text"] or alias in r["title"] for alias in c["aliases"]
                )
            ]
        )
        if not members:
            continue
        members = sorted(members, key=lambda n: by_id[n]["published"])
        item = policy.get(cid, {})
        entry = dict(
            id=cid,
            ja=c["ja"],
            en=item.get("en", c["en"]),
            aliases=item.get("aliases", c["aliases"]),
            classification=item.get("kind", "unclassified"),
            definition=item.get("definition"),
            policy=item.get("policy", "Follow the bilingual Atlas label in context."),
            owner_confirmed=item.get("owner_confirmed", False),
            first=members[0],
            articles=members,
            papers=[p for p, cs in analysis["paper_concepts"].items() if cid in cs],
            songs=sorted({l["id"] for nid in members for l in analysis["songs"][nid]}),
            timeline=analysis["concept_timeline"].get(cid, {}),
            documented_changes=item.get("changes", []),
        )
        terms.append(entry)
        first = by_id[members[0]]
        definition = entry["definition"]
        gloss = (
            E(definition["en"])
            if definition
            else "Definition awaiting editorial review."
        )
        cite = ""
        if (
            definition
            and definition["source"] in by_id
            and by_id[definition["source"]]["source_hash"] == definition["source_hash"]
        ):
            cite = f'<blockquote lang="ja">{E(editions.segments(by_id[definition["source"]])[2][definition["slot"]])}</blockquote>'
        resources = (
            f'<a href="../map/{cid}/">Atlas · related articles, research, music and timeline</a>'
            if cid in original_ids
            else links([by_id[n] for n in members if n in selected], "../")
        )
        dictionary += f'<section id="{cid}"><h2>{E(entry["en"])} <small lang="ja">{E(c["ja"])}</small></h2><p>{gloss}</p>{cite}<p>{E(entry["classification"])} · {"owner confirmed" if entry["owner_confirmed"] else "author review pending"}</p><p>Translation: {E(entry["policy"])}</p><p>First indexed: <a href="../../articles/{first["id"]}/">{first["published"][:10]} · {E(first["title"])}</a></p>{resources}</section>'
    collection("glossary/", "Concept dictionary", dictionary)
    b.emit_json("data/bilingual-glossary.json", terms)
    items = ""
    for r in listed[: b.CFG["feed_items"]]:
        d = selected[r["id"]]
        url = base + "en/articles/" + r["id"] + "/"
        date = format_datetime(dt.datetime.fromisoformat(r["published_local"]))
        items += f"<item><title>{E(d['en'][0])}</title><link>{url}</link><guid>{url}</guid><pubDate>{date}</pubDate><description>{E(d['metadata']['summary_en'])}</description></item>"
    b.emit(
        "en/feed.xml",
        f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Jinn Knowledge Archive · English</title><link>{base}en/</link><language>en</language><description>Translated articles</description>{items}</channel></rss>\n',
    )
    paths = ["", "search/", "guide/", "glossary/", "map/"] + [
        "map/" + c["id"] + "/" for c in taxonomy["concepts"] if analysis["concept_members"].get(c["id"])
    ] + [
        "articles/" + r["id"] + "/" for r in newest
    ]
    paths.extend("summaries/" + r["id"] + "/" for r in summaries)
    b.emit(
        "en/sitemap.xml",
        '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(f"<url><loc>{base}en/{p}</loc></url>" for p in paths)
        + "</urlset>\n",
    )
