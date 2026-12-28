"""Extract links with a Markdown parser, then compare paths case-sensitively."""

import posixpath
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import quote, unquote, urlsplit

from markdown_it import MarkdownIt

# A same-repository URL may identify GitHub UI rather than a file.
ROUTES = frozenset("""
actions activity archive assets attestations blame blob branches commit commits
community compare contributors deployments discussions edit find fork forks
graphs issues labels milestones network new packages projects pull pulls pulse
raw releases search security settings stargazers tags tree upload watcher watchers wiki
""".split())

MESSAGES = {
    "github-path": "GitHub URL omits the file or directory route",
    "case-mismatch": "capitalisation differs from the Git index",
    "missing": "path is absent from the Git index",
    "outside": "path leaves the repository",
    "invalid": "path is not valid UTF-8 or contains a null byte",
}


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    code: str
    target: str
    suggestion: str | None = None


class HTMLLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: list[tuple[int, str]] = []

    def handle_starttag(self, tag, attrs):
        key = {"a": "href", "img": "src"}.get(tag)
        target = dict(attrs).get(key)
        if target:
            self.links.append((self.getpos()[0] - 1, target))


def html_links(source: str, line: int) -> Iterator[tuple[int, str]]:
    parser = HTMLLinks()
    parser.feed(source)
    parser.close()
    for offset, target in parser.links:
        yield line + offset, target


def links(source: str) -> Iterator[tuple[int, str]]:
    md = MarkdownIt("commonmark").enable(["table", "strikethrough"])
    for block in md.parse(source):
        line = block.map[0] + 1 if block.map else 1
        if block.type == "html_block":
            yield from html_links(block.content, line)
        if block.type != "inline":
            continue
        for token in block.children or []:
            if token.type == "link_open":
                yield line, token.attrs["href"]
            elif token.type == "image":
                yield line, token.attrs["src"]
            elif token.type == "html_inline":
                yield from html_links(token.content, line)
            if token.type in ("softbreak", "hardbreak"):
                line += 1
            else:
                line += token.content.count("\n")


class Targets:
    def __init__(self, files: set[str], github: str | None):
        self.github = github.casefold() if github else None
        self.paths = files | {"."}
        for name in files:
            parent = posixpath.dirname(name)
            while parent and parent not in self.paths:
                self.paths.add(parent)
                parent = posixpath.dirname(parent)
        self.folded = defaultdict(list)
        for path in self.paths:
            self.folded[path.casefold()].append(path)

    def check(self, file: str, line: int, target: str) -> Finding | None:
        try:
            url = urlsplit(target)
        except ValueError:
            # A malformed external authority is outside the local path check.
            return None
        if not url.path:
            return None

        base = posixpath.dirname(file) or "."
        external = bool(url.scheme or url.netloc)
        if external:
            if not self.github or url.scheme not in ("", "http", "https"):
                return None
            if url.netloc.casefold() != "github.com":
                return None
            parts = url.path.lstrip("/").split("/", 2)
            if len(parts) != 3 or "/".join(parts[:2]).casefold() != self.github:
                return None
            raw_path = parts[2]
            if not raw_path or raw_path.split("/", 1)[0].casefold() in ROUTES:
                return None
        else:
            raw_path = url.path

        try:
            decoded = unquote(raw_path, errors="strict")
        except UnicodeDecodeError:
            return Finding(file, line, "invalid", target)
        if "\x00" in decoded:
            return Finding(file, line, "invalid", target)

        start = "." if external or decoded.startswith("/") else base
        path = posixpath.normpath(posixpath.join(start, decoded.lstrip("/")))
        if path == ".." or path.startswith("../"):
            return Finding(file, line, "outside", target)
        if not external and path in self.paths:
            return None

        matches = self.folded.get(path.casefold(), [])
        if not matches:
            # Only diagnose a bare GitHub URL when we know its file exists.
            return None if external else Finding(file, line, "missing", target)
        code = "github-path" if external else "case-mismatch"
        suggestion = None
        if path in self.paths or len(matches) == 1:
            actual = path if path in self.paths else matches[0]
            relative = posixpath.relpath(actual, start=base)
            suggestion = quote(relative, safe="/-._~")
            if url.query:
                suggestion += "?" + url.query
            if url.fragment:
                suggestion += "#" + url.fragment
        return Finding(file, line, code, target, suggestion)
