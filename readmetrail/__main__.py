"""Run python -m readmetrail from any directory inside a Git worktree."""

import argparse
import json
import re
import sys
from dataclasses import asdict
from pathlib import Path

from .index import SLUG, Index
from .links import MESSAGES, Targets, links


def scan(root: Path, github: str | None, files: list[str]) -> dict:
    index = Index(root)
    names = sorted(set(files) if files else index.documents)
    for name in names:
        if name not in index.documents:
            raise ValueError(f"{name!r} is not a staged Markdown file")
    project = github or index.origin()
    paths = Targets(index.files, project)
    findings = []
    for name in names:
        for line, target in links(index.read(name)):
            issue = paths.check(name, line, target)
            if issue:
                findings.append(asdict(issue))
    return {"github": project, "documents": len(names), "findings": findings}


def display(value: str) -> str:
    # Keep terminal output on one line even for unusual file names.
    return "".join(c if c.isprintable() else ascii(c)[1:-1] for c in value)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="readmetrail", description="Check staged Markdown paths without network requests."
    )
    parser.add_argument("directory", nargs="?", type=Path, default=Path("."),
                        help="a directory in the repository (default: current directory)")
    parser.add_argument("--github", metavar="OWNER/REPO",
                        help="override the repository inferred from origin")
    parser.add_argument("--file", action="append", default=[], metavar="PATH",
                        help="limit checks to this repo-relative document (repeatable)")
    parser.add_argument("--json", action="store_true", help="print a JSON report")
    args = parser.parse_args(argv)
    if args.github and not re.fullmatch(SLUG, args.github):
        parser.error("--github expects OWNER/REPO")
    try:
        result = scan(args.directory, args.github, args.file)
    except (ValueError, OSError) as exc:
        print("readmetrail: " + display(str(exc)), file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for item in result["findings"]:
            message = MESSAGES[item["code"]]
            print(display(f"{item['file']}:{item['line']} [{item['code']}] "
                          f"{message}: {item['target']}"))
            if item["suggestion"]:
                print("  Try " + display(item["suggestion"]))
        print(f"Documents: {result['documents']}  Findings: {len(result['findings'])}")
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
