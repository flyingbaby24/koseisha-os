"""Allow-list HTML sanitiser for article bodies.

Text is never rewritten: only markup outside the allow-list is removed. The
result also carries what a build needs (plain text, headings, images, links).
"""
from __future__ import annotations

import html
import re
import urllib.parse
from html.parser import HTMLParser

VOID = {"br", "hr", "img"}
ALLOWED = {
    "p", "br", "hr", "strong", "b", "em", "i", "u", "s", "del", "sub", "sup", "code", "pre",
    "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "blockquote", "figure", "figcaption",
    "img", "a", "table", "thead", "tbody", "tr", "th", "td", "caption", "span", "div", "ruby", "rt", "rp",
}
# Content of these is dropped together with the tag.
DROP_WITH_CONTENT = {"script", "style", "template", "noscript", "object", "form", "textarea", "select", "button", "svg", "math"}
# Embeds become a plain link to their source so nothing third-party runs on our origin.
EMBEDS = {"iframe", "embed", "video", "audio", "source"}
ATTRS = {
    "a": {"href", "title"},
    "img": {"src", "alt", "width", "height", "title"},
    "td": {"colspan", "rowspan"},
    "th": {"colspan", "rowspan", "scope"},
    "ol": {"start", "reversed"},
    "*": {"id", "lang"},
}
BLOCK = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "figure", "figcaption", "pre", "tr", "table", "ul", "ol", "div", "hr", "br"}
P_CLOSERS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "blockquote", "figure", "pre", "table", "hr", "div"}
SAFE_SCHEMES = {"http", "https", "mailto"}
ID_SAFE = re.compile(r"^[A-Za-z][A-Za-z0-9_\-:.]{0,80}$")
MEDIA_SCHEME = "archive-media:"


def _safe_url(value: str, image: bool = False) -> str | None:
    value = html.unescape(value or "").strip()
    if not value or any(ord(ch) < 32 for ch in value):
        return None
    if value.startswith("//"):
        value = "https:" + value
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme == "":
        return value if value.startswith(("/", "#")) and not image else (value if value.startswith("/") else None)
    if parsed.scheme.lower() not in (SAFE_SCHEMES - ({"mailto"} if image else set())):
        return None
    return value


class _Sanitizer(HTMLParser):
    def __init__(self, assets_prefix: str):
        super().__init__(convert_charrefs=True)
        self.assets_prefix = assets_prefix
        self.out: list[str] = []
        self.text: list[str] = []
        self.raw_text: list[str] = []
        self.stack: list[str] = []
        self.drop_depth = 0
        self.drop_tag = ""
        self.headings: list[dict] = []
        self.heading: dict | None = None
        self.images: list[dict] = []
        self.links: list[str] = []
        self.embeds: list[str] = []
        self.removed: dict[str, int] = {}
        self.ids: set[str] = set()
        self.heading_count = 0

    def _note(self, what: str) -> None:
        self.removed[what] = self.removed.get(what, 0) + 1

    def handle_starttag(self, tag, attrs):
        if self.drop_depth:
            if tag == self.drop_tag:
                self.drop_depth += 1
            return
        if tag in DROP_WITH_CONTENT:
            self.drop_depth, self.drop_tag = 1, tag
            self._note(f"tag:{tag}")
            return
        attrs = dict((k.lower(), v or "") for k, v in attrs)
        if tag in EMBEDS:
            src = _safe_url(attrs.get("src", ""))
            self._note(f"tag:{tag}")
            if src and src.startswith("http"):
                self.embeds.append(src)
                esc = html.escape(src, quote=True)
                self.out.append(f'<a class="ka-embed" href="{esc}" rel="noopener noreferrer nofollow" target="_blank">{esc}</a>')
            return
        if tag not in ALLOWED:
            self._note(f"tag:{tag}")
            return
        self._implied_end(tag)
        kept = []
        allowed = ATTRS.get(tag, set()) | ATTRS["*"]
        for key, value in attrs.items():
            if key not in allowed:
                if key not in ("name", "target", "rel", "contenteditable", "draggable", "class", "style", "data-src"):
                    self._note(f"attr:{key}")
                elif key == "style":
                    self._note("attr:style")
                continue
            if key == "id":
                if not ID_SAFE.match(value) or value in self.ids:
                    continue
                self.ids.add(value)
            elif key == "href":
                url = _safe_url(value)
                if url is None:
                    self._note("url:unsafe-href")
                    continue
                value = url
                self.links.append(url)
            elif key == "src":
                url = _safe_url(value, image=True)
                if url is None:
                    self._note("url:unsafe-src")
                    continue
                if url.startswith(self.assets_prefix):
                    name = url[len(self.assets_prefix):]
                    if "/" in name or "\\" in name or name.startswith("."):
                        self._note("url:unsafe-src")
                        continue
                    self.images.append({"kind": "local", "file": name})
                    value = MEDIA_SCHEME + name
                elif url.startswith("http"):
                    self.images.append({"kind": "external", "url": url})
                    value = url
                else:
                    self._note("url:unsafe-src")
                    continue
            elif key in ("width", "height", "colspan", "rowspan", "start"):
                if not value.isdigit():
                    continue
            kept.append((key, value))
        if tag == "img" and not any(k == "src" for k, _ in kept):
            self._note("img:no-src")
            return
        if tag == "img":
            if not any(k == "alt" for k, _ in kept):
                kept.append(("alt", ""))
            kept.append(("loading", "lazy"))
            kept.append(("decoding", "async"))
        if tag == "a" and any(k == "href" for k, _ in kept):
            href = dict(kept)["href"]
            if href.startswith("http"):
                kept += [("rel", "noopener noreferrer nofollow"), ("target", "_blank")]
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.heading_count += 1
            ident = dict(kept).get("id")
            if not ident:
                ident = f"sec-{self.heading_count}"
                while ident in self.ids:
                    ident += "x"
                self.ids.add(ident)
                kept.append(("id", ident))
            self.heading = {"level": int(tag[1]), "id": ident, "text": ""}
        rendered = "".join(f' {k}="{html.escape(v, quote=True)}"' for k, v in kept)
        self.out.append(f"<{tag}{rendered}>")
        if tag in BLOCK:
            self.text.append("\n")
        if tag not in VOID:
            self.stack.append(tag)

    def _implied_end(self, tag):
        """HTML's optional end tags: a new <li> ends the open one, a block ends an open <p>."""
        if tag == "li":
            for open_tag in reversed(self.stack):
                if open_tag in ("ul", "ol"):
                    break
                if open_tag == "li":
                    self.handle_endtag("li")
                    break
        elif tag in P_CLOSERS and "p" in self.stack:
            inner = self.stack[self.stack.index("p") + 1:] if self.stack.count("p") == 1 else []
            if not any(t in ("blockquote", "figure", "li", "td", "th", "div") for t in inner):
                self.handle_endtag("p")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in ALLOWED and tag not in VOID and self.stack and self.stack[-1] == tag and not self.drop_depth:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.drop_depth:
            if tag == self.drop_tag:
                self.drop_depth -= 1
            return
        if tag in VOID or tag not in ALLOWED or tag not in self.stack:
            return
        while self.stack:
            top = self.stack.pop()
            self.out.append(f"</{top}>")
            if top == tag:
                break
        if tag in BLOCK:
            self.text.append("\n")
        if self.heading and tag == f"h{self.heading['level']}":
            self.heading["text"] = re.sub(r"\s+", " ", self.heading["text"]).strip()
            if self.heading["text"]:
                self.headings.append(self.heading)
            self.heading = None

    def handle_data(self, data):
        if self.drop_depth:
            return
        self.raw_text.append(data)
        self.out.append(html.escape(data, quote=False))
        self.text.append(data)
        if self.heading is not None:
            self.heading["text"] += data

    def close(self):
        super().close()
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")


class _TextOnly(HTMLParser):
    """Independent text extraction, used to prove sanitising kept every character."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0
        self.skip_tag = ""

    def handle_starttag(self, tag, attrs):
        if self.skip:
            self.skip += tag == self.skip_tag
        elif tag in DROP_WITH_CONTENT or (tag == "a" and ("class", "ka-embed") in attrs):
            # ka-embed links are the only text the sanitiser adds (an embed's own URL).
            self.skip, self.skip_tag = 1, tag

    def handle_endtag(self, tag):
        if self.skip and tag == self.skip_tag:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def visible_text(markup: str) -> str:
    parser = _TextOnly()
    parser.feed(markup)
    parser.close()
    return "".join(parser.parts)


def sanitize(raw_html: str, assets_prefix: str = "/assets/") -> dict:
    parser = _Sanitizer(assets_prefix)
    parser.feed(raw_html or "")
    parser.close()
    clean = "".join(parser.out)
    plain = re.sub(r"[ \t　]*\n[\s]*", "\n", "".join(parser.text)).strip()
    return {
        "html": clean,
        "text": plain,
        "headings": parser.headings,
        "images": parser.images,
        "links": parser.links,
        "embeds": parser.embeds,
        "removed": dict(sorted(parser.removed.items())),
        # Every visible character of the source must survive, in order.
        "text_preserved": visible_text(raw_html or "") == visible_text(clean),
    }


class _BlockText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag == "a" and ("class", "ka-embed") in attrs:
            self.skip = 1
        if tag in BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == "a":
            self.skip = 0
        if tag in BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_to_text(clean_html: str) -> str:
    """Plain text of an already sanitised body, one block per line."""
    parser = _BlockText()
    parser.feed(clean_html)
    parser.close()
    return re.sub(r"[ \t\u3000]*\n[\s]*", "\n", "".join(parser.parts)).strip()
