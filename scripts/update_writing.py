"""Refresh Blog and TIL links in the profile README from the public Atom feeds."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from urllib.error import URLError
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
from urllib.parse import urlparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
ATOM = "http://www.w3.org/2005/Atom"
FEEDS = {
    "blog": "https://vanmassey.github.io/notes/blog.xml",
    "til": "https://vanmassey.github.io/notes/til.xml",
}
MARKERS = {
    "blog": ("<!-- latest-blog-start -->", "<!-- latest-blog-end -->"),
    "til": ("<!-- latest-til-start -->", "<!-- latest-til-end -->"),
}


class FeedError(ValueError):
    """Raised when a writing feed cannot safely update the profile README."""


@dataclass(frozen=True)
class Entry:
    title: str
    url: str
    date: str


def parse_feed(xml_text: str, limit: int = 3) -> list[Entry]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as error:
        raise FeedError(f"Invalid Atom feed: {error}") from error
    entries = []
    for node in root.findall(f"{{{ATOM}}}entry")[:limit]:
        title = node.findtext(f"{{{ATOM}}}title", "").strip()
        updated = node.findtext(f"{{{ATOM}}}updated", "").strip()
        link = next((item.get("href", "") for item in node.findall(f"{{{ATOM}}}link") if item.get("rel", "alternate") == "alternate"), "")
        parts = urlparse(link)
        if not title or not updated or parts.scheme != "https" or parts.netloc != "vanmassey.github.io" or not parts.path.startswith("/notes/"):
            raise FeedError("Each entry needs a title, date, and link within the notes site.")
        entries.append(Entry(title, link, updated[:10]))
    return entries


def escape_label(text: str) -> str:
    escaped = html.escape(text, quote=False)
    for character in ("\\", "[", "]", "*", "_", "`", "|"):
        escaped = escaped.replace(character, "\\" + character)
    return escaped


def render_entries(entries: list[Entry]) -> str:
    if not entries:
        return "_No posts yet._"
    return "\n".join(f"- [{escape_label(entry.title)}]({entry.url}) — {entry.date}" for entry in entries)


def replace_section(readme: str, kind: str, entries: list[Entry]) -> str:
    start, end = MARKERS[kind]
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.DOTALL)
    replacement = f"{start}\n{render_entries(entries)}\n{end}"
    updated, count = pattern.subn(lambda _: replacement, readme)
    if count != 1:
        raise FeedError(f"Expected exactly one {kind} marker pair, found {count}.")
    return updated


def fetch_feed(url: str) -> str:
    request = Request(url, headers={"User-Agent": "vanmassey-profile-readme", "Accept": "application/atom+xml, application/xml"})
    try:
        with urlopen(request, timeout=20) as response:
            return response.read().decode("utf-8")
    except (URLError, TimeoutError, UnicodeDecodeError) as error:
        raise FeedError(f"Could not read {url}: {error}") from error


def update_readme(readme: str, blog_xml: str, til_xml: str) -> str:
    blog = parse_feed(blog_xml)
    til = parse_feed(til_xml)
    return replace_section(replace_section(readme, "blog", blog), "til", til)


def main() -> None:
    original = README.read_text(encoding="utf-8")
    updated = update_readme(original, fetch_feed(FEEDS["blog"]), fetch_feed(FEEDS["til"]))
    if updated != original:
        README.write_text(updated, encoding="utf-8")
        print("Updated the latest Blog and TIL links.")
    else:
        print("The latest Blog and TIL links are already current.")


if __name__ == "__main__":
    main()
