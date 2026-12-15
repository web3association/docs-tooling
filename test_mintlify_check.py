"""Regression tests for the publishing checks."""

import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from mintlify_check import check_pages, lint, pages


def page(body, title="Overview"):
    return f'---\ntitle: "{title}"\n---\n\n{body}\n'


class TestStyle(unittest.TestCase):
    def test_frontmatter(self):
        for header, message in [
            ("", "no frontmatter"),
            ("---\ndescription: Text.\n---\n", "no title"),
            ("---\ntitle: Example\n---\n", "missing description"),
            ("---\ntitle: Example\ndescription: Text\n---\n", "full stop"),
            ('---\ntitle: "Glossary"\ndescription: Text.\n---\n', "structural page"),
            ('---\ntitle: "Scope"\ndescription: Text.\n---\n', "structural page"),
            ('---\ntitle: "Example’s page"\ndescription: "Text."\n---\n', "curly quote"),
            ('---\ntitle: "Example"\ndescription: "It’s text."\n---\n', "curly quote"),
            ("---\ntitle: Link\nurl: https://docs.treasuries.io/\n---\n", "retired"),
            ("---\ntitle: Link\nurl: https://other.contributors.org/\n---\n", "outside the approved"),
        ]:
            with self.subTest(header=header):
                self.assertIn(message, lint(header + "Body.\n")[0].message)
        self.assertEqual(lint('---\ntitle: "Page"\ndescription: "Text."\n---\n\nBody.\n'), [])
        self.assertEqual(lint('---\ntitle: "Scope"\n---\n\nBody.\n'), [])
        self.assertEqual(lint("---\ntitle: Link\nurl: https://example.org/\n---\n"), [])
        self.assertEqual(lint("---\ntitle: Link\nurl: https://docs.contributors.org/\n---\n"), [])
        self.assertEqual(lint("---\ntitle: Hub\nurl: https://economy2.org/\n---\n"), [])

    def test_spacing_and_headings(self):
        for body, message in [
            ("Text.\n", "ends with an empty line"),
            ("\nBody", "starts with more than one empty line"),
            ("Text.\n  \nNext", "spaces or tabs"),
            ("Text.\n\n\n\n## Heading", "more than one empty line"),
            ("Text.\n&nbsp;\nNext", "spacer entity"),
            ("Text.\n\u200b\nNext", "spacer entity"),
            ("<br />", "used as a spacer"),
            ("# Heading", "H1"),
            ("### Subheading", "H3-H6"),
            ("## **Heading**", "bold H2"),
            ("Text.\n## Heading", "H2 needs"),
            ("Text.\n**Label**", "bold label needs"),
            ("Text.\n[**Book**](https://example.org) **(2020), Author**", "bold label needs"),
        ]:
            with self.subTest(body=body):
                issues = lint(page(body))
                self.assertEqual(len(issues), 1)
                self.assertFalse(issues[0].warning)
                self.assertIn(message, issues[0].message)
        self.assertEqual(lint(page("```\ncode\n\n\nmore\n```")), [])
        self.assertEqual(lint(page("Text.\n**First** and **second**.")), [])

    def test_prose_and_links(self):
        for body, message in [
            ("It’s different.", "curly quote"),
            ("Politics2", "named outside"),
            ("[Link](https://docs.treasuries.io/)", "retired"),
            ('<Card href="https://app.gitbook.com/a" />', "unpublished"),
            ("[Link](https://other.nationalism.io/)", "outside the approved"),
            ("[Link](https://other.contributors.org/)", "outside the approved"),
            ("[Link](../topic.md#details)", "relative .md"),
            ("{% hint %}", "GitBook syntax"),
            ("![Image](.gitbook/assets/image.png)", "GitBook syntax"),
        ]:
            with self.subTest(body=body):
                issues = lint(page(body))
                self.assertEqual(len(issues), 1)
                self.assertEqual(issues[0].line, 5)
                self.assertFalse(issues[0].warning)
                self.assertIn(message, issues[0].message)
        self.assertTrue(lint(page("Economy2", "Connections to related resources")))
        self.assertEqual(lint(page("Economy2", "Connections to related topics")), [])
        self.assertEqual(lint(page("[Law](https://law.politics2.org/) [Topic](/topic)")), [])
        self.assertEqual(lint(page("[Contributors](https://docs.contributors.org/)")), [])
        self.assertEqual(lint(page("[Catalyst](https://docs.catalystcontributors.org/analysis/)")), [])
        self.assertEqual(lint(page("| Role | Risk |\n| --- | --- |\n| Deciding | — |")), [])
        self.assertEqual(lint(page("~~~\n## **Heading**\n~~~\n`It’s code`")), [])

    def test_warnings_are_advisory(self):
        text = page("This resource - one — two.")
        issues = lint(text)
        self.assertEqual(len(issues), 3)
        self.assertTrue(all(issue.warning for issue in issues))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            doc = root / "page.mdx"
            doc.write_text(text)
            for name in ["images", ".git", "node_modules"]:
                (root / name).mkdir()
                (root / name / "bad.mdx").write_text("invalid")
            self.assertEqual(pages([root, doc]), [doc])
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(check_pages([root], warn=False), 0)
                self.assertNotIn("warn", out.getvalue())
                self.assertEqual(check_pages([root], warn=True), 0)
                self.assertIn("3 warning(s)", out.getvalue())
                doc.write_text("invalid")
                self.assertEqual(check_pages([root]), 1)


if __name__ == "__main__":
    unittest.main()
