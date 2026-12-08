"""Source-bound identities and editorial policies for offline editions."""

from __future__ import annotations

from collections import Counter, defaultdict
from difflib import SequenceMatcher
import html
import re
import unicodedata
from decimal import Decimal

import editions

GENRES = {
    "philosophy": "Preserve distinctions, questions and the author's coined vocabulary.",
    "criticism": "Preserve the speaker, target, criticism, register and force.",
    "research": "Keep observations, hypotheses and evidence distinct. Preserve quantities and qualifications.",
    "technical": "Keep identifiers, dependencies, directions and terminology exact.",
    "lyrics": "Keep each line, repetition, voice, rhythm and mixed-language refrain at its original position.",
    "poetry": "Keep lineation, silence, fragments, imagery, repetition and ambiguity.",
    "short": "Preserve ellipsis and brevity; do not expand a fragment into an argument.",
    "notice": "Retain the speaker, audience, names, dates and destination of each link.",
}
LITERARY = {"lyrics", "poetry"}
JP = re.compile(r"[ぁ-んァ-ヶ一-龯々]")
URL = re.compile(r'https?://[^\s<>"「」]+', re.I)
QUOTE = re.compile(r"「([^「」]+)」|『([^『』]+)』|“([^“”]+)”")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
MONTHS = "january february march april may june july august september october november december".split()
MONTH_LABEL = "|".join(
    sorted({v for m in MONTHS for v in (m, m[:3])}, key=len, reverse=True)
)
DATE_FORMS = [
    re.compile(r"(?P<y>\d{4})年\s*(?P<m>\d{1,2})月\s*(?P<d>\d{1,2})日"),
    re.compile(r"(?<!\d)(?P<y>\d{4})[-/](?P<m>\d{1,2})[-/](?P<d>\d{1,2})(?!\d)"),
    re.compile(
        rf"\b(?P<m>{MONTH_LABEL})\.?\s+(?P<d>\d{{1,2}})(?:st|nd|rd|th)?[,]?\s+(?P<y>\d{{4}})\b",
        re.I,
    ),
    re.compile(
        rf"\b(?P<d>\d{{1,2}})(?:st|nd|rd|th)?\s+(?P<m>{MONTH_LABEL})\.?[,]?\s+(?P<y>\d{{4}})\b",
        re.I,
    ),
]

SCALES = {
    "千": 1000,
    "万": 10000,
    "億": 100000000,
    "兆": 1000000000000,
    "thousand": 1000,
    "million": 1000000,
    "billion": 1000000000,
    "trillion": 1000000000000,
}
SMALL_WORDS = dict(
    zip(
        "zero one two three four five six seven eight nine ten eleven twelve".split(),
        range(13),
    )
)
SMALL_WORDS.update(
    zip(
        "first second third fourth fifth sixth seventh eighth ninth tenth".split(),
        range(1, 11),
    )
)
SMALL_WORDS.update(single=1, once=1, twice=2)
SMALL_WORD = re.compile(r"\b(?:" + "|".join(SMALL_WORDS) + r")\b", re.I)


def quantities(text):
    dates = []

    def date(match):
        y, m, d = match.group("y", "m", "d")
        month = (
            int(m)
            if m.isdigit()
            else next(i for i, v in enumerate(MONTHS, 1) if v.startswith(m.lower()))
        )
        dates.append((int(y), month, int(d)))
        return " "

    text = unicodedata.normalize("NFKC", text).replace("−", "-")
    for form in DATE_FORMS:
        text = form.sub(date, text)
    numbers = []
    for raw, unit in re.findall(
        r"(?<!\d)(-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?:\s*(千|万|億|兆|thousand\b|million\b|billion\b|trillion\b))?",
        text,
        re.I,
    ):
        numbers.append(Decimal(raw.replace(",", "")) * SCALES.get(unit.lower(), 1))
    return sorted(dates), sorted(numbers)


def same_quantities(source, candidate):
    expected = quantities(source)
    if expected == quantities(candidate):
        return True
    # Japanese uses Arabic numerals for short counters where idiomatic English
    # spells the same count out. Compare both complete inventories, including scale.
    if not expected[1]:
        return False
    text = re.sub(r"\bone of a kind\b", "unique", candidate, flags=re.I)
    normalized = SMALL_WORD.sub(lambda m: str(SMALL_WORDS[m[0].lower()]), text)
    return expected == quantities(normalized)


ROMAN = re.compile(r"(?<![A-Za-z])[A-Z][A-Za-z0-9]*(?:[ -][A-Z][A-Za-z0-9]*)*")
JP_NAME = re.compile(r"[ァ-ヴー]{3,}")
TAG = re.compile(r"<(/?)([a-z0-9]+)\b", re.I)
BLOCKS = {
    "p",
    "div",
    "li",
    "dt",
    "dd",
    "blockquote",
    "figcaption",
    "pre",
    "code",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
}
VOID = {
    "br",
    "hr",
    "img",
    "wbr",
    "source",
    "embed",
    "input",
    "meta",
    "link",
    "area",
    "base",
    "col",
    "param",
    "track",
}


def genre(r, policy):
    override = policy.get("genres", {}).get(r["id"])
    if override:
        return override
    t, body = r["title"], r["html"]
    if re.search(r"[-－]\s*jinn pro(?:ject|jecr)|【歌詞】", t, re.I):
        return "lyrics"
    if any("jinnproject1.bandcamp.com/track/" in link for link in r.get("links", [])):
        lines = editions.segments(r)[2][1:]
        if len(lines) >= 8 and sum(len(s.strip()) <= 36 for s in lines) >= 0.8 * len(
            lines
        ):
            return "lyrics"
    if r["id"] in policy["literary"] or re.search("【詩】|散文詩|自由詩", t):
        return "poetry"
    if re.search("お知らせ|告知|プロフィール|英語展開|投稿を始めて", t):
        return "notice"
    if re.search("検証|研究ノート|仮説", t):
        return "research"
    if re.search("実装|アルゴリズム|ブリッジ|ブロックチェーン|DAO", t):
        return "technical"
    if len(re.sub("<[^>]+>", "", body)) < 250:
        return "short"
    if re.search("社会|政治|制度|政党|経済|資本|批判|少子化|企業|収益|市場", t):
        return "criticism"
    return "philosophy"


def facts(s, terms):
    labeled = re.findall(
        r"[一-龯々]{2,8}(?=教授|博士|氏|さん|先生)|[一-龯々]{2,10}(?:大学|研究所|民主党|共和国)",
        s,
    )
    return dict(
        numbers=NUMBER.findall(unicodedata.normalize("NFKC", s)),
        dates=re.findall(
            r"\d{2,4}年(?:\d{1,2}月(?:\d{1,2}日)?)?|\d{1,2}月\d{1,2}日", s
        ),
        names=list(dict.fromkeys(ROMAN.findall(s) + JP_NAME.findall(s) + labeled)),
        quotes=[next(v for v in g if v) for g in QUOTE.findall(s)],
        urls=URL.findall(s),
        terms={k: v for k, v in terms.items() if k in s},
    )


def pieces(text, literary):
    pattern = (
        r"\r\n|\n|\r"
        if literary
        else r"(?:[。！？]+[」』”’]*|(?<=[.!?])(?=\s+[A-Z])|\r\n|\n|\r)"
    )
    start = 0
    for m in re.finditer(pattern, text):
        end = m.start() if "\n" in m.group() or "\r" in m.group() else m.end()
        if end > start:
            yield text[start:end]
        if end < m.end():
            yield text[end : m.end()]
        start = m.end()
    if text[start:]:
        yield text[start:]


def plan(r, policy, previous=None):
    kind = genre(r, policy)
    terms = editions.glossary(r)
    parts, positions, words = editions.segments(r)
    spans = {i: (start, count) for i, start, count in positions}
    rows = []
    stack = []
    section = ""
    physical_line = 0

    def add(text, slot, role, anchor, block):
        rows.append(
            dict(
                text=text,
                slot=slot,
                role=role,
                anchor=anchor,
                block=block,
                section=section,
                physical_line=physical_line,
            )
        )

    add(words[0], 0, "title", "title", "title")
    block = 0
    for i, part in enumerate(parts):
        if i % 2:
            tag = TAG.match(part)
            if not tag:
                continue
            close, name = tag.groups()
            if close:
                if any(n == name for n, _ in stack):
                    while stack.pop()[0] != name:
                        pass
            elif name == "br":
                physical_line += 1
            elif name not in VOID:
                anchor = re.search(r'\bid="([^"]+)"', part)
                stack.append((name, html.unescape(anchor[1]) if anchor else ""))
                if name in BLOCKS:
                    block += 1
            continue
        if i not in spans:
            continue
        start, count = spans[i]
        tags = [n for n, _ in stack]
        anchor = next((a for n, a in reversed(stack) if a and n in BLOCKS), "")
        role = (
            "heading"
            if any(re.fullmatch(r"h[1-6]", n) for n in tags)
            else "caption"
            if "figcaption" in tags
            else "quotation"
            if "blockquote" in tags
            else "line"
            if kind in LITERARY
            else "sentence"
        )
        for slot in range(start, start + count):
            for s in pieces(words[slot], kind in LITERARY):
                add(s, slot, role, anchor, block)
            if role == "heading":
                section = words[slot]
    # Retain identities across insertions and source revisions. Never recycle retired IDs.
    old = (previous or {}).get("rows", [])
    key = lambda row: (row["anchor"], row["role"], row["text"])
    matcher = SequenceMatcher(
        None, [key(x) for x in old], [key(x) for x in rows], autojunk=False
    )
    for op, a, b, c, d in matcher.get_opcodes():
        if op == "equal":
            for before, now in zip(old[a:b], rows[c:d]):
                now["id"] = before["id"]
        elif op == "replace" and b - a == d - c:
            for before, now in zip(old[a:b], rows[c:d]):
                if (
                    before["role"] == now["role"]
                    and before["anchor"] == now["anchor"]
                    and (
                        before["anchor"]
                        or SequenceMatcher(None, before["text"], now["text"]).ratio()
                        >= 0.55
                    )
                ):
                    now["id"] = before["id"]
    used = set((previous or {}).get("used", [])) | {x["id"] for x in old}
    old_keys = defaultdict(list)
    assigned = {x["id"] for x in rows if "id" in x}
    for x in old:
        if x["id"] not in assigned:
            old_keys[key(x)].append(x["id"])
    counts = Counter()
    for x in rows:
        k = key(x)
        if "id" not in x and old_keys[k]:
            x["id"] = old_keys[k].pop(0)
        if "id" not in x:
            while True:
                counts[k] += 1
                uid = "s" + editions.digest([r["id"], k, counts[k]])[:14]
                if uid not in used:
                    break
            x["id"] = uid
        used.add(x["id"])
        x["facts"] = facts(x["text"], terms)
    last_block = last_line = None
    end_sentence = True
    for x in rows:
        block_key = (x["block"], x["role"] == "title")
        line_key = (block_key, x["physical_line"])
        if block_key != last_block:
            paragraph = "p-" + x["id"]
            end_sentence = True
        if line_key != last_line:
            line = "l-" + x["id"]
        if end_sentence or (kind in LITERARY and line_key != last_line):
            sentence = "t-" + x["id"]
        x.update(paragraph_id=paragraph, line_id=line, sentence_id=sentence)
        end_sentence = bool(re.search(r'[。！？.!?][」』”’"]*\s*$', x["text"]))
        last_block, last_line = block_key, line_key
    return dict(
        id=r["id"],
        source_hash=r["source_hash"],
        genre=kind,
        rows=rows,
        used=sorted(used),
        links=[html.unescape(x) for x in re.findall(r'href="([^"]+)"', r["html"])],
    )


def edit(text, kind):
    if kind in LITERARY or not text.strip():
        return text
    # Remove zero-width BOMs and trailing horizontal padding only. Keep paragraph breaks,
    # internal typography, quoted spellings and authorial repetitions.
    if QUOTE.search(text):
        return text
    return re.sub(r"[\t ]{2,}(?=\r?$)", " ", text.replace("\ufeff", "")) or text


def inline_sentences(rows, selected):
    wanted = {x["sentence_id"] for x in selected}
    grouped = defaultdict(list)
    for row in rows:
        if row["sentence_id"] in wanted:
            grouped[row["sentence_id"]].append(row)
    return [
        group
        for group in grouped.values()
        if len({x["slot"] for x in group}) > 1
        and len({x["physical_line"] for x in group}) == 1
    ]


def duplicated_inline(rows, values, kind):
    if kind in LITERARY:
        return []
    duplicates = []
    for group in inline_sentences(rows, rows):
        for a, b in zip(group, group[1:]):
            if (
                a["text"] in b["text"]
                or b["text"] in a["text"]
                or not JP.search(a["text"] + b["text"])
            ):
                continue
            left = re.findall(r"[a-z]+", values[a["id"]]["en"].casefold())
            right = re.findall(r"[a-z]+", values[b["id"]]["en"].casefold())
            for length in range(min(len(left), len(right)), 3, -1):
                if left[-length:] == right[:length]:
                    duplicates.append((a["id"], b["id"], " ".join(right[:length])))
                    break
    return duplicates


def assemble(structure, values, lang):
    expected = {r["id"] for r in structure["rows"]}
    if set(values) != expected:
        raise ValueError("Incomplete or foreign segment IDs")
    slots = defaultdict(list)
    for row in structure["rows"]:
        v = values[row["id"]][lang]
        if row["text"].strip() and not v.strip():
            raise ValueError("Empty translation " + row["id"])
        slots[row["slot"]].append(v)

    def join(items):
        out = ""
        for item in items:
            if (
                lang == "en"
                and item
                and out
                and not out[-1].isspace()
                and not item[0].isspace()
                and item[0].isalnum()
            ):
                out += " "
            out += item
        return out

    return [join(slots[i]) for i in range(len(slots))]
