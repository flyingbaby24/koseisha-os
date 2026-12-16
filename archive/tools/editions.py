"""Offline article editions. All model calls stay on the loopback interface."""

from __future__ import annotations
import hashlib
import html
import json
import os
import re
import tempfile
from urllib.request import Request, urlopen

import common

POLICY = common.CONTENT / "edition-policy.json"
EDITIONS = common.CONTENT / "editions"
CACHE = common.REPO / "_archive_private" / "edition-work"
TEXT = {"type": "string"}
TEXTS = {"type": "array", "items": TEXT}


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf8", newline="\n", dir=path.parent, delete=False
    ) as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(f.name, path)


def digest(data):
    return hashlib.sha256(
        json.dumps(data, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def manifest():
    return common.read_json(common.CONTENT / "manifest.json")["articles"]


def article(nid):
    approved = manifest().get(nid)
    if not approved or not re.fullmatch(r"(?:n[0-9a-f]{6,20}|j[0-9a-f]{32})", nid):
        raise ValueError("Article is outside the public manifest")
    r = common.read_json(common.ARTICLES / (nid + ".json"))
    if (
        r["source_hash"] != approved["source_hash"]
        or r["access_basis"] != approved["access_basis"]
    ):
        raise ValueError("Public manifest conflict")
    return r


def segments(r):
    # Public HTML has already passed the importer's sanitizer. Keep trusted tags and
    # escaped attributes intact. Generated strings can only occupy escaped text slots.
    parts = re.split(r"(<[^>]*>)", r["html"])
    words = [r["title"]]
    indices = []
    for i in range(0, len(parts), 2):
        s = html.unescape(parts[i])
        if not s.strip() or re.fullmatch(r"\s*https?://\S+\s*", s):
            continue
        # Split oversized individual text nodes at punctuation, preserving word boundaries.
        chunks = []
        while len(s) > 1400:
            end = max(
                s.rfind(mark, 600, 1400) for mark in ("。", "！", "？", "\n", " ")
            )
            end = end + 1 if end >= 0 else 1400
            chunks.append(s[:end])
            s = s[end:]
        chunks.append(s)
        indices.append((i, len(words), len(chunks)))
        words.extend(chunks)
    return parts, indices, words


EMPTY_PARAGRAPH = r'<p(?: id="[^"]+")?>\s*(?:<br\s*/?>\s*)?</p>'


def prose_layout(markup):
    """Preserve named anchors when folding export-only blank blocks."""
    count = 0

    def fold(match):
        nonlocal count
        blocks = list(re.finditer(EMPTY_PARAGRAPH, match[0]))
        keep = bool(markup[: match.start()].strip() and markup[match.end() :].strip())
        result = []
        for index, block in enumerate(blocks):
            if keep and index == 0:
                result.append(block[0])
            else:
                count += 1
                anchor = re.match(r'<p id="([^"]+)">', block[0])
                if anchor:
                    result.append('<span id="' + anchor[1] + '"></span>')
        return "".join(result)

    cleaned = re.sub("(?:(" + EMPTY_PARAGRAPH + r")\s*)+", fold, markup)
    cleaned, captions = re.subn(r"<figcaption>\s*</figcaption>", "", cleaned)
    return cleaned, dict(empty_paragraphs=count, empty_captions=captions)


def body(r, lines, prefix, lang="ja", *, literary=False):
    parts, indices, words = segments(r)
    if len(lines) != len(words):
        raise ValueError("Source alignment changed")
    for i, start, count in indices:
        safe = "".join(html.escape(s) for s in lines[start : start + count])
        parts[i] = (
            safe
            if literary
            else re.sub(r"\*\*([^*]+?)\*\*", r"<strong>\1</strong>", safe)
        )
    if lang == "en":
        previous = ""
        for i, part in enumerate(parts):
            if i % 2:
                if not re.match(r"</?(?:strong|b|em|i|u|s|del|span|a|sup|sub)\b", part):
                    previous = ""
            elif part:
                visible = html.unescape(re.sub("<[^>]+>", "", part))
                if (
                    previous
                    and visible
                    and previous[-1].isalnum()
                    and visible[0].isalnum()
                ):
                    parts[i] = " " + part
                previous = visible
    markup = "".join(parts)
    if not literary:
        markup = prose_layout(markup)[0]
    return markup.replace('src="archive-media:', 'src="' + prefix + "media/")


def shape(fields):
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }


def infer(model, instruction, request, schema, *, context=12288, output=5100):
    payload = {
        "model": model,
        "system": instruction,
        "prompt": json.dumps(request, ensure_ascii=False),
        "format": schema,
        "stream": False,
        "think": False,
        "options": {
            "num_ctx": context,
            "num_predict": output,
            "temperature": 0,
            "seed": 17,
        },
    }
    port = int(os.environ.get("JINN_OLLAMA_PORT", "11462"))
    req = Request(
        f"http://127.0.0.1:{port}/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=300) as response:
        result = json.load(response)
    if result.get("done_reason") == "length":
        raise ValueError("Model output reached its token limit")
    return json.loads(result["response"])


def glossary(r):
    terms = common.read_json(common.META / "taxonomy.json")["concepts"]
    terms = [
        *terms,
        *common.read_json(common.CONTENT / "edition-glossary.json", {}).values(),
    ]
    text = r["title"] + r["html"]
    labels = {t["ja"]: t["en"] for t in terms if t["ja"] in text}
    for name, spellings in common.read_json(
        common.META / "edition-names.json", {}
    ).items():
        if name in text:
            labels.setdefault(name, spellings[0])
    return labels


def term_candidates(r, lines):
    """Extract attested definitions, retaining the aligned English passage for review."""
    words = segments(r)[2]
    found = {}
    for i, s in enumerate(words[1:], 1):
        for match in re.finditer(
            r"(?:「([^」]{2,24})」|([ァ-ヶー一-龯A-Za-z]{2,16}))とは(?:[、。？?\s]|何か)",
            s,
        ):
            name = match.group(1) or match.group(2)
            last = (
                min(i + 1, len(words) - 1) if len(s[match.end() :].strip()) < 6 else i
            )
            found.setdefault(
                name,
                dict(
                    ja=name,
                    slots=list(range(i, last + 1)),
                    ja_evidence=words[i : last + 1],
                    en_evidence=lines[i : last + 1],
                    owner_confirmed=False,
                ),
            )
    return list(found.values())


def abstract_label(text):
    return bool(
        re.fullmatch(
            r"[^\wぁ-んァ-ヶ一-龯]*(?:結論|要旨|概要|特徴|まとめ|conclusion|summary|abstract)\s*[:：]?\s*",
            text,
            re.I,
        )
    )


def checks(r, edition):
    from edition_segments import same_quantities, duplicated_inline

    words = segments(r)[2]
    issues = []
    saved = edition.get("segments", [])
    if saved:
        slots = {x["id"]: x["slot"] for x in saved}
        rows = [
            dict(
                id=x["id"],
                slot=x["slot"],
                sentence_id=x["sentence"],
                physical_line=x["line"],
                text=x["source"],
            )
            for x in saved
        ]
        for a, b, phrase in duplicated_inline(
            rows, {x["id"]: x for x in saved}, edition["genre"]
        ):
            issues.extend(
                ["en", slots[sid], "inline duplicate: " + phrase] for sid in (a, b)
            )
    names = common.read_json(common.META / "edition-names.json", {})
    meta = edition["metadata"]
    for name in ("topic", "question", "points", "conclusion"):
        if not isinstance(meta.get(name), list) or any(
            type(i) is not int or i < 1 or i >= len(words) for i in meta[name]
        ):
            raise ValueError("Invalid source evidence: " + name)
    for name in ("summary_ja", "summary_en"):
        if not isinstance(meta.get(name), str) or not meta[name].strip():
            raise ValueError("Missing abstract: " + name)
        if abstract_label(meta[name]) and any(not abstract_label(s) for s in words[1:]):
            issues.append(
                [
                    name[-2:],
                    meta.get("abstract_slot", 0),
                    "abstract label without content",
                ]
            )
    for lang in ("ja", "en"):
        lines = edition.get(lang, [])
        if len(lines) != len(words) or any(
            not isinstance(s, str) or not s.strip() for s in lines
        ):
            raise ValueError(f"Incomplete {lang} alignment")
        for i, (src, dst) in enumerate(zip(words, lines)):
            if not same_quantities(src, dst):
                issues.append([lang, i, "numeral"])
            if lang == "en" and (
                re.search(r"[ぁ-んァ-ヶ]", dst)
                or (src.strip() == dst.strip() and re.search(r"[一-龯]", src))
            ):
                issues.append([lang, i, "Japanese script"])
            if lang == "en":
                issues.extend(
                    [lang, i, reason] for reason in source_fact_checks(src, dst)
                )
                if re.search(r"かもしれない|かも知れない", src) and not re.search(
                    r"\b(may|might|could|possibly|possible|perhaps|maybe|seems?)\b",
                    dst,
                    re.I,
                ):
                    issues.append([lang, i, "uncertainty"])
                if "どうでもいい" in src and not re.search(
                    r"care|matter|irrelevant|immaterial|unimportant|indifferent",
                    dst,
                    re.I,
                ):
                    issues.append([lang, i, "omitted stance"])
                for term, spellings in names.items():
                    if term in src and not any(
                        s.casefold() in dst.casefold() for s in spellings
                    ):
                        issues.append([lang, i, "terminology: " + term])
            if (
                lang == "ja"
                and re.search(r"[ぁ-んァ-ヶ一-龯]", src)
                and not re.search(r"[ぁ-んァ-ヶ一-龯]", dst)
            ):
                issues.append([lang, i, "Japanese text missing"])
            if lang == "ja":
                for term in names:
                    if term in src and term not in dst:
                        issues.append([lang, i, "source term: " + term])
            if len(src) > 28 and len(dst) < len(src) * 0.28:
                issues.append([lang, i, "abbreviation"])
    if edition["literary"] and words != edition["ja"]:
        raise ValueError("Literary line/word sequence changed")
    return issues


def source_fact_checks(source, target):
    issues = []
    if any(key not in source for key in re.findall(r"\bs[0-9a-f]{14}\b", target)):
        issues.append("internal segment ID in translation")
    if (
        "面白半分" in source
        and not re.search("笑|にや|ニヤ", source)
        and re.search(r"\b(grin\w*|smil\w*)\b", target, re.I)
    ):
        issues.append("invented facial expression")
    if (
        "心療内科" in source
        and re.search(r"\bpsychiatrist\b", target, re.I)
        and "精神科医" not in source
    ):
        issues.append("clinic changed to named specialty of clinician")
    if "選ばされ" in source and re.search(
        r"\bbeing chosen\b|\b(?:are|were)(?: not|n['’]t)? chosen\b", target, re.I
    ):
        issues.append("being made to choose changed to being chosen")
    return issues


def retranslate_flagged(nid, stop=lambda: False):
    r = article(nid)
    path = EDITIONS / (nid + ".json")
    d = common.read_json(path)
    from edition_pipeline import files, process

    if files(nid)[1].exists():
        if d and d.get("review") == "owner":
            raise ValueError(
                "Owner確認済みの版です。変更には明示的な再生成を使ってください"
            )
        return process(nid, "verify", stop=stop)
    if not d or d["source_hash"] != r["source_hash"]:
        raise ValueError("対応する版がありません")
    if d["review"] == "owner":
        raise ValueError(
            "Owner確認済みの版です。変更には明示的な再生成を使ってください"
        )
    pending = {i for lang, i, reason in checks(r, d) if lang == "en"}
    audit = common.read_json(CACHE / "alignment.json", {}).get(nid, {})
    if audit.get("edition_hash") == digest([d["ja"], d["en"]]):
        pending.update(v["slot"] for v in audit["flags"] if v["lang"] == "en")
    indices = sorted(pending)
    words = segments(r)[2]
    p = common.read_json(POLICY)
    strong = p.get("review_model", "qwen3.6:35b-a3b")
    for i in indices:
        if stop():
            raise InterruptedError("再翻訳を中断しました。完了区間は保存済みです。")
        req = dict(
            before=words[max(i - 2, 0) : i],
            target=words[i],
            after=words[i + 1 : i + 3],
            glossary=glossary(r),
        )
        result = infer(
            strong,
            p["instruction"]
            + " Translate ONLY target into English, completely. Context is for disambiguation only. Preserve the predicate, negation, named entities and numbers.",
            req,
            shape({"translation": TEXT}),
        )
        if not result["translation"].strip():
            raise ValueError("再翻訳が空です")
        candidate = dict(
            d,
            en=list(d["en"]),
            review="machine",
            segment_models=dict(d.get("segment_models", {})),
        )
        candidate["en"][i] = result["translation"]
        candidate["issues"] = checks(r, candidate)
        if any(lang == "en" and slot == i for lang, slot, _ in candidate["issues"]):
            raise ValueError(
                f"区間 {i}: 再翻訳が検証を通過しなかったため、直前の訳文を保持しました"
            )
        candidate["segment_models"][str(i)] = strong
        candidate["term_candidates"] = term_candidates(r, candidate["en"])
        atomic(path, candidate)
        d = candidate
    return f"{len(indices)} 区間を再翻訳"


def generate(nid, force=False, stop=lambda: False):
    from edition_pipeline import process

    return process(nid, "verify", force, stop)


if __name__ == "__main__":
    from edition_pipeline import main as run_structured

    raise SystemExit(run_structured())
