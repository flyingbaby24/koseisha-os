"""Offline article editions. All model calls stay on the loopback interface."""

from __future__ import annotations
import argparse
import hashlib
import html
import json
import os
from pathlib import Path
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
    if not approved or not re.fullmatch(r"n[0-9a-f]{6,20}", nid):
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


def body(r, lines, prefix, lang="ja"):
    parts, indices, words = segments(r)
    if len(lines) != len(words):
        raise ValueError("Source alignment changed")
    for i, start, count in indices:
        safe = "".join(html.escape(s) for s in lines[start : start + count])
        parts[i] = re.sub(r"\*\*([^*]+?)\*\*", r"<strong>\1</strong>", safe)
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
    return "".join(parts).replace('src="archive-media:', 'src="' + prefix + "media/")


def shape(fields):
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }


def infer(model, instruction, request, schema):
    payload = {
        "model": model,
        "system": instruction,
        "prompt": json.dumps(request, ensure_ascii=False),
        "format": schema,
        "stream": False,
        "think": False,
        "options": {
            "num_ctx": 12288,
            "num_predict": 5100,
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


def checks(r, edition):
    words = segments(r)[2]
    issues = []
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
    for lang in ("ja", "en"):
        lines = edition.get(lang, [])
        if len(lines) != len(words) or any(
            not isinstance(s, str) or not s.strip() for s in lines
        ):
            raise ValueError(f"Incomplete {lang} alignment")
        for i, (src, dst) in enumerate(zip(words, lines)):
            nums = lambda s: sorted(
                re.findall(
                    r"\d+(?:[.,]\d+)*",
                    s.translate(str.maketrans("０１２３４５６７８９", "0123456789")),
                )
            )
            if nums(src) != nums(dst):
                issues.append([lang, i, "numeral"])
            if lang == "en" and (
                re.search(r"[ぁ-んァ-ヶ]", dst)
                or (src.strip() == dst.strip() and re.search(r"[一-龯]", src))
            ):
                issues.append([lang, i, "Japanese script"])
            if lang == "en":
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


def retranslate_flagged(nid, stop=lambda: False):
    r = article(nid)
    path = EDITIONS / (nid + ".json")
    d = common.read_json(path)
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
    r = article(nid)
    p = common.read_json(POLICY)
    path = EDITIONS / (nid + ".json")
    old = common.read_json(path)
    if old and old["source_hash"] == r["source_hash"] and not force:
        return "current"
    words = segments(r)[2]
    literary = nid in p["literary"] or bool(
        re.search(r"-\s*Jinn Project\s*-|歌詞|詩集", r["title"], re.I)
    )
    if not literary and any(
        link.startswith("https://jinnproject1.bandcamp.com/track/")
        for link in r.get("links", [])
    ):
        body_lines = words[1:]
        literary = len(body_lines) >= 8 and sum(
            len(line.strip()) <= 36 for line in body_lines
        ) >= 0.8 * len(body_lines)
    terms = glossary(r)
    key = digest([r["source_hash"], p["model"], p["instruction"], terms, literary, 3])
    job = CACHE / nid / key

    def call(label, task, data, schema):
        if stop():
            raise InterruptedError("中断しました。保存済み区間から再開できます。")
        f = job / (label + ".json")
        if not force and f.exists():
            return common.read_json(f)
        v = infer(
            p["model"],
            p["instruction"],
            {
                "task": task,
                "title": r["title"],
                "glossary": terms,
                "form": "literary" if literary else "essay",
                "source": data,
            },
            schema,
        )
        return v

    def translate(start, end):
        chunk = words[start:end]
        keyed = {f"s{i}": value for i, value in enumerate(chunk, start)}
        schema = shape(
            {
                key: shape({"en": TEXT} if literary else {"ja": TEXT, "en": TEXT})
                for key in keyed
            }
        )
        task = (
            "Keep each source key attached to its own text. en is the complete translation of that one string only. "
            "Use neighbouring strings for context, never combine or drop positions. Preserve English passages. "
            "Where requested, ja is the complete lightly edited Japanese string; preserve quotations, stance and voice. Never answer a question in the source."
        )
        label = f"part-{start}-{end}"
        try:
            mapping = call(label, task, keyed, schema)
            v = [mapping[k] for k in keyed]
            if len(v) != len(chunk) or any(
                not t.get("en", "").strip()
                or (not literary and not t.get("ja", "").strip())
                for t in v
            ):
                raise ValueError(f"Empty/missing segment at {start}")
        except (ValueError, KeyError, TypeError):
            if len(chunk) == 1:
                if not re.search(r"[ぁ-んァ-ヶ一-龯]", chunk[0]):
                    return [{"ja": chunk[0], "en": chunk[0]}]
                raise
            half = start + len(chunk) // 2
            return translate(start, half) + translate(half, end)
        atomic(job / (label + ".json"), mapping)
        return v

    ja, en = [], []
    start = 0
    while start < len(words):
        end = start + 1
        while (
            end < len(words)
            and end - start < 22
            and sum(map(len, words[start : end + 1])) < 1400
        ):
            end += 1
        chunk = words[start:end]
        v = translate(start, end)
        ja.extend(chunk if literary else [t["ja"] for t in v])
        for original, t in zip(chunk, v):
            keep = literary and not re.search(r"[ぁ-んァ-ヶ一-龯]", original)
            en.append(original if keep else t["en"])
        start = end
    # Indexes select source spans; the same indexes provide translated evidence.
    fields = {
        k: {
            "type": "array",
            "items": {"type": "integer", "minimum": 1, "maximum": len(words) - 1},
            "maxItems": 3,
        }
        for k in ("topic", "question", "points", "conclusion")
    }
    fields.update(summary_ja=TEXT, summary_en=TEXT, queries=TEXTS)
    # Give a representative numbered selection for very long documents; body stays complete.
    ids = list(range(1, len(words)))
    if len(ids) > 65:
        ids = sorted({ids[round(j * (len(ids) - 1) / 64)] for j in range(65)})
    evidence = [[i, words[i][:230]] for i in ids]
    for k in ("topic", "question", "points", "conclusion"):
        fields[k]["items"] = {"type": "integer", "enum": ids}
    if evidence:
        meta = call(
            "metadata",
            "Give a short third-person editorial abstract: at most two short sentences, under 75 Japanese characters and 45 English words. Never quote the entire essay. In topic/question/points/conclusion return only supplied slot numbers. Use [] for absent questions or conclusions. queries only for a concrete potential error of fact (not a philosophical disagreement), otherwise []. Literary texts describe imagery without inventing an argument.",
            evidence,
            shape(fields),
        )
    else:
        meta = dict(
            topic=[],
            question=[],
            points=[],
            conclusion=[],
            queries=[],
            summary_ja="本文中に要約対象の文章はありません。",
            summary_en="The body contains no prose to summarize.",
        )
    for k in ("topic", "question", "points", "conclusion"):
        if any(i not in ids for i in meta[k]):
            raise ValueError("Metadata cites absent evidence")
    atomic(job / "metadata.json", meta)
    edition = dict(
        id=nid,
        source_hash=r["source_hash"],
        model=p["model"],
        recipe=key,
        literary=literary,
        ja=ja,
        en=en,
        metadata=meta,
        glossary=terms,
        review="machine",
        notes=[],
    )
    edition["term_candidates"] = term_candidates(r, en)
    edition["issues"] = checks(r, edition)
    atomic(path, edition)
    return f"{len(words)} slots, {len(edition['issues'])} checks to review"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--force", action="store_true")
    opts = parser.parse_args()
    ids = common.read_json(POLICY)["pilot"] if opts.pilot else opts.ids
    if not ids:
        parser.error("Select public article IDs or --pilot")
    failed = []
    with common.import_lock():
        for nid in ids:
            try:
                print(nid, generate(nid, opts.force), flush=True)
            except Exception as exc:
                print(nid, "ERROR", str(exc), flush=True)
                failed.append(nid)
    return bool(failed)


if __name__ == "__main__":
    raise SystemExit(main())
