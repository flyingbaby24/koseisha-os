"""Independent publication records. The build can run without GPU or private checkpoints."""

import html
import re
import common
import editions as ed
import edition_segments as seg
import edition_source as source

SELECTION = common.META / "edition-extracts.json"
POLISH = common.CONTENT / "copyedits"
LABELS = dict(
    layout="体裁整理",
    polish="日本語推敲",
    english="英語翻訳",
    summary="要旨",
    concepts="概念抽出",
    relations="関連性解析",
)
STATES = dict(
    pending="未処理",
    translated="翻訳済み",
    structure="構造検証済み",
    semantic="意味検証済み",
    review="要確認",
    fixed="修正済み",
    owner="Owner確認済み",
    machine="機械検証済み",
    quality="品質確認済み",
    none="該当なし",
    unchanged="変更なし",
)
REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
E = html.escape


def select_extracts(ids, cache):
    """Use the existing source vectors only for passage ranking, with source-slot checks."""
    import numpy as np

    result = common.read_json(SELECTION, {})
    manifest = ed.manifest()
    for nid in ids:
        r = ed.article(nid)
        slots = ed.segments(r)[2]
        group = [
            i
            for i, s in enumerate(slots)
            if i and len(s.strip()) >= 16 and not s.startswith("http")
        ]
        group = group or [i for i, s in enumerate(slots) if i and s.strip()] or [0]
        file = cache / nid / (ed.digest([r["source_hash"], REVISION, 1]) + ".npy")
        if not file.exists():
            continue
        mat = np.load(file, allow_pickle=False)
        if mat.shape != (len(group), 384) or not np.isfinite(mat).all():
            raise ValueError("Invalid source embedding " + nid)
        norm = mat / np.maximum(np.linalg.norm(mat, axis=1, keepdims=True), 1e-9)
        order = np.argsort(-(norm @ norm.mean(axis=0)), kind="stable")
        result[nid] = dict(
            hash=r["source_hash"],
            slots=[group[i] for i in order[:8]],
            vectors=len(group),
        )
    ed.atomic(SELECTION, {k: result[k] for k in sorted(result) if k in manifest})


def summary(r, genre, selection, rows):
    blocks = [
        x
        for x in rows
        if x["role"] != "title"
        and not re.fullmatch(r"https?://\S+", x["source"].strip())
    ]
    if not blocks:
        return []
    ranked = []
    if selection and selection["hash"] == r["source_hash"]:
        words = ed.segments(r)[2]
        for i in selection["slots"]:
            if 0 < i < len(words):
                ranked.extend(
                    x
                    for x in blocks
                    if words[i].strip() in x["source"] and len(words[i].strip()) >= 4
                )
    choices = []
    for x in ranked + blocks:
        if x["id"] in choices:
            continue
        text = x["source"].strip()
        if genre not in seg.LITERARY and (
            len(text) < 12
            or len(text) > 500
            or not re.search("[。！？!?]$|[。！？!?][」』]$", text)
        ):
            continue
        choices.append(x["id"])
        if len(choices) == 2:
            break
    take = set(choices or [min(blocks, key=lambda x: abs(len(x["source"]) - 65))["id"]])
    return [dict(id=x["id"], text=x["source"]) for x in blocks if x["id"] in take]


def import_polish(ids):
    """A separately attributable Japanese decision; an English objection never blocks it."""
    import edition_pipeline as flow
    from edition_certify import publishable

    for nid in ids:
        r = ed.article(nid)
        d = common.read_json(ed.EDITIONS / (nid + ".json"))
        ip, cp, _ = flow.files(nid)
        struct, check = (common.read_json(p, {}) for p in (ip, cp))
        if publishable(r, d) and not ed.checks(r, d):
            lines = d["ja"]
            status = d["review"]
        elif all(x.get("source_hash") == r["source_hash"] for x in (struct, check)):
            vals = check.get("values", {})
            if not struct.get("rows") or any(
                x["id"] not in vals for x in struct["rows"]
            ):
                continue
            lines = seg.assemble(struct, vals, "ja")
            status = "unchanged" if lines == ed.segments(r)[2] else "review"
        else:
            continue
        item = dict(hash=r["source_hash"], status=status)
        if status in {"machine", "quality", "owner"}:
            item["lines"] = lines
        if status == "review":
            delta = [
                dict(slot=i, original=s, candidate=t)
                for i, (s, t) in enumerate(zip(ed.segments(r)[2], lines))
                if s != t
            ]
            ed.atomic(
                ed.CACHE / "copyedit-review" / (nid + ".json"),
                dict(hash=r["source_hash"], changes=delta),
            )
        ed.atomic(POLISH / (nid + ".json"), item)


def checked_polish(r):
    item = common.read_json(POLISH / (r["id"] + ".json"), {})
    if item.get("hash") != r["source_hash"]:
        return "pending", None
    state = item.get("status")
    if state in {"review", "unchanged"}:
        return state, None
    lines = item.get("lines")
    if (
        state in {"machine", "quality", "owner"}
        and isinstance(lines, list)
        and len(lines) == len(ed.segments(r)[2])
        and all(isinstance(v, str) for v in lines)
    ):
        return state, lines
    return "review", None


def polish_article(nid, stop=lambda: False):
    r = ed.article(nid)
    path = POLISH / (nid + ".json")
    prior = common.read_json(path, {})
    if prior.get("hash") == r["source_hash"] and prior.get("status") in {
        "machine",
        "quality",
        "owner",
        "unchanged",
        "review",
    }:
        return prior["status"]
    policy = common.read_json(ed.POLICY)
    genre = seg.genre(r, policy)
    words = ed.segments(r)[2]
    cache = ed.CACHE / "copyedit-review" / (nid + ".json")
    state = common.read_json(cache, {})
    if state.get("hash") != r["source_hash"]:
        state = dict(hash=r["source_hash"], values={})
    values = state["values"]
    if genre not in seg.LITERARY:
        for start in range(0, len(words), 6):
            if stop():
                raise InterruptedError()
            request = {
                str(i): words[i]
                for i in range(start, min(start + 6, len(words)))
                if str(i) not in values
            }
            if not request:
                continue
            response = ed.infer(
                policy["model"],
                "日本語の推敲。著者の批判、論旨、曖昧さ、用語、引用を保持し、明確な誤字や読みにくい重複だけ直す。適切な文章はそのまま返す。隣の区間の内容を取り込まない。",
                dict(
                    title=r["title"],
                    genre=genre,
                    previous=words[max(0, start - 1) : start],
                    source=request,
                ),
                ed.shape({key: ed.TEXT for key in request}),
            )
            if set(response) != set(request) or any(
                not isinstance(v, str) or not v.strip() for v in response.values()
            ):
                raise ValueError("推敲結果が原文の区間に対応しません")
            values.update(response)
            ed.atomic(cache, state)
    changes = [
        dict(slot=i, original=s, candidate=values[str(i)])
        for i, s in enumerate(words)
        if str(i) in values and values[str(i)] != s
    ]
    status = "review" if changes else "unchanged"
    state["changes"] = changes
    ed.atomic(cache, state)
    ed.atomic(path, dict(hash=r["source_hash"], status=status))
    return status


def approve_polish(nid, expected):
    r = ed.article(nid)
    cache = ed.CACHE / "copyedit-review" / (nid + ".json")
    candidate = common.read_json(cache, {})
    if (
        candidate.get("hash") != r["source_hash"]
        or ed.digest(candidate) != expected
        or not candidate.get("changes")
    ):
        raise ValueError("推敲の差分または原本が更新されています")
    if seg.genre(r, common.read_json(ed.POLICY)) in seg.LITERARY:
        raise ValueError("詩と歌詞の行は通常の推敲から除外されています")
    lines = ed.segments(r)[2]
    for change in candidate["changes"]:
        i = change["slot"]
        if lines[i] != change["original"]:
            raise ValueError("原文が更新されています")
        lines[i] = change["candidate"]
    ed.atomic(
        POLISH / (nid + ".json"),
        dict(hash=r["source_hash"], status="owner", lines=lines),
    )


def render_article(
    b, r, analysis, taxonomy, english, policy, selection, english_published
):
    nid = r["id"]
    genre = seg.genre(r, policy)
    polish, lines = checked_polish(r)
    state = dict(
        layout="review",
        polish=polish,
        english=english,
        summary="review",
        concepts="machine",
        relations="machine",
    )
    original = b.base_url() + f"articles/{nid}/"

    def link(path, label):
        return f'<a class="ka-chip" href="{E(path)}">{E(label)}</a>'

    excerpts = []
    try:
        rows, _ = source.units(r, genre, {})
        excerpts = summary(r, genre, selection.get(nid), rows)
        state["summary"] = "machine" if excerpts else "none"
    except (ValueError, IndexError):
        state["summary"] = "review"
    state["concepts"] = "machine" if analysis["concepts"][nid] else "none"
    state["relations"] = "machine" if analysis["related"][nid] else "none"
    overview = ""
    if excerpts:
        label = "詩行の抜粋" if genre in seg.LITERARY else "抽出要旨"
        overview = (
            f'<section id="extract"><h2>{label}</h2><p class="ka-note">原文から機械選択した箇所を掲載順に表示しています。</p>'
            + "".join(
                f'<blockquote id="extract-{x["id"]}">{E(x["text"])}</blockquote>'
                for x in excerpts
            )
            + "</section>"
        )
    try:
        markup, headings = source.formatted(r, genre)
    except ValueError:
        markup = None
    nav = link("../", "日本語原文")
    if english_published:
        nav += link(f"../../../en/articles/{nid}/", "English Translation")
    if lines:
        nav += link("../edited/", "日本語推敲版")
    if markup is not None:
        state["layout"] = "structure"
        toc = "".join(
            f'<li><a href="#{E(h["id"])}">{E(h["text"])}</a></li>'
            for h in source.contents(markup, headings)
        )
        if toc:
            toc = f'<nav class="ka-toc" aria-label="目次"><h2>目次</h2><ol>{toc}</ol></nav>'
        public_markup = markup.replace('src="archive-media:', 'src="../../../media/').replace('href="archive-media:', 'href="../../../media/')
        body = f'<article class="ka-article"><header><h1>{E(r["title"])}</h1><p>原文の体裁整理版 · 構造検証済み</p><nav class="ka-chips">{nav}</nav></header>{toc}<div id="article-body" class="ka-body">{public_markup}</div></article>'
        b.page(
            f"articles/{nid}/formatted/index.html",
            r["title"] + " · 体裁整理",
            r["title"],
            body,
            canonical=original,
            ld={
                "@context": "https://schema.org",
                "@type": "Article",
                "isBasedOn": original,
                "inLanguage": "ja",
            },
        )
    if lines:
        public = ed.body(r, lines, "../../../", literary=genre in seg.LITERARY)
        b.page(
            f"articles/{nid}/edited/index.html",
            lines[0] + " · 日本語推敲版",
            lines[0],
            f'<article class="ka-article"><h1>{E(lines[0])}</h1><p>日本語推敲版 · {STATES[polish]}</p>{nav}<div id="article-body" class="ka-body">{public}</div></article>',
            ld={
                "@context": "https://schema.org",
                "@type": "Article",
                "isBasedOn": original,
                "inLanguage": "ja",
            },
        )
    links = ""
    if markup is not None:
        links += link("formatted/", "体裁整理版")
    if lines:
        links += link("edited/", "日本語推敲版")
    return (
        dict(hash=r["source_hash"], genre=genre, stages=state, summary=excerpts),
        links,
        overview,
    )


if __name__ == "__main__":
    import argparse
    import os
    from pathlib import Path
    from edition_relations import analyze

    parser = argparse.ArgumentParser(
        description="Rank original passages using the existing Thought Map encoder"
    )
    parser.add_argument("ids", nargs="+")
    parser.add_argument(
        "--encoder",
        type=Path,
        default=Path(
            os.environ.get(
                "JINN_ENCODER",
                "D:/AI/Shared/Models/Embedding/paraphrase-multilingual-MiniLM-L12-v2-onnx",
            )
        ),
    )
    args = parser.parse_args()
    with common.import_lock():
        ranked = common.read_json(SELECTION, {})
        pending = [
            nid
            for nid in args.ids
            if ranked.get(nid, {}).get("hash") != ed.article(nid)["source_hash"]
        ]
        if pending:
            analyze(pending, args.encoder, prepare=True)
            select_extracts(pending, ed.CACHE / "embedding")
        print(
            f"要旨の抽出箇所を更新 {len(pending)}件、再利用 {len(args.ids) - len(pending)}件"
        )
