"""Read a note.com export (WordPress WXR) with a real XML parser."""
from __future__ import annotations

import datetime as dt
import re
import xml.etree.ElementTree as ET
import zipfile
import pathlib

NS = {
    "content": "http://purl.org/rss/1.0/modules/content/",
    "excerpt": "http://wordpress.org/export/1.2/excerpt/",
    "wp": "http://wordpress.org/export/1.2/",
    "dc": "http://purl.org/dc/elements/1.1/",
}
ID_PATTERN = re.compile(r"^n[0-9a-f]{6,20}$")
MAX_MEMBER = 512 * 1024 * 1024


class ExportError(Exception):
    pass


def safe_extract(zip_path: pathlib.Path, target: pathlib.Path) -> list[str]:
    """Extract without following paths out of the target. The ZIP itself is only read."""
    names = []
    root = target.resolve()
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            name = info.filename.replace("\\", "/")
            if info.is_dir():
                continue
            dest = (target / name).resolve()
            if root not in dest.parents:
                raise ExportError(f"Unsafe path in ZIP: {info.filename!r}")
            if info.file_size > MAX_MEMBER:
                raise ExportError(f"ZIP member too large: {info.filename!r}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not (dest.exists() and dest.stat().st_size == info.file_size):
                with archive.open(info) as src, dest.open("wb") as out:
                    while block := src.read(1 << 20):
                        out.write(block)
            names.append(name)
    return names


def _text(item: ET.Element, path: str) -> str:
    node = item.find(path, NS)
    return (node.text or "") if node is not None else ""


def _iso(local: str, gmt: str, offset_hours: int) -> tuple[str, str]:
    """Return (UTC ISO, local ISO with offset). note exports both local and GMT stamps."""
    fmt = "%Y-%m-%d %H:%M:%S"
    tz = dt.timezone(dt.timedelta(hours=offset_hours))
    try:
        utc = dt.datetime.strptime(gmt, fmt).replace(tzinfo=dt.timezone.utc)
    except ValueError:
        try:
            utc = dt.datetime.strptime(local, fmt).replace(tzinfo=tz).astimezone(dt.timezone.utc)
        except ValueError:
            return "", ""
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ"), utc.astimezone(tz).isoformat(timespec="seconds")


def parse_export(xml_paths: list[pathlib.Path], offset_hours: int = 9) -> dict:
    """Parse every XML part. Returns {'channel':…, 'items':[…], 'problems':[…]}."""
    items, problems, channel = [], [], {}
    for xml_path in sorted(xml_paths):
        try:
            # ElementTree does not resolve external entities or fetch DTDs.
            root = ET.parse(xml_path).getroot()
        except ET.ParseError as error:
            raise ExportError(f"{xml_path.name}: XML is not well formed ({error})") from error
        chan = root.find("channel")
        if chan is None:
            raise ExportError(f"{xml_path.name}: no <channel>")
        channel = channel or {
            "title": _text(chan, "title"),
            "link": _text(chan, "link"),
            "exported_at": _text(chan, "pubDate"),
            "generator": _text(chan, "generator"),
        }
        for position, item in enumerate(chan.findall("item")):
            guid = _text(item, "guid").strip()
            link = _text(item, "link").strip()
            note_id = guid or link.rstrip("/").rsplit("/", 1)[-1]
            published, published_local = _iso(_text(item, "wp:post_date"), _text(item, "wp:post_date_gmt"), offset_hours)
            modified, modified_local = _iso(_text(item, "wp:post_modified"), _text(item, "wp:post_modified_gmt"), offset_hours)
            record = {
                "id": note_id,
                "title": _text(item, "title"),
                "source_url": link,
                "creator": _text(item, "dc:creator"),
                "status": _text(item, "wp:status").strip(),
                "post_type": _text(item, "wp:post_type").strip(),
                "post_password": _text(item, "wp:post_password"),
                "published": published,
                "published_local": published_local,
                "modified": modified or published,
                "modified_local": modified_local or published_local,
                "raw_html": _text(item, "content:encoded"),
                "wp_post_id": _text(item, "wp:post_id").strip(),
                "source_file": xml_path.name,
                "source_position": position,
            }
            if not ID_PATTERN.match(note_id):
                problems.append({"kind": "invalid_id", "id": note_id, "file": xml_path.name, "position": position})
            items.append(record)
    return {"channel": channel, "items": items, "problems": problems}


def dedupe(items: list[dict]) -> tuple[list[dict], list[dict]]:
    """Keep one record per ID (the most recently modified); report the rest."""
    best: dict[str, dict] = {}
    duplicates = []
    for item in items:
        current = best.get(item["id"])
        if current is None:
            best[item["id"]] = item
            continue
        keep, drop = (item, current) if item["modified"] > current["modified"] else (current, item)
        best[item["id"]] = keep
        duplicates.append({"id": item["id"], "kept_modified": keep["modified"], "dropped_modified": drop["modified"]})
    return list(best.values()), duplicates
