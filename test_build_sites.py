import tempfile
import unittest
from pathlib import Path

from build_sites import gitbook_page, summary
from sites import identify_site


class TestExports(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "content/part").mkdir(parents=True)
        self.pages = {"overview.md": "# Overview\n", "part/README.md": "# Part\n"}

    def test_intelligence_projects(self):
        config = self.root / "gitbook-docs.yaml"
        for project in ("economy2", "politics2"):
            config.write_text(f"site:\n  title: Intelligence\n  structure:\n"
                              f"    - content:\n        directory: ./intelligence-{project}\n")
            self.assertEqual(identify_site(self.root).repository, project + "-intelligence")

    def test_navigation(self):
        nav = ("# Contents\n\n## Start\n\n* [Overview](content/overview.md)\n"
               "  * [Part](content/part/README.md)\n* [Next](https://example.org)\n")
        self.assertEqual(summary(nav, self.pages, {"Start": "old"}),
                         nav.replace("content/overview.md", "README.md")
                         .replace("content/part", "part")
                         .replace("## Start", '## Start <a href="#old" id="old"></a>'))
        for invalid in (nav + nav, nav.replace("Part", "Other"), "", nav.replace("part/", "absent/")):
            with self.assertRaises(ValueError):
                summary(invalid, self.pages, {})

    def page(self, body, **options):
        self.pages["overview.md"] = "# Overview\n\n" + body
        return gitbook_page(self.root, "overview.md", self.pages, options)

    def test_links_and_examples(self):
        self.assertIn("[Part](part/)", self.page("[Part](part/)"))
        self.assertIn("example.md", self.page("```md\n[text](example.md)\n```"))
        with self.assertRaises(ValueError):
            self.page("[Missing](missing.md)")
        self.assertIn('<br>\n\n## More', self.page("First\n\n## More"))
        self.assertIn('content-ref url="part/"', self.page("[Part](part/)", cards=["part/"]))
        self.assertIn('embed url=', self.page("[Sheet](https://example.org)", embeds=["https://example.org"]))

    def test_image_and_caption_spacing(self):
        images = self.root / "assets/images"
        images.mkdir(parents=True)
        (images / "item (1).png").touch()
        text = self.page("Text\n\n![A](../assets/images/item%20%281%29.png)\n\n**Label**",
                         images={"item (1).png": {"left": True, "width": 100, "attachLabel": True}})
        self.assertIn('<br>\n\n<div align="left"><figure>', text)
        self.assertIn('src=".gitbook/assets/item (1).png" alt="A" width="100"', text)
        self.assertIn('</div>\n\n**Label**', text)
