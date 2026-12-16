"""Classification and relationship analysis.

Everything here is derived metadata: it reads the article text but never
changes it, and every relation carries the evidence it was drawn from.
"""
from __future__ import annotations

import math
import re
import unicodedata

NOTE_LINK = re.compile(r"https?://note\.com/[A-Za-z0-9_]+/n/(n[0-9a-f]{6,20})")
ASCII_TERM = re.compile(r"^[a-z0-9 .+#\-]+$")


def norm(text: str) -> str:
    return unicodedata.normalize("NFKC", text or "").lower()


def matcher(term: str):
    """Substring match for Japanese, whole-word match for Latin terms."""
    key = norm(term)
    if ASCII_TERM.match(key):
        pattern = re.compile(r"(?<![a-z0-9])" + re.escape(key) + r"(?![a-z0-9])")
        return lambda text: len(pattern.findall(text))
    return lambda text: text.count(key)


def analyze(articles: list[dict], taxonomy: dict, overrides: dict, papers: list[dict], songs: dict, retained=None) -> dict:
    """articles: [{id,title,text,links,published_local}] sorted by date. Returns derived metadata."""
    settings = taxonomy["classification"]
    n_docs = max(len(articles), 1)
    by_id = {a["id"]: a for a in articles}
    texts = {a["id"]: norm(a["text"]) for a in articles}
    titles = {a["id"]: norm(a["title"]) for a in articles}
    manual = {k: v for k, v in overrides.get("articles", {}).items() if not k.startswith("_")}

    def count_terms(terms):
        """term list -> {article: (body_count, title_count, matched_terms)}"""
        result = {}
        matchers = [(t, matcher(t)) for t in dict.fromkeys(terms)]
        for a in articles:
            body = title = 0
            hit = []
            for term, fn in matchers:
                b, t = fn(texts[a["id"]]), fn(titles[a["id"]])
                if b or t:
                    hit.append(term)
                body, title = body + b, title + t
            if body or title:
                result[a["id"]] = (body, title, hit)
        return result

    idf = lambda df: math.log((n_docs + 1) / (df + 1)) + 0.2

    # ---- concepts
    concept_hits = {c["id"]: count_terms(c["aliases"]) for c in taxonomy["concepts"]}
    concept_idf = {cid: idf(len(hits)) for cid, hits in concept_hits.items()}
    article_concepts: dict[str, list[dict]] = {a["id"]: [] for a in articles}
    for concept in taxonomy["concepts"]:
        for aid, (body, title, hit) in concept_hits[concept["id"]].items():
            if body + title >= 2 or title:
                weight = (math.log1p(body) + 1.5 * bool(title)) * concept_idf[concept["id"]]
                article_concepts[aid].append({"id": concept["id"], "count": body, "in_title": bool(title), "terms": hit, "weight": round(weight, 3)})
    valid_concepts = {c["id"] for c in taxonomy["concepts"]}
    for aid, entries in article_concepts.items():
        change = manual.get(aid, {})
        entries[:] = [e for e in entries if e["id"] not in change.get("concepts_remove", [])]
        entries.sort(key=lambda e: (-e["weight"], e["id"]))
        del entries[settings["max_concepts"]:]
        for cid in change.get("concepts_add", []):
            if cid in valid_concepts and all(e["id"] != cid for e in entries):
                entries.append({"id": cid, "count": 0, "in_title": False, "terms": [], "weight": 1.0, "manual": True})

    # ---- topics (multi-label)
    concept_topics = {c["id"]: c["topics"] for c in taxonomy["concepts"]}
    article_topics: dict[str, list[dict]] = {}
    keyword_hits = {}
    for topic in taxonomy["topics"]:
        per_keyword = {k: count_terms([k]) for k in topic["keywords"]}
        keyword_hits[topic["id"]] = per_keyword
    for a in articles:
        scores = {}
        for topic in taxonomy["topics"]:
            score, evidence = 0.0, []
            for keyword, hits in keyword_hits[topic["id"]].items():
                if a["id"] in hits:
                    body, title, _ = hits[a["id"]]
                    value = (min(body, 6) + settings["title_weight"] * title) * idf(len(hits))
                    score += value
                    evidence.append((value, keyword))
            for entry in article_concepts[a["id"]]:
                if topic["id"] in concept_topics[entry["id"]]:
                    score += entry["weight"]
            if score:
                evidence.sort(key=lambda e: (-e[0], e[1]))
                scores[topic["id"]] = (score, [k for _, k in evidence[:5]])
        top = max((s for s, _ in scores.values()), default=0)
        chosen = [{"id": tid, "score": round(s, 2), "keywords": kws, "basis": "auto"} for tid, (s, kws) in scores.items()
                  if s >= settings["min_score"] and s >= top * settings["relative_floor"]]
        chosen.sort(key=lambda e: (-e["score"], e["id"]))
        chosen = chosen[: settings["max_topics"]]
        change = manual.get(a["id"], {})
        chosen = [c for c in chosen if c["id"] not in change.get("topics_remove", [])]
        for tid in change.get("topics_add", []):
            if any(t["id"] == tid for t in taxonomy["topics"]) and all(c["id"] != tid for c in chosen):
                chosen.append({"id": tid, "score": None, "keywords": [], "basis": "manual"})
        article_topics[a["id"]] = chosen

    # Classification membership is stable for identical source/taxonomy pairs.
    # Weights are corpus-relative and the graph still needs fresh links both ways.
    for aid, cached in (retained or {}).items():
        article_topics[aid] = [dict(t, score=None) for t in cached["topics"]]
        weights = {e["id"]: e for e in article_concepts[aid]}
        article_concepts[aid] = [
            weights.get(e["id"], dict(e, terms=[], weight=round(
                (math.log1p(e["count"]) + 1.5 * e["in_title"]) * concept_idf[e["id"]], 3) or 1.0))
            for e in cached["concepts"]
        ]

    # ---- article-to-article links written by the author
    links_out = {a["id"]: [] for a in articles}
    links_in = {a["id"]: [] for a in articles}
    for a in articles:
        for url in a["links"]:
            match = NOTE_LINK.match(url) or re.match(
                r"(?:https://www\.jinn-project\.com)?/archive/(?:en/)?articles/((?:n[0-9a-f]{6,20}|j[0-9a-f]{32}))(?:/|$)", url)
            if match and match.group(1) in by_id and match.group(1) != a["id"] and match.group(1) not in links_out[a["id"]]:
                links_out[a["id"]].append(match.group(1))
                links_in[match.group(1)].append(a["id"])

    # ---- related articles: shared concepts (tf-idf cosine) + explicit links
    vectors = {aid: {e["id"]: e["weight"] for e in entries} for aid, entries in article_concepts.items()}
    norms = {aid: math.sqrt(sum(w * w for w in vec.values())) or 1.0 for aid, vec in vectors.items()}
    by_concept: dict[str, list[str]] = {}
    for aid, vec in vectors.items():
        for cid in vec:
            by_concept.setdefault(cid, []).append(aid)
    related = {}
    for a in articles:
        aid = a["id"]
        scores: dict[str, float] = {}
        shared: dict[str, list[tuple[float, str]]] = {}
        for cid, weight in vectors[aid].items():
            for other in by_concept[cid]:
                if other != aid:
                    product = weight * vectors[other][cid]
                    scores[other] = scores.get(other, 0.0) + product
                    shared.setdefault(other, []).append((product, cid))
        ranked = {o: s / (norms[aid] * norms[o]) for o, s in scores.items()}
        for other in links_out[aid]:
            ranked[other] = ranked.get(other, 0) + 1.0
        for other in links_in[aid]:
            ranked[other] = ranked.get(other, 0) + 0.6
        best = sorted(ranked.items(), key=lambda kv: (-kv[1], kv[0]))[:6]
        related[aid] = [{
            "id": other, "score": round(score, 3),
            "concepts": [c for _, c in sorted(shared.get(other, []), key=lambda e: (-e[0], e[1]))[:3]],
            "links_to": other in links_out[aid], "linked_from": other in links_in[aid],
        } for other, score in best if score >= 0.35]

    # ---- papers: explicit citation in the text, owner-recorded links, concept-level candidates
    paper_concepts = {}
    for paper in papers:
        haystack = norm(" ".join([paper.get("title", ""), paper.get("titleJa", ""), " ".join(paper.get("keywords", []))]))
        found = []
        for concept in taxonomy["concepts"]:
            terms = [concept["en"]] + concept["aliases"]
            if any(len(norm(t)) >= 3 and matcher(t)(haystack) for t in terms):
                found.append(concept["id"])
        paper_concepts[paper["id"]] = found
    article_papers = {a["id"]: [] for a in articles}
    for a in articles:
        cited = set()
        for paper in papers:
            needles = [norm(x) for x in (paper.get("doi"), paper.get("url")) if x]
            if any(n in texts[a["id"]] or any(n in norm(u) for u in a["links"]) for n in needles):
                article_papers[a["id"]].append({"id": paper["id"], "basis": "cited", "concepts": []})
                cited.add(paper["id"])
        for link in manual.get(a["id"], {}).get("papers", []):
            if link.get("id") and link["id"] not in cited and any(p["id"] == link["id"] for p in papers):
                article_papers[a["id"]].append({"id": link["id"], "basis": "manual", "reason": link.get("reason", ""), "concepts": []})
                cited.add(link["id"])
        top = [e["id"] for e in article_concepts[a["id"]][:4]]
        candidates = []
        for paper in papers:
            common = [c for c in top if c in paper_concepts[paper["id"]]]
            if paper["id"] not in cited and len(common) >= 2:
                candidates.append((-len(common), paper.get("date", ""), paper["id"], common))
        for _, _, pid, common in sorted(candidates)[:3]:
            article_papers[a["id"]].append({"id": pid, "basis": "concept", "concepts": common})

    # ---- songs: a title quoted in the text, or owner-recorded links
    song_index = []
    for track in songs.get("tracks", []):
        key = norm(track["title"]).strip()
        ascii_only = bool(ASCII_TERM.match(key))
        if (ascii_only and len(key) >= 12 and " " in key) or (not ascii_only and len(key) >= 5):
            song_index.append((track, matcher(track["title"].strip())))
    article_songs = {a["id"]: [] for a in articles}
    for a in articles:
        seen = set()
        for track, fn in song_index:
            if track["title"] not in seen and fn(texts[a["id"]] + "\n" + titles[a["id"]]):
                article_songs[a["id"]].append({"id": track["id"], "title": track["title"], "basis": "title_in_text"})
                seen.add(track["title"])
        known = {t["id"]: t for t in songs.get("tracks", [])}
        for link in manual.get(a["id"], {}).get("songs", []):
            if link.get("id") in known:
                article_songs[a["id"]].append({"id": link["id"], "title": known[link["id"]]["title"], "basis": "manual", "reason": link.get("reason", "")})
    concept_songs = {}
    for concept in taxonomy["concepts"]:
        terms = [t for t in [concept["en"].rstrip("s")] + concept["aliases"] if len(norm(t)) >= 3]
        fns = [matcher(t) for t in terms]
        concept_songs[concept["id"]] = [t for t in songs.get("tracks", []) if any(fn(norm(t["title"])) for fn in fns)]

    # ---- concept graph
    members = {c["id"]: sorted(by_concept.get(c["id"], []), key=lambda i: (by_id[i]["published_local"], i)) for c in taxonomy["concepts"]}
    edges = []
    ids = [c["id"] for c in taxonomy["concepts"] if members[c["id"]]]
    for i, left in enumerate(ids):
        set_left = set(members[left])
        for right in ids[i + 1:]:
            both = len(set_left.intersection(members[right]))
            if both >= 2:
                jaccard = both / (len(set_left) + len(members[right]) - both)
                edges.append({"a": left, "b": right, "articles": both, "jaccard": round(jaccard, 3)})
    timeline = {cid: {} for cid in members}
    for cid, group in members.items():
        for aid in group:
            month = by_id[aid]["published_local"][:7]
            timeline[cid][month] = timeline[cid].get(month, 0) + 1

    return {
        "topics": article_topics, "concepts": article_concepts, "related": related,
        "links_out": links_out, "links_in": links_in, "papers": article_papers, "songs": article_songs,
        "paper_concepts": paper_concepts, "concept_songs": concept_songs,
        "concept_members": members, "concept_edges": edges, "concept_timeline": timeline,
    }
