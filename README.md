# ReadmeTrail

[![Tests](https://github.com/meshackbilla-coder/readmetrail/actions/workflows/tests.yml/badge.svg)](https://github.com/meshackbilla-coder/readmetrail/actions/workflows/tests.yml)
[![MIT](https://img.shields.io/badge/license-MIT-087E73)](LICENSE)

**Catch broken Markdown links before you push.** ReadmeTrail checks the snapshot
Git will commit. It catches the screenshot you forgot to add, the file name that
only works on a case-insensitive laptop, and GitHub file links that return 404.

The scan runs offline. It reads staged Markdown from Git and never opens a link
or changes your files.

## Try it

You'll need Git and Python 3.10 or later. In a virtual environment, install
directly from the repository.

```sh
python -m pip install git+https://github.com/meshackbilla-coder/readmetrail.git
cd path/to/your/repository
readmetrail
```

Already cloned this project? Run `python -m pip install .` from its root instead.
Installation downloads dependencies. Scanning does not need internet access.

**What gets checked?** A fresh clone includes the files at HEAD. After you edit,
stage the documents and assets you want checked with `git add`. An unstaged edit
won't change the report. Deleting a tracked image and staging that deletion will.

## A real example

[README Chess issue #27](https://github.com/marcizhu/readme-chess/issues/27)
reported a broken licence link. The file existed at the top of the repository,
but the README pointed to a GitHub page that didn't exist.

```text
README.md:35 [github-path] GitHub URL omits the file or directory route: https://github.com/marcizhu/readme-chess/LICENSE
  Try LICENSE
Documents: 1  Findings: 1
```

Replacing the destination with `[MIT License](LICENSE)` keeps the link on
the reader's current branch. From `docs/guide.md`, ReadmeTrail would suggest
`../LICENSE` instead.

## Commands

| Task | Command |
| --- | --- |
| Check an entire repository from any subdirectory | `readmetrail` |
| Scan a different worktree | `readmetrail ../other-project` |
| Select documents by path from the repo root | `readmetrail --file README.md --file docs/start.md` |
| Check upstream URLs in a fork | `readmetrail --github owner/project` |
| Get structured results for CI | `readmetrail --json` |

ReadmeTrail infers the GitHub project from an HTTPS or SSH `origin` remote.
Without a recognised remote, local checks still run. Supply `--github` to check
bare GitHub file URLs too.

The exit status is **0** for a clean scan, **1** for findings, and **2** for a
usage or repository error. JSON output includes `github`, `documents` and
`findings`. Each finding has a file, line, code, target and optional suggestion.
Errors go to stderr.

## What it checks

| Code | Meaning |
| --- | --- |
| `missing` | A local file or directory is absent from the index. |
| `case-mismatch` | A path exists with different capitalisation. Ambiguous matches get no suggestion. |
| `github-path` | A same-project URL names an indexed path without GitHub's file or directory route. |
| `outside` | A relative path climbs above the repository root. |
| `invalid` | The decoded path contains a null byte or invalid UTF-8. |

The parser reads UTF-8 `.md` and `.markdown` files. It recognises inline and
reference links, images, tables, and HTML anchors and images. Code samples and
comments are skipped. A leading slash starts at the repository root.

**Limits.** The checker skips external websites, heading validation, GitHub
web routes such as `issues` and `blob`, and the contents of linked files.
It checks file names without following symlinks or inspecting submodules.
A missing local path generated only during a site build may be reported.
For multiline links the line number points near the start of the link.

## Run before each commit

If you use [pre-commit](https://pre-commit.com/), add this entry under
`repos` in `.pre-commit-config.yaml`. Use a reviewed commit SHA for `rev`.

```yaml
repos:
  - repo: https://github.com/meshackbilla-coder/readmetrail
    rev: <commit-sha>
    hooks:
      - id: readmetrail
```

The hook checks all indexed documents on every commit so that renaming an
asset triggers the check even when the Markdown hasn't changed.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for local tests and how to report a
false positive. Distributed under the [MIT License](LICENSE).
