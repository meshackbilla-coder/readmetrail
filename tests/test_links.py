import unittest

from readmetrail.index import github_slug
from readmetrail.links import Finding, Targets, links


class MarkdownTests(unittest.TestCase):
    def test_reference_links_and_nested_images(self):
        source = "[![logo](img.png)][guide]\n\n[guide]: docs/guide.md\n"
        self.assertEqual(list(links(source)), [(1, "docs/guide.md"), (1, "img.png")])

    def test_ignores_examples_and_comments(self):
        source = (
            "`[example](inline.md)`\n\n~~~md\n[code](code.md)\n~~~\n\n"
            "<!-- [hidden](hidden.md) -->\n\n    [example](indented.md)\n"
        )
        self.assertEqual(list(links(source)), [])

    def test_link_inside_table(self):
        source = "|File|Size|\n|---|---|\n|[read](README.md)|2k|\n"
        self.assertEqual(list(links(source)), [(3, "README.md")])

    def test_raw_html_images_and_anchors(self):
        source = '<div>\n<img src="map.svg">\n<a href="key.md">Key</a>\n</div>'
        self.assertEqual(list(links(source)), [(2, "map.svg"), (3, "key.md")])

    def test_mixed_inline_html_and_markdown(self):
        source = 'Map <img src="a.png">\nnext [file](manual.md "Guide")'
        self.assertEqual(list(links(source)), [(1, "a.png"), (2, "manual.md")])

    def test_parentheses_and_angle_brackets(self):
        source = "[one](a(b).md) [two](<file name.md>)"
        self.assertEqual(list(links(source)), [(1, "a(b).md"), (1, "file%20name.md")])


class PathTests(unittest.TestCase):
    def setUp(self):
        self.targets = Targets(
            {"README.md", "LICENSE", "Manual/A #1.md", "docs/help.md", "issues/1"},
            "demo/tools",
        )

    def check(self, url, doc="docs/help.md"):
        return self.targets.check(doc, 8, url)

    def test_github_file_url_suggests_relative_path_from_document(self):
        url = "https://github.com/demo/tools/LICENSE"
        self.assertEqual(self.check(url, "README.md"),
                         Finding("README.md", 8, "github-path", url, "LICENSE"))
        self.assertEqual(self.check(url).suggestion, "../LICENSE")

    def test_does_not_guess_external_resources(self):
        for url in ("https://github.com/other/tools/LICENSE",
                    "https://github.com/demo/other/LICENSE",
                    "https://github.com/demo/tools/issues/1",
                    "https://github.com/demo/tools/unknown",
                    "https://github.com/demo/tools/blob/main/LICENSE",
                    "https://example.com/docs", "//example.org/pic",
                    "mailto:team@example.org", "#section", "?view=1"):
            with self.subTest(url=url):
                self.assertIsNone(self.check(url))

    def test_no_remote_needed_for_relative_paths(self):
        paths = Targets({"LICENSE"}, None)
        self.assertIsNone(paths.check("doc.md", 1, "https://github.com/x/y/LICENSE"))
        self.assertEqual(paths.check("doc.md", 1, "missing").code, "missing")

    def test_valid_local_paths(self):
        for path in (".", "..", "./help.md", "../README.md#start", "/LICENSE",
                     "../Manual/", "../Manual/A%20%231.md", "/docs/../LICENSE"):
            with self.subTest(path=path):
                self.assertIsNone(self.check(path))

    def test_missing(self):
        finding = self.check("missing.png")
        self.assertEqual(finding.code, "missing")
        self.assertIsNone(finding.suggestion)

    def test_exact_case_and_preserved_suffix(self):
        finding = self.check("/manual/A%20%231.md?raw=1#notes")
        self.assertEqual(finding.code, "case-mismatch")
        self.assertEqual(finding.suggestion, "../Manual/A%20%231.md?raw=1#notes")

    def test_ambiguous_case_has_no_automatic_suggestion(self):
        paths = Targets({"News.md", "news.md"}, None)
        self.assertIsNone(paths.check("README.md", 1, "NEWS.MD").suggestion)

    def test_rejects_paths_above_root(self):
        for path in ("../../README.md", "../%2e%2e/LICENSE", "/../file"):
            with self.subTest(path=path):
                self.assertEqual(self.check(path).code, "outside")

    def test_invalid_encoded_path(self):
        for path in ("bad%00name", "%ff.md"):
            with self.subTest(path=path):
                self.assertEqual(self.check(path).code, "invalid")

    def test_github_origin_variants(self):
        for remote in ("https://github.com/demo/tools.git", "git@github.com:demo/tools",
                       "ssh://git@github.com/demo/tools.git", "https://github.com/demo/tools/"):
            with self.subTest(remote=remote):
                self.assertEqual(github_slug(remote), "demo/tools")
        self.assertIsNone(github_slug("https://example.org/demo/tools.git"))
