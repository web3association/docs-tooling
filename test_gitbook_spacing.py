"""Regression tests for the GitBook spacer rules."""

import unittest

from gitbook_spacing import spacing_issues


def page(body):
    return f"---\ndescription: Text.\n---\n\n# Title\n\n{body}\n"


class TestSpacing(unittest.TestCase):
    def test_br_spacers_pass(self):
        body = "Text.\n\n<br>\n\n## Heading\n\nMore.\n\n<br>\n\n**Label**\n\nEnd."
        self.assertEqual(spacing_issues(page(body)), [])

    def test_errors(self):
        for body, message in [
            ("Text.\n\n\n\n## Heading", "empty lines in a row"),
            ("Text.\n\n<br />\n\n## Heading", "write the spacer as <br>"),
            ("Text.\n<br>\n\n## Heading", "empty line before and after"),
            ("Text.\n\n<br>\n## Heading", "empty line before and after"),
        ]:
            with self.subTest(body=body):
                errors = [i for i in spacing_issues(page(body)) if not i.warning]
                self.assertEqual(len(errors), 1)
                self.assertIn(message, errors[0].message)

    def test_missing_spacer_is_a_warning(self):
        issues = spacing_issues(page("Text.\n\n## Heading\n\nMore.\n\n**Label**"))
        self.assertEqual([i.warning for i in issues], [True, True])

    def test_ignored_contexts(self):
        body = (
            "## First heading\n\n```\na\n\n\n\nb\n```\n\n<br>\n\n## Next\n\n"
            '{% hint style="info" %}\n**Inside a hint**\n{% endhint %}\n\n* **List label**'
        )
        self.assertEqual(spacing_issues(page(body)), [])


if __name__ == "__main__":
    unittest.main()
