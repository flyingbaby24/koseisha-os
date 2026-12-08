"""Derived layout and translation units from the approved, sanitized HTML."""

from collections import Counter
import html
from html.parser import HTMLParser
import re

import editions as ed
from edition_segments import LITERARY, facts
from sanitize import ALLOWED, VOID

BOUNDARIES = {
    "p",
    "div",
    "pre",
    "blockquote",
    "ul",
    "ol",
    "li",
    "table",
    "thead",
    "tbody",
    "tr",
    "td",
    "th",
    "figure",
    "figcaption",
    "caption",
    "br",
    "hr",
    "img",
    *(f"h{i}" for i in range(1, 7)),
}
E = html.escape


class SourceHTML(HTMLParser):
    """The importer's allow-list applies before this parser; never accept model HTML."""

    def __init__(self, markup):
        super().__init__(convert_charrefs=True)
        self.tokens = []
        self.stack = []
        self.feed(markup)
        self.close()
        while self.stack:
            self.handle_endtag(self.stack[-1])

    def handle_starttag(self, tag, attrs):
        if tag not in ALLOWED:
            raise ValueError("Unexpected source tag " + tag)
        self.tokens.append(("open", tag, dict(attrs)))
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.stack:
            while self.stack:
                name = self.stack.pop()
                self.tokens.append(("close", name, {}))
                if tag == name:
                    break

    def handle_data(self, data):
        self.tokens.append(("text", data, {}))


def tag_html(kind, tag, attrs):
    if kind == "text":
        return E(tag, quote=False)
    if kind == "close":
        return "</" + tag + ">"
    return "<" + tag + "".join(f' {k}="{E(v or "")}"' for k, v in attrs.items()) + ">"


def invariants(tokens, literary):
    text = "".join(tag for kind, tag, attrs in tokens if kind == "text")
    resources = [
        (tag, attrs)
        for kind, tag, attrs in tokens
        if kind == "open"
        and tag in {"img", "a", "blockquote", "pre", "code", "rt", "rp"}
    ]
    ids = [attrs["id"] for kind, _, attrs in tokens if kind == "open" and "id" in attrs]
    breaks = [
        tag for kind, tag, _ in tokens if kind == "open" and tag in {"br", "p", "div"}
    ]
    return (
        text if literary else text.split(),
        resources,
        ids,
        breaks if literary else None,
    )


def formatted(record, genre):
    literary = genre in LITERARY
    before = SourceHTML(record["html"]).tokens
    markup = record["html"] if literary else ed.prose_layout(record["html"])[0]
    tokens = SourceHTML(markup).tokens
    result, headings, mapping = [], [], []
    hierarchy = []
    ignore = []
    for kind, tag, attrs in tokens:
        if kind == "open" and tag == "span":
            ignore.append(not attrs)
            if ignore[-1]:
                continue
        elif kind == "close" and tag == "span" and ignore.pop():
            continue
        if re.fullmatch("h[1-6]", tag) and kind != "text":
            if kind == "open":
                level = int(tag[1])
                while hierarchy and hierarchy[-1] >= level:
                    hierarchy.pop()
                hierarchy.append(level)
                last_level = min(6, len(hierarchy) + 1)
                mapping.append("h" + str(last_level))
                tag = mapping[-1]
                headings.append(
                    {"id": attrs.get("id", ""), "text": "", "level": last_level}
                )
            else:
                tag = mapping.pop()
        if mapping and kind == "text":
            headings[-1]["text"] += tag
        result.append(tag_html(kind, tag, attrs))
    output = "".join(result)
    if invariants(before, literary) != invariants(SourceHTML(output).tokens, literary):
        raise ValueError(
            "Formatted source text, anchors, quotations, lines or resources changed"
        )
    return output, [h for h in headings if h["id"] and h["text"].strip()]


def contents(markup, headings):
    if headings:
        return headings
    paragraphs = []
    paragraph = None
    for kind, tag, attrs in SourceHTML(markup).tokens:
        if kind == "open" and tag == "p":
            paragraph = {"id": attrs.get("id"), "text": "", "level": 2}
        elif kind == "text" and paragraph is not None:
            paragraph["text"] += tag
        elif kind == "close" and tag == "p" and paragraph is not None:
            text = paragraph["text"].strip()
            if (
                paragraph["id"]
                and text
                and not text.startswith(("http://", "https://"))
            ):
                paragraph["text"] = text[:38] + ("…" if len(text) > 38 else "")
                paragraphs.append(paragraph)
            paragraph = None
    if len(paragraphs) > 6:
        paragraphs = [
            paragraphs[round(i * (len(paragraphs) - 1) / 5)] for i in range(6)
        ]
    return paragraphs or [{"id": "article-body", "text": "本文", "level": 2}]


def inline_evidence(tokens):
    spans, active = [], []
    for kind, value, attrs in tokens:
        if kind == "open" and value in {
            "a",
            "strong",
            "b",
            "em",
            "i",
            "sup",
            "sub",
            "code",
        }:
            span = {"tag": value, "text": ""}
            if value == "a":
                span["href"] = attrs.get("href", "")
            spans.append(span)
            active.append(span)
        elif kind == "close" and active and active[-1]["tag"] == value:
            active.pop()
        elif kind == "text":
            for span in active:
                span["text"] += value
    return spans


def units(record, genre, terms):
    """Collect original text across inline tags, preserving the markup outside inference.

    A lexical marker has an approved English rendering. An inline marker maps to an
    original tag. Both are validated before translated text can be rendered.
    """
    stream, rows, current, counts = [], [], [], Counter()
    literary = genre in LITERARY

    def flush(role="body"):
        if not current:
            return
        plain = "".join(v for k, v, a in current if k == "text")
        if not plain.strip():
            stream.extend(("html", tag_html(*t)) for t in current)
            current.clear()
            return
        locks, parts = [], []
        source_facts = facts(plain, terms)
        lex = {v: v for v in source_facts["names"] if v.isascii()}
        lex.update({k: v for k, v in source_facts["terms"].items()})
        lex.update({v: v for v in source_facts["urls"]})
        pattern = "|".join(
            re.escape(v) for v in sorted(lex, key=len, reverse=True) if v
        )
        pattern = (
            pattern + "|" if pattern else ""
        ) + r"https?://[^\s<>「」]+|[0-9０-９]+(?:[.,][0-9０-９]+)*|[「」『』]"

        def add_lock(value, is_tag=False):
            index = len(locks)
            locks.append({"value": value, "html": is_tag})
            return f"⟦{index}⟧"

        for kind, value, attrs in current:
            if kind != "text":
                parts.append(add_lock(tag_html(kind, value, attrs), True))
                continue
            cursor = 0
            for match in re.finditer(pattern, value):
                token = match[0]
                parts.extend(
                    [
                        value[cursor : match.start()],
                        add_lock(
                            lex.get(
                                token,
                                {"「": "“", "」": "”", "『": "‘", "』": "’"}.get(
                                    token, token
                                ),
                            )
                        ),
                    ]
                )
                cursor = match.end()
            parts.append(value[cursor:])
        key = ed.digest([record["id"], role, plain])[:16]
        counts[key] += 1
        sid = f"{key}-{counts[key]}"
        rows.append(
            dict(
                id=sid,
                role=role,
                source=plain,
                protected="".join(parts),
                locks=locks,
                facts=source_facts,
                inline=inline_evidence(current),
            )
        )
        stream.append(("unit", sid))
        current.clear()

    current.append(("text", record["title"], {}))
    flush("title")
    for kind, tag, attrs in SourceHTML(record["html"]).tokens:
        if kind != "text" and tag in BOUNDARIES:
            flush()
            stream.append(("html", tag_html(kind, tag, attrs)))
        elif kind == "text" and literary and re.search(r"[\r\n]", tag):
            for part in re.split(r"(\r\n|\r|\n)", tag):
                if part in {"\r", "\n", "\r\n"}:
                    flush()
                    stream.append(("html", part))
                elif part:
                    current.append(("text", part, {}))
        else:
            current.append((kind, tag, attrs))
    flush()
    return rows, stream


MARK = re.compile(r"⟦(\d+)⟧")


def restore(row, candidate):
    if not isinstance(candidate, str) or not candidate.strip():
        raise ValueError("Empty translation")
    found = [int(m) for m in MARK.findall(candidate)]
    if sorted(found) != list(range(len(row["locks"]))):
        raise ValueError("Missing, duplicated or added protected element")
    fixed = [
        n
        for n in found
        if row["locks"][n]["html"] or row["locks"][n]["value"] in "“”‘’"
    ]
    if fixed != sorted(fixed) or re.search(r"[⟦⟧]", MARK.sub("", candidate)):
        raise ValueError("Protected markup or quotation order changed")

    def expand(m):
        item = row["locks"][int(m[1])]
        return item["value"] if item["html"] else E(item["value"], quote=False)

    return MARK.sub(expand, E(candidate, quote=False))


def align(row, translation):
    """Project whole-unit wrappers or a uniquely attested target literal back onto source markup."""
    template = row["protected"]
    result = translation.strip()
    wrappers = []
    while True:
        outer = re.fullmatch(r"⟦(\d+)⟧(.+)⟦(\d+)⟧", template, re.S)
        if not outer:
            break
        left, right = int(outer[1]), int(outer[3])
        a, b = (row["locks"][i]["value"] for i in (left, right))
        opening = re.match(r"<([a-z]+)(?: |>)", a)
        if not (
            (opening and b == "</" + opening[1] + ">")
            or (a, b) in {("“", "”"), ("‘", "’")}
        ):
            break
        # An adjacent closing/opening pair inside means the tags are siblings.
        if opening and any(
            lock["value"] == b for lock in row["locks"][left + 1 : right]
        ):
            break
        if a in {"“", "‘"} and any(
            lock["value"] == b for lock in row["locks"][left + 1 : right]
        ):
            break
        lmark, rmark = f"⟦{left}⟧", f"⟦{right}⟧"
        if result.startswith(lmark) and result.endswith(rmark):
            result = result[len(lmark) : -len(rmark)].strip()
        elif lmark in result or rmark in result:
            break
        elif (
            a in {"“", "‘"}
            and len(result) > 1
            and (result[0], result[-1])
            in {('"', '"'), ("'", "'"), ("“", "”"), ("‘", "’")}
        ):
            result = result[1:-1].strip()
        wrappers.append((left, right))
        template = outer[2]
    skip = {i for pair in wrappers for i in pair}
    numbers = "zero one two three four five six seven eight nine ten".split()
    for i, lock in enumerate(row["locks"]):
        marker = f"⟦{i}⟧"
        if i in skip or marker in result or lock["html"]:
            continue
        value = lock["value"]
        if value in {"“", "”", "‘", "’"}:
            continue
        variants = [value]
        unit = re.search(
            re.escape(marker) + r"(週間|年(?:間)?|日(?:間)?|時間|分間|秒間)",
            row["protected"],
        )
        if value == "1" and unit:
            noun = {
                "週間": "week",
                "年": "year",
                "年間": "year",
                "日": "day",
                "日間": "day",
                "時間": "hour",
                "分間": "minute",
                "秒間": "second",
            }[unit[1]]
            # Only an indefinite article attached to the same singular unit means one.
            pattern = r"\b(?:a|an)(?=\s+" + noun + r"\b)"
            if len(list(re.finditer(pattern, result, re.I))) == 1 and not re.search(
                r"\b(?:1|one)\b", result, re.I
            ):
                result = re.sub(pattern, lambda _: marker, result, count=1, flags=re.I)
                continue
        if value in {str(n) for n in range(len(numbers))}:
            variants.append(numbers[int(value)])
        pattern = (
            r"(?<![\w⟦])(?:" + "|".join(re.escape(v) for v in variants) + r")(?![\w⟧])"
        )
        matches = list(re.finditer(pattern, result, re.I))
        if len(matches) == 1:
            m = matches[0]
            result = result[: m.start()] + marker + result[m.end() :]
    for left, right in reversed(wrappers):
        result = f"⟦{left}⟧" + result + f"⟦{right}⟧"
    return result
