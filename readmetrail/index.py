"""Get document contents and file names from the same Git index snapshot."""

import os
import re
import subprocess
from pathlib import Path

SLUG = r"[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+"
ORIGIN = re.compile(
    rf"(?:https?://(?:[^/]*@)?github\.com/|git@github\.com:|"
    rf"ssh://git@github\.com/)(?P<slug>{SLUG})/?", re.I
)
MARKDOWN = (".md", ".markdown")


def git(root: Path, *args: str, optional: bool = False) -> bytes:
    # Do not fetch missing blobs in a partial clone or prompt for credentials.
    env = dict(os.environ, GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1",
               GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(
        ["git", "-C", str(root), *args], env=env, capture_output=True
    )
    if optional and result.returncode == 1:
        return b""
    if result.returncode:
        error = result.stderr.decode("utf-8", "replace").strip()
        raise ValueError(error or f"git {args[0]} failed")
    return result.stdout


def github_slug(remote: str) -> str | None:
    match = ORIGIN.fullmatch(remote)
    if match:
        return match["slug"].removesuffix(".git")
    return None


class Index:
    def __init__(self, path: Path):
        self.root = Path(os.fsdecode(git(path, "rev-parse", "--show-toplevel").rstrip(b"\n")))
        self.files: set[str] = set()
        self.documents: dict[str, str] = {}
        records = git(self.root, "ls-files", "--stage", "-z").split(b"\0")
        for record in records:
            if not record:
                continue
            header, raw_name = record.split(b"\t", 1)
            mode, oid, stage = header.split()
            if stage != b"0":
                raise ValueError("Resolve Git index conflicts before checking links.")
            name = os.fsdecode(raw_name)
            self.files.add(name)
            # Symlinks and submodules are tracked targets, never input documents.
            if mode in (b"100644", b"100755") and name.lower().endswith(MARKDOWN):
                self.documents[name] = oid.decode("ascii")

    def origin(self) -> str | None:
        remote = git(self.root, "config", "--get", "remote.origin.url", optional=True)
        return github_slug(remote.decode("utf-8", "replace").strip())

    def read(self, name: str) -> str:
        raw = git(self.root, "cat-file", "blob", self.documents[name])
        try:
            return raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError(f"{name!r} is not UTF-8 Markdown") from exc
