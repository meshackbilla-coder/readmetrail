# Contributing to ReadmeTrail

A small, reproducible repository is the most helpful bug report. Show the
Markdown line, the relevant paths from `git ls-files`, the expected result and
the actual output. Replace any private links, credentials and private file names
with fictional examples before posting.

## Work locally

Use Python 3.10+ and Git. Run the following in an activated virtual environment
at the repository root.

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
readmetrail --json
```

The tests build temporary repositories and require no GitHub credentials.

- Markdown parsing and path resolution live in [links.py](readmetrail/links.py).
- Git snapshot handling lives in [index.py](readmetrail/index.py).
- The CLI and output format live in [__main__.py](readmetrail/__main__.py).

For a new check, include one example that should fail and a close neighbour
that should pass. For example, a bare file URL can be broken while the
repository's issues page is valid. Keep scans read-only and offline.

Use [the issue tracker](https://github.com/meshackbilla-coder/readmetrail/issues)
to discuss wider changes. Keep pull requests focused and explain what you tested.
